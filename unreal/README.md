# Волчий брод — Северный тракт · порт на Unreal Engine 5.9

Эта папка — место для UE-проекта переноса. Ветка `ue-migration` (worktree
`.worktrees/ue-migration`). План и гейт — [../docs/ue-migration-plan.md](../docs/ue-migration-plan.md).

## Состав

- `Data/balance.json` — боевые числа, экспортированные из `godot/scripts/balance.gd`
  (источник истины остаётся в Godot). Ими будут наполняться Data Table / настройки в UE.
- `tools/export_balance.py` — генератор `Data/balance.json`; заодно проверяет цели баланса.
- `VolchiyBrodUe/` — сам UE-проект (C++ Third Person, без Lyra), создан 27.12.2026.
  Собирается против установленного движка `D:\Epic Games\UE_5.9`.
- `tools/ue_smoke.py` — headless-проверка: движок + `PythonScriptPlugin` + Interchange/AssetTools.
- `tools/ue_import_glb.py` — импорт GLB через Interchange (параметры через переменные среды).
- `tools/ue_inspect_assets.py` — отчёт по импортированным ассетам (классы, скелеты, клипы).
- `tools/inspect_glb.py` — чистый Python: кости/клипы/треугольники прямо из `.glb` (без движка).
- `tools/godot_rng.py`, `tools/world_gen.py` — перенос RNG и генератора мира Godot → `Data/world.json`.
- `tools/ue_build_level.py` — сборка `/Game/Maps/Main`: рельеф, лес/валуны/лагерь/хребты, свет,
  дальняя земля, `PlayerStart` (godot `starts.player`).
- `tools/ue_finalize_level.py` — материалы рельефа/дальней земли/листвы и Nanite; запускать в
  **полноценном редакторе** (headless `-run=PythonScript` не открывает карту и ничего не назначает).
- `tools/ue_capture.py` — скриншоты редакторского вьюпорта (без RHI не работает), он же
  вызывает `ue_finalize_level.run()` — штатный способ «достроить» уровень после `ue_build_level.py`.
- `tools/ue_tune_look.py` — подбор тона: за один сеанс редактора снимает несколько вариантов
  свет/экспозиция/цветокоррекции (сравнением кадров с Godot-эталоном выбираются константы уровня).
- `tools/ue_capture_play.py` — скриншоты **игрового вида** из PIE (ракурсы вокруг героя + duel-фаза
  с волком для проверки ориентации мешей).
- `tools/ue_test_hero.py` — паритетный тест героя в PIE (движение, спринт, упор в волка и в
  стенку границы, удар, урон).
- `tools/ue_test_wolf.py` — паритетный тест волка в PIE (агро, погоня, стоп, удар, кулдаун, смерть).
- `tools/ue_probe_collision.py` — разведка коллизий импортированных мешей (Nanite/simple/convex).
- `tools/ue_test_meta.py` — паритетный тест мета-систем в PIE (звук, HUD/пауза, сохранения v1, настройки).
- `tools/ue_import_audio.py` — импорт `godot/assets/audio/*.wav` в `/Game/Audio` (музыка и ветер — петлёй).
- `tools/ue_probe_mesh_axis.py` — разведка осей импортированной модели (габариты, кости, сокеты).
- `tools/ue_probe_level.py`, `ue_probe_actors.py`, `ue_probe_terrain.py`, `ue_api_probe.py` — разведка
  уровня/актёров/свойств и Python-API движка.

## Импорт моделей (этап 1)

```powershell
$ue = 'D:\Epic Games\UE_5.9'
$proj = (Resolve-Path 'unreal\VolchiyBrodUe\VolchiyBrodUe.uproject').Path
$env:VB_GLB_DIR = (Resolve-Path 'godot\assets\models').Path
$env:VB_DEST_PATH = '/Game/Models'
& "$ue\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" $proj -run=PythonScript `
    "-script=$((Resolve-Path 'unreal\tools\ue_import_glb.py').Path)" `
    -unattended -nopause -nosplash -nullrhi -stdout
```

Импортировано 27.12.2026 (25 с, пик ~3,2 ГиБ) в `Content/Models/`: 6 `SkeletalMesh`,
5 `Skeleton`, 30 `AnimSequence` (6 клипов × 5 ригов), 7 `StaticMesh`, 6 `PhysicsAsset`,
44 `MaterialInstanceConstant`, 18 `Texture2D`. Проверено против источника `inspect_glb.py`:
у людей 21 кость, у волка 19; клипы `Idle/Walk/Run/Attack/Hurt/Death`, длительности совпадают.

Ретаргет не нужен: у мешей и клипов один и тот же скелет (посажен на `hips`, отдельной
root-кости нет), свои шесть клипов уже на нужном риге. `Content/` коммитится как есть и
воспроизводится одной командой выше.

## Регенерация баланса

```powershell
python unreal\tools\export_balance.py
```

Скрипт без внешних зависимостей, читает `godot/scripts/balance.gd`, пишет `unreal/Data/balance.json`
и выходит с кодом 1, если цели баланса нарушены (волк умирает за 2–4 удара, герой за 5–8).

## Сборка и headless-запуск

```powershell
$ue = 'D:\Epic Games\UE_5.9'
$proj = (Resolve-Path 'unreal\VolchiyBrodUe\VolchiyBrodUe.uproject').Path

# Сборка модуля игры (editor-таргет)
& "$ue\Engine\Build\BatchFiles\Build.bat" VolchiyBrodUeEditor Win64 Development "-Project=$proj" -WaitMutex -NoHotReload

# Headless-прогон Python (движок без окна и без RHI)
& "$ue\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" $proj -run=PythonScript "-script=<путь>.py" `
    -unattended -nopause -nosplash -nullrhi -stdout
```

Проверено 27.12.2026: сборка `Result: Succeeded`; smoke-тест `Success - 0 error(s)` на движке
`5.9.0-61469031+++UE5+Release-5.9`, пик физической памяти ~1,8 ГиБ (Interchange и AssetTools доступны).
Подробности обхода требования `NetFxSDK` — в [../docs/ue-migration-plan.md](../docs/ue-migration-plan.md).

## Участок, герой и проверки

```powershell
$ue = 'D:\Epic Games\UE_5.9'
$proj = (Resolve-Path 'unreal\VolchiyBrodUe\VolchiyBrodUe.uproject').Path

# Генератор мира -> Data/world.json (RNG Godot)
python unreal\tools\world_gen.py

# Сборка уровня (нужен -allowcommandletrendering, иначе падает)
& "$ue\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" $proj -allowcommandletrendering `
    -run=PythonScript "-script=$((Resolve-Path 'unreal\tools\ue_build_level.py').Path)" `
    -unattended -nopause -nosplash -nullrhi -stdout
```

Материалы и Nanite достраивает `ue_finalize_level.py`, но **только в полноценном редакторе**: в
headless-режиме карта не открывается, и назначение материалов/Nanite молча пропускается (создаются
лишь сами ассеты материалов). Поэтому после `ue_build_level.py` уровень «финализируют», запуская
`ue_capture.py` (или любой тест из редактора) — он вызывает `ue_finalize_level.run()` и сохраняет карту.

Съёмка игрового вида и паритетные тесты идут в **полноценном редакторе** (нужен RHI):
скрипт запускается через `Content/Python/init_unreal.py` по переменной `VB_CAPTURE_SCRIPT`.

```powershell
$env:VB_CAPTURE_SCRIPT = (Resolve-Path 'unreal\tools\ue_test_hero.py').Path
$env:VB_SHOT_DIR = "$env:TEMP\opencode\ue_shots"
Start-Process "$ue\Engine\Binaries\Win64\UnrealEditor.exe" `
    -ArgumentList @($proj,'-nosplash','-windowed','-ResX=1280','-ResY=720')
# результаты: $env:VB_SHOT_DIR\ue_test_hero.json (проверки) или ue_capture_play.json (кадры)
```

## Импорт звука (этап 4)

```powershell
$ue = 'D:\Epic Games\UE_5.9'
$proj = (Resolve-Path 'unreal\VolchiyBrodUe\VolchiyBrodUe.uproject').Path
& "$ue\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" $proj -run=PythonScript `
    "-script=$((Resolve-Path 'unreal\tools\ue_import_audio.py').Path)" `
    -unattended -nopause -nosplash -nullrhi -stdout
```

20 WAV из `godot/assets/audio` → `/Game/Audio`; `music` и `wind` помечены петлёй. Шины
`Master/Music/SFX/Ambience/UI` реализованы «логически» в `UVolchiyAudioDirector`: громкость
шины = `slider²`, звук играется с `VolumeMultiplier = Master × Bus × jitter`, пул 6 боевых +
2 UI-плеера, вариант не повторяет предыдущий. Добавление/`ducking` нет — как в Godot.

## Подача сцены (этап 5)

- **Листва профиля «high»** — `AVolchiyFoliage`: два `UInstancedStaticMeshComponent` (трава 620
  инстансов, папоротник 140), трансформы из `Data/foliage.json` (пишет
  `world_gen.py --foliage-out`). Видимость переключает `ApplyQuality`: листва есть только на
  качестве «high», как `world_chunk.gd:set_quality`. Высокодетальные ели/валуны (`tree`/`detail`)
  ставятся обычными статик-меш-актёрами.
- **Материал листвы** — `M_Foliage` (двусторонний, шероховатость 0,96), создаёт `ue_finalize_level.py`.
- **Свет, небо, туман, постэффекты** — `ue_build_level.py:_build_environment` переносит блок
  `environment` из `world.json`: солнце-атмосфера (`set_atmosphere_sun_light`), realtime-`SkyLight`
  с яркостью `ambient_light_energy`, `SkyAtmosphere`, `ExponentialHeightFog` с цветом рассеяния и
  unbound-`PostProcessVolume` (Lumen GI + отражения, свечение off). Экспозиция **зафиксирована**
  (EV100 1,0, `min == max`), плюс лёгкая цветокоррекция против обесцвечивания плёночным тонмаппером
  UE: насыщенность 1,15 и усиление 0,93/1,04/1,05 — так тон совпал с линейным тонмаппером Godot
  (подбор — `ue_tune_look.py`). Всё переопределяется переменными `VB_EXPOSURE_MIN/MAX/BIAS`,
  `VB_COLOR_SATURATION/CONTRAST/GAIN`.
- **Масштабируемость** — вместо «Низкая/Средняя/Высокая» группы UE `sg.*` (уровень 0/1/3 в
  `FVolchiyQualityPreset.ScalabilityLevel`), плюс прежние cvars (масштаб, MSAA, тени, дальность).
- **Nanite** — включён у статики леса/валунов (`ue_finalize_level.py:ensure_nanite`; Interchange
  уже собирает Nanite-данные при импорте). Скелетные меши и листва-ISM не трогаются.
- Проверка подачи — `ue_test_render.py` (39/39 ок, включая проверки фиксированной экспозиции).

## Физика (этап 8)

Герой и волк переведены с кинематического расчёта (в Godot-эталоне движение «прилипало» к
рельефу через `height_at`, а `world_chunk.gd:resolve_position` выталкивал актёра из кругов
препятствий) на движковую физику UE:

- **`ACharacter` + `UCharacterMovementComponent`** у героя и волка. Ходьба/спринт — через
  `AddMovementInput`, скорости из `balance.json` (4,2 / 6,6 м/с; волк 4,8 м/с), без прыжка.
  Параметры разгона/торможения/трения и высота шага — поля `Move*` на герое; у волка
  `bRunPhysicsWithNoController = true`, потому что AI-контроллера у него нет, иначе
  `AddMovementInput` не применяется.
- **Коллизии мира** — актор `AVolchiyBlockers` (`World/VolchiyBlockers.*`): каждый круг
  препятствия из `world.json` (55 шт., радиусы `obstacle_radii` 0,28–0,88 м) становится
  невидимой капсулой `BlockAll` того же радиуса, а граница участка (`walk_limit` 29,2 м) —
  четырьмя невидимыми стенками. Актёр спавнит `ue_build_level.py` после рельефа и сохраняет
  в карте. Так радиусы совпадают с Godot-эталоном, а скольжение вдоль препятствий делает
  движок — ручной обход углами (`AVOID_ANGLES`) и `IsFreeGodot` у волка убраны.
- **Рельеф** — `UProceduralMeshComponent` с complex-коллизией (`BlockAll`, complex-as-simple);
  капсула героя (r40/h88) и волка (r45/h50) профиля `Pawn` блокируют друг друга — это заменяет
  прежний ручной `MinSeparation`/`WolfMinDistance`.
- **Аккуратность координат**: начало координат `ACharacter` — центр капсулы, поэтому «высота
  ступней» берётся `GetFeetLocation()` (а не `GetActorLocation().z`). Это учтено в тестах.
- Проверки: `ue_test_hero.py` — 31/31 (добавлены «упор в капсулу волка» 0,85 м и «упор в стенку
  границы»), `ue_test_wolf.py` — 19/19, `ue_test_render.py` — 39/39, `ue_test_meta.py` — 62/62.

## Замер и упаковка (этап 6)

Упаковка Windows Shipping (`RunUAT BuildCookRun -pak` + данные мира рядом с exe):

```powershell
powershell -ExecutionPolicy Bypass -File unreal\tools\package_windows.ps1
# то же со сжатием pak: ... -Compressed
```

Результат — в `unreal\build\windows` (в git не хранится). Скрипт кладёт `unreal\Data\*.json`
рядом с папкой проекта: `FVolchiyBalance` ищет `../Data/balance.json` от `FPaths::ProjectDir()`.

Контент, который грузится в рантайме по строковому пути, надо печь **явно** — cooker идёт по
ссылкам от карты и такие ассеты не видит. Меши персонажей (`/Game/Models/warrior`,
`/Game/Models/wolf`) и звук (`/Game/Audio`) прописаны в `Config/DefaultGame.ini` в
`[/Script/UnrealEd.ProjectPackagingSettings]` через `+DirectoriesToAlwaysCook`; без этого в
упакованной сборке герой и волк невидимы, а звука нет (в редакторе они видны, поэтому ошибка
незаметна).

Автономный замер (`AVolchiyBenchmarkRunner`, порт `godot/scripts/benchmark_runner.gd`) запускает
сам упакованный exe по флагу `-vbbench`:

```powershell
& .\unreal\build\windows\<...>\VolchiyBrodUe.exe -vbbench -vbbench-seconds=15 `
    -vbbench-width=1920 -vbbench-height=1080 `
    -vbbench-output="$env:TEMP\opencode\ue_shots\bench_1080.json" `
    -vbbench-screenshot="$env:TEMP\opencode\ue_shots\bench_1080.png"
```

Готовый прогон по нескольким разрешениям (с замером видеопамяти через `nvidia-smi`):

```powershell
powershell -ExecutionPolicy Bypass -File unreal\tools\run_benchmark.ps1
# нужен high, другой набор и медиана из трёх прогонов:
#   ... -Quality high -Seconds 30 -Resolutions 1920x1080,2560x1440 -Repeat 3
```

`-Repeat N` делает N прогонов на разрешение и копирует под каноническим именем `ue-bench-<tag>.*`
медианный по среднему FPS (разброс виден в колонке `SpreadFps`); между прогонами скрипт держит
паузу 4 с и один раз повторяет прогон, если JSON не появился (без паузы новый процесс изредка падал
на старте). Shipping-сборка лог-файл не пишет, поэтому единственный машинный отчёт — JSON.

Флаг назван `-vbbench`, а не `-benchmark`: у UE уже есть собственный `-benchmark`
(`FApp::SetBenchmarking`), который включает фиксированный шаг времени и меняет подсчёт кадров в
`stat unit` — для честного FPS это недопустимо. Раннер снимает сглаживание кадров
(`bForceDisableFrameRateSmoothing`, `t.MaxFPS=0`), выключает автосохранение (поле
`bAutosaveEnabled`, без записи `settings.cfg`), 2 с / не меньше 60 кадров прогревает сцену, затем
замеряет кадры и пишет JSON (avg/1% low/p95/p99/median + память) и PNG рядом. Сценарий без
GUI-ввода: сближение с волком, «дыхание» камеры, удары; после победы или гибели — новый поход, а
перед самой съёмкой камера успевает встать за героем (пауза 0,35 с, как «кадр следующим кадром» в
Godot), поэтому на PNG видно живую сцену.
Профиль качества задаёт `-vbbench-quality=low|medium|high` (как `--quality=` в Godot; в
`settings.cfg` не пишется), поэтому один exe даёт и medium, и high. Если окно больше рабочего стола
система его урезает (панель 1920×1080 при запросе 2560×1440), и тогда раннер задаёт ту же
пиксельную нагрузку суперсэмплингом: `r.ScreenPercentage` = √(площадь запроса / площадь окна)
(для «1440p» на 1080p — 133,33 %). В отчёте это поля `supersampled`, `screen_percentage` и `render`
(фактическое разрешение рендера), а PNG снимается в размере окна (`window_note`). Отчёт также
подтверждает источник чисел баланса (`balance_json_loaded`, `balance_json_path`); если
`balance.json` не прочитан — это ошибка прогона. Разбор аргументов и метрики проверяет
`unreal\tools\ue_test_benchmark.py` — 59/59 ок (включая проверки суперсэмплинга и упаковки
контента: `DirectoriesToAlwaysCook` для мешей персонажей и звука).

## Сохранения и настройки (этап 4)

Формат v1 — порт `godot/scripts/save_system.gd`: слоты `Saved/SaveGames/slot_1.json` и
`autosave.json`, строгая проверка полей (диапазоны `seed`/`kills`/`saved_at`/позиций/hp, связка
`wolf.state` ↔ `hp`), атомарная запись `.tmp` → контрольное чтение → `.bak` → основной файл,
фолбэк на `.bak`, отказ на более новую версию. Настройки — `Saved/settings.cfg` (`[game] autosave`,
`[video] fullscreen/resolution/quality`), чужие ключи не затираются. Пресеты качества
(`low/medium/high` из `quality.gd`) применяются к рендеру (масштаб, MSAA, тени, дальность вида) и
к актёру тумана.

## Статус

- **Этап 0 (гейт)** пройден: UE 5.9.0 установлен, проект собирается, headless-автоматизация работает.
- **Этап 1 (импорт и мир)** пройден: 11 GLB → скелеты/клипы/меши; `Data/world.json` из RNG Godot;
  уровень `/Game/Maps/Main` (рельеф 9409 вершин, 66 проп-актёров, свет, дальняя земля).
- **Этап 2 (герой)** пройден: `APawn`-герой с камерой `camera_rig`, Enhanced Input, удар с
  aim-assist, anim-стейт-машина; паритетный тест `ue_test_hero.py` — 24/24 ок.
- **Этап 3 (волк)** пройден: `AVolchiyWolf` (порт `wolf.gd`: idle/chase/windup/recover/dead,
  агро 20 м, стоп 1.9 м, кулдаун, урон 18), связка герой↔волк в `GameMode`; `MeshYawOffsetDeg=-90`
  выправил ориентацию мешей (GLB смотрят вбок); тест `ue_test_wolf.py` — 19/19 ок,
  `ue_test_hero.py` — 25/25 ок.
- **Этап 4 (мета-системы)** пройден: сохранения v1 (`VolchiySave`: строгая проверка, атомарная
  запись `.tmp`→`.bak`), `VolchiySettings` (`settings.cfg`), флоу партии и мета-ввод F5/F9/F3/R/Esc,
  звук `VolchiyAudioDirector` (5 шин, `slider²`, пулы 6+2), HUD и меню паузы на UMG
  (`VolchiyHud`: полоски, состояния волка, баннеры, FPS, громкости/качество/разрешение/автосейв),
  пресеты `quality.gd`; тест `ue_test_meta.py` — 62/62 ок, `ue_test_wolf.py` — 19/19 ок,
  `ue_test_hero.py` — 25/25 ок.
- **Этап 5 (рендер и подача)** пройден: листва «high» (`AVolchiyFoliage`, трава 620 / папоротник
  140), материал `M_Foliage`, свет/небо/атмосфера/туман/постэффекты из `world.json` (Lumen GI и
  отражения, свечение off), Nanite у статики леса/валунов, масштабируемость через `sg.*`
  (`ScalabilityLevel` 0/1/3); уровень — 89 актёров; тест `ue_test_render.py` — 39/39 ок,
  регрессия 25/25, 19/19, 62/62.
- **Этап 6 (замеры и упаковка)** пройден: автономный замер `AVolchiyBenchmarkRunner` (`-vbbench`,
  метрики как в Godot, суперсэмплинг при урезанном окне), упаковка `RunUAT BuildCookRun` Shipping
  `-pak` (631,3 МБ, cook 66,0 с), прогоны medium/high × 1080p/1440p с VRAM через `nvidia-smi`
  (`run_benchmark.ps1`, `-Repeat N` — медиана); тест `ue_test_benchmark.py` — 59/59 ок, регрессия
  25/25, 19/19, 62/62, 39/39.
- **Этап 7 (отчёт и решение)** пройден: `docs/experiments/ue-migration.md` §7 — кадры рядом с
  эталоном (`unreal/tools/compare_shots.py` собирает листы «Godot | UE»), честный разрыв по числам и
  виду, вердикт.
- **Тон (правка после этапа 7)**: в `ue_build_level.py` экспозиция зафиксирована (EV100 1,0,
  `min == max`) и добавлена цветокоррекция (насыщенность 1,15, усиление 0,93/1,04/1,05); уровень
  пересобран, `ue_test_render.py` — 39/39. Кадр-сравнение (`trail_player`): земля 0,439/0,447/0,337
  против Godot 0,442/0,448/0,326 («теплота» R−G −0,008 против −0,006). Открытым остаётся прогон на
  встроенной графике (HD 620).
- **Этап 8 (физика)** пройден: герой и волк на `ACharacter`/`CharacterMovementComponent`, коллизии
  мира (`AVolchiyBlockers`: 55 капсул препятствий + 4 стенки границы по `walk_limit` 29,2 м),
  капсулы героя и волка блокируют друг друга; уровень пересобран, `ue_test_hero.py` — 31/31,
  `ue_test_wolf.py` — 19/19, `ue_test_render.py` — 39/39, `ue_test_meta.py` — 62/62,
  `ue_test_benchmark.py` — 59/59. FPS до/после — §6.3/§8 журнала; сохранения v1 без изменений.
- **Правка после этапа 8 (упаковка)**: в `Config/DefaultGame.ini` добавлены `DirectoriesToAlwaysCook`
  для `/Game/Models/warrior`, `/Game/Models/wolf`, `/Game/Audio` — раньше они не пеклись, и в
  упакованной сборке герой/волк были невидимы, а звука не было. Архив 631,7 → 640,7 МБ; FPS переснят
  (журнал, §8.6).
- Godot-срез (`godot/`) остаётся замороженным эталоном для сравнения.
