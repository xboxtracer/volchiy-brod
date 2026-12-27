# Журнал: перенос «Волчий брод — Северный тракт» на Unreal Engine 5.9

Ветка `ue-migration`, worktree `.worktrees/ue-migration`. Godot-срез (`godot/`) — замороженный
эталон. Записи в обратном хронологическом порядке внутри этапа.

## Этап 1. Проект, контент, участок 64×64 м (27.12.2026)

### 1.1. Гейт и каркас проекта

- Движок: `D:\Epic Games\UE_5.9`, версия `5.9.0-61469031+++UE5+Release-5.9`.
  Тулчейн: VS Build Tools 2022 (`D:\VS2022BT`), MSVC `14.44.35207`, Windows SDK `10.0.26100`.
- UE 5.9 ругался `Could not find NetFxSDK install dir` (editor-таргет тянет `SwarmInterface`,
  а ключа `NETFXSDK` в реестре и файлов `metahost.h`/`mscoree.lib` на машине нет). Обошли без
  админа: `MicrosoftPlatformSDK.TryGetNetFxSdkInstallDir` принимает каталог из реестра без
  проверки файлов и читает `HKCU` — создали
  `HKCU\SOFTWARE\Microsoft\Microsoft SDKs\NETFXSDK\4.6.2` → `KitsInstallationFolder` на пустой
  каталог. Установленный движок идёт с уже собранными модулями, `SwarmInterface` не пересобирается,
  поэтому проверки правил достаточно. Подробности — `docs/ue-migration-plan.md`, раздел 0.
- Проект `unreal/VolchiyBrodUe`: C++ Third Person-каркас (без Lyra). Плагины: EnhancedInput,
  PythonScriptPlugin, InterchangeEditor, GeometryScripting, ModelingToolsEditorMode,
  ProceduralMeshComponent.
- Сборка: `Build.bat VolchiyBrodUeEditor Win64 Development -Project=...` → `Result: Succeeded`.
- Headless-автоматизация: `UnrealEditor-Cmd.exe <proj> -run=PythonScript -script=<py>
  -unattended -nopause -nosplash -nullrhi -stdout`. Smoke-тест (`unreal/tools/ue_smoke.py`)
  → `Success - 0 error(s)`, пик 1,8 ГиБ; Interchange, AssetTools, EditorAssetLibrary доступны.

### 1.2. Импорт моделей (11 GLB → Interchange)

`unreal/tools/ue_import_glb.py`, 25 с, пик 3,2 ГиБ, 0 ошибок. Итог в `Content/Models/`:
116 ассетов — 6 `SkeletalMesh`, 5 `Skeleton`, 30 `AnimSequence`, 7 `StaticMesh`,
6 `PhysicsAsset`, 44 `MaterialInstanceConstant`, 18 `Texture2D`.

Проверка (`unreal/tools/ue_inspect_assets.py` + независимый `unreal/tools/inspect_glb.py`):

| Модель | Кости | Треугольники | Клипы |
|---|---|---|---|
| `warrior.glb` (герой) | 21 | 49 999 | Idle 2,0 / Walk 0,8 / Run 0,533 / Attack 0,6 / Hurt 0,4 / Death 1,5 |
| `knight.glb` | 21 | 4 254 | те же 6 |
| `knight_trellis2_anim.glb` | 21 | 118 429 | те же 6 |
| `wolf.glb` | 19 | 1 608 | Attack 1,0 / Death 1,2 / прочие те же |
| `wolf_trellis2_anim.glb` | 19 | 119 999 | те же 6 |
| `fir/pine/rock/campfire` | — | 5 000 / 658 / 542 / 1 082 | — |

Ретаргет не нужен: у мешей и клипов один скелет (`hips`-корень, отдельной root-кости нет),
свои шесть клипов уже на нужном риге. Длительности в UE совпали с Godot (удар 0,6 с и т. д.).

### 1.3. Генератор мира: точное воспроизведение Godot RNG

Рельеф, тропа и расстановка леса в Godot — процедурные (чистая функция от seed). Чтобы UE получил
тот же мир, портирован `RandomNumberGenerator` из Godot 4.8 (`core/math/random_pcg.h`):

- `pcg32` (state/inc uint64), `seed(s)` = `pcg32_srandom_r(seed, DEFAULT_INC)`,
  где `DEFAULT_INC = 1442695040888963407`;
- `randi()` — один `pcg32_random_r`;
- `randf()` — **две** выборки: `proto = randi()`, `sig = randi() | 0x80000001`,
  результат `float32(sig) * 2^(-32 - clz32(proto))` (не наивное `rand()/2^32`).

Всё сверено с живым Godot 4.8 (значения `randi`, `randf` и фазы `_phase_a..h`, снятые в отдельном
временном проекте, чтобы не трогать замороженный `godot/`). Порт — `unreal/tools/godot_rng.py`,
самопроверка печатает `RNG_SELFTEST_OK`. Генератор мира — `unreal/tools/world_gen.py`
(пишет `unreal/Data/world.json`), спецификация — `docs/ue-world-spec.md`.

### 1.4. Участок в UE

- `AVolchiyTerrain` (`Source/VolchiyBrodUe/World/VolchiyTerrain.*`) строит рельеф
  `UProceduralMeshComponent` из `unreal/Data/world.json` (высоты + вершинные цвета, нормали из
  конечных разностей, коллизия включена). Отображение осей (метры Godot → сантиметры UE):
  `X = -godot_z`, `Y = godot_x`, `Z = godot_y`; поворот актёра `Yaw_UE = -godot_yaw`.
  Рельеф `SetCastShadow(false)`, как в Godot.
- `unreal/tools/ue_build_level.py` создаёт карту `/Game/Maps/Main` (9409 вершин рельефа):
  лес/валуны/костёр/хребты из импортированных мешей, дальняя земля (`Plane` 420×420 м на
  Z=−2,6 м, `cast_shadow=false`), `DirectionalLight` (оси/цвет/энергия из `world.json.environment.sun`),
  `SkyLight`, `SkyAtmosphere`, `ExponentialHeightFog` (плотность 0,011 из Godot).
  Материал рельефа — `M_TerrainVertexColor` (вершинный цвет → BaseColor).
- `unreal/tools/ue_finalize_level.py` (запускается в редакторе) создаёт/назначает материалы
  рельефа и дальней земли; при повторном прогоне только назначает, не перекомпилирует.
- Карта по умолчанию задана в `Config/DefaultEngine.ini`.

**Ошибка осей поворота (исправлена).** В Python-биндинге UE порядок позиционных аргументов
`unreal.Rotator(...)` — не `(roll, pitch, yaw)`, поэтому `Rotator(0.0, yaw, 0.0)` молча клал
наклон в `pitch` и все пропы стояли «носом вниз». Перешли на именованный `Rotator(yaw=yaw)`.
Проверка — `unreal/tools/ue_probe_level.py`: 56/56 неповоротных по X/Y пропов имеют чистый Z-yaw
= −godot_yaw, все позиции X/Y совпадают до сантиметра, у хребтов-конусов основание на земле.

### 1.5. Визуальная проверка участка

Съёмка — `unreal/tools/ue_capture.py` в полноценной сессии редактора (нужен RHI). Автозапуск —
`Content/Python/init_unreal.py`, включается переменной `VB_CAPTURE_SCRIPT`: в UE 5.9 аргумента
`-ExecutePythonScript` **нет**. Камера — `LevelEditorSubsystem.set_level_viewport_camera_info`,
кадр — `AutomationLibrary.take_high_res_screenshot(res_x, res_y, filename, force_game_view)`
(только именованные аргументы). Проблемы и выводы:

- **Сетка на земле — пол/сетка вьюпорта редактора**, не геометрия: выключается флагами
  `ShowFlag.Floor 0` / `ShowFlag.Grid 0` (проверено `unreal/tools/ue_diag_floor.py`). В игре её нет.
- Подмена материалов рельефа и дальней земли (`ue_diag_hide.py`, `ue_fix_materials.py`) показала,
  что передний план до замены был именно рельефом: сетка сбивала с толку и «проявлялась» на нём.
- Итог: участок, тропа (вершинный цвет), снежные ели, валуны, костёр, дальние хребты и тени
  узнаваемы и соответствуют Godot-эталону. Кадры — `ue_overview`, `ue_trail_player`, `ue_campfire`,
  `ue_forest_air`.

### 1.6. Заметки и открытые вопросы

- Материал рельефа пока двусторонний (`two_sided=true`) — убрать после подтверждения обхода
  вершин; обход задан как `(a,c,b)`, `(b,c,d)`.
- Высокое качество (620 кустов травы, 140 папоротников через MultiMesh) — не портировано,
  планируется Instanced Static Mesh на этапе качества.
- Хребты — конусы-заглушки (`/Engine/BasicShapes/Cone`); в Godot это процедурные призмы.

## 2. Герой (этап 2)

### 2.1. Почему `APawn`, а не `ACharacter`

В Godot-эталоне у героя нет гравитации, прыжка, переката и захвата цели: движение — прямой
перенос позиции на рельеф (`world_chunk.height_at`) с выталкиванием из препятствий
(`world_chunk.resolve_position`) и обрезкой границей участка. Поэтому `ACharacter` с
`CharacterMovementComponent` исказил бы поведение; взят `APawn` с капсулой (r=40 см, полувысота
88 см, коллизия выключена) и камерой `UCameraComponent`, которую `Tick` ставит вручную по
формулам `camera_rig.gd` (без `SpringArm`).

### 2.2. Корень-«ноги» и сериализация данных

Два типовых промаха UE, оба пойманы на старте героя (он оказывался в UE(0,0,0), а не на
`PlayerStart`):

- **Корень актора.** Если корневой компонент — капсула со смещением `+88` см, вызов
  `SetRelativeLocation` у корня **перемещает весь актор**, затирая точку спавна. Правильно —
  `USceneComponent`-корень на ступнях, капсула и меш — дочерние (`+88` и `0`). Тогда
  `ActorLocation` = точка на земле, как godot-позиция.
- **UPROPERTY.** Данные для геймплея (сетка высот `Heights`/`Row`/`X0`/`Y0`/`Step`,
  `WalkLimitM`, `Obstacles`) обязаны быть `UPROPERTY` — иначе они **не попадают в карту**;
  визуальный меш `ProceduralMeshComponent` сохранится, а `height_at`/`resolve_position` на
  старте вернут 0 и точка схлопнется в (0,0). Проверка: `unreal/tools/ue_probe_terrain.py`
  (`walk_limit_m=29.2`, `obstacle_count=55`). Плюс страховка — `AVolchiyTerrain::BeginPlay`
  перечитывает `world.json`, если данных нет.

### 2.3. Старт героя и инструменты

- `PlayerStart` ставится `ue_build_level.py` в `starts.player`; но истина о старте — `world.json`
  (`starts.player`), поэтому `AVolchiyHero::BeginPlay` вызывает `PlaceAt` по данным рельефа.
- Enhanced Input собирается **в рантайме** (`UInputAction`/`UInputMappingContext` через
  `NewObject`, цифровые клавиши с `UInputModifierNegate`), чтобы не плодить ассеты.
- Съёмка игрового вида — `unreal/tools/ue_capture_play.py` (PIE + `take_high_res_screenshot`
  с `force_game_view=True`, ракурсы `play_behind/right/front/left`); `get_pie_worlds(False)`
  требует аргумент `include_dedicated_server`.
- Паритетный тест — `unreal/tools/ue_test_hero.py` (PIE, виртуальный ввод через `DebugSetMove`,
  `DebugAttack`): **24/24 ок** — старт godot(1.257, 15.0), высота на рельефе, Idle/Walk/Run,
  спринт быстрее шага, граница 29.2 м не пройдена (27.26), удар/кулдаун, `Attack`, `Hurt`,
  урон 30 → hp 70, смерть, мёртвый не бьёт.

## 3. Волк (этап 3)

### 3.1. Модель ИИ

`AVolchiyWolf` — тоже `APawn` (по образцу героя), состояния портированы из `godot/scripts/wolf.gd`
буквально: `idle → chase → windup → recover → dead`. Числа из `balance.json`: агро 20 м, стоп на
1.9 м, замах 0.45 с, восстановление 0.55 с, кулдаун удара 1.15 с, урон 18, hp 60. Движение —
прямой кинематический шаг по рельефу (`ResolvePositionGodot`), поворот `rotation.y` через
`LerpAngleDeg`; обход препятствий — те же `AvoidAngles`, что в Godot. Урон герою наносится на
фазе `windup` (через интерфейс `IVolchiyCombatTarget`). `AVolchiyGameMode` спавнит волка
из данных `AVolchiyTerrain` (`WolfStartGodot`) и связывает пару герой↔волк.

### 3.2. Ориентация мешей (главное открытие этапа)

Импортированные GLB-модели в UE смотрят **вбок**, а не вперёд: у них «лицо» вдоль локальной оси
`+Y`, тогда как `APawn` в UE «смотрит» вдоль `+X`. На бегу это выглядело как движение боком.
Диагноз поставлен численно, а не на глаз:

- Кость-ориентир: у волка `head - tail` (морда минус хвост), у воина `toe_L - foot_L`
  (носок минус стопа) — геттеры `DebugFacingVector()` на обоих персонажах.
- В паритетном тесте проекция этого вектора на `GetActorForwardVector()`/`RightVector()`:
  до правки `fwd≈0`, `right≈88` см (волк) и `right≈10` см (воин) — меш развёрнут на 90°.
- Лечение — `MeshYawOffsetDeg = -90` (свойство на акторе, применяется в `BeginPlay`
  `WolfMesh/HeroMesh->SetRelativeRotation(FRotator(0, MeshYawOffsetDeg, 0))`). Поскольку поворот
  вокруг Z коммутирует с поворотом актора, один и тот же `-90` годится для любого курса.
- После правки: `fwd≈88` см, `right≈0` — и в тесте, и на кадрах `play_duel_0..3`
  (при yaw 0 волк смотрит в ту же сторону, что герой, — спиной к камере; при 90° — в профиль).

### 3.3. Паритетный тест волка

`unreal/tools/ue_test_wolf.py` (PIE, как у героя): **19/19 ок** — старт godot(2.833, 2.0), спавн
внутри радиуса агро, переход `chase/windup/recover`, сокращение дистанции 10.78→1.90 м, стоп
1.9 м, ориентация меша, удар (hp 100→82), кулдаун, урон героя 40/20/0, смерть (`state=dead`,
клип `Death`), мёртвый не бьёт и не двигается, мёртвый волк не цель.

Для чистоты теста героя волка из GameMode-спавна теперь глушат на входе
(`set_target(None)` + `set_actor_tick_enabled(False)`), иначе он кусал героя и портил проверки
клипов/урона.

### 3.4. Инструменты и сборка уровня

- `unreal/tools/ue_probe_mesh_axis.py` (headless) — габариты/кости импортированной модели.
- `ue_capture_play.py` дополнительно снимает duel-фазу: волк ставится перед камерой и
  прокручивается на 0/90/180/270° (`play_duel_N`). Понадобились полные сигнатуры
  `set_actor_location(v, sweep, teleport)` и `set_actor_rotation(r, teleport_physics)`.
- `ue_build_level.py` строит карту поверх уже открытой `Main` (очистка актёров), а не
  `new_blank_map(True)` — иначе конфликт имени пакета затирал карту пустой. `ue_finalize_level.py`
  под guard'ом: без найденного `VolchiyTerrain` не сохраняет карту (headless-commandlet карту
  не грузит). `Main.umap` пересобран и валиден (6 242 588 Б).

## 4. Мета-системы (этап 4)

### 4.1. Сохранения (`VolchiySave`)

Формат v1 — построчный порт `godot/scripts/save_system.gd`. Слоты `Saved/SaveGames/slot_1.json`
и `autosave.json`; `Saved/settings.cfg` — настройки. Проверка строгая и накапливающая: одна
ошибка в любом поле переводит документ в `invalid`. Диапазоны совпадают с Godot (`seed` 0…2³¹−1,
`kills` 0…1000000, `saved_at` длиной 10…40, `saved_at_unix` 1…4102444800, позиции ±32 м,
`player.hp` 1…100, `wolf.hp` 0…60, `wolf.state` ∈ {`alive`,`dead`} и связка `dead ⇔ hp=0`,
`alive ⇒ hp ≥ 1`, `camera_yaw` ±TAU). Запись атомарная: `.tmp` → контрольное чтение →
старый файл в `.bak` → замена основного; чтение с фолбэком на `.bak`; более новая версия —
немедленный отказ без фолбэка. `load_freshest` берёт свежайший `saved_at_unix` из ручного и
автослота. Автосохранение — только отдельный слот, только победа или выход; ручной (F5) не трогает.

**Найдено тестом:** в первой редакции валидатора вложенные поля читались как `player.x` *внутри*
объекта `player` — запись не проходила собственную проверку. Тест (см. 4.5) поймал это по
`errors=[нет обязательного поля player.x …]`. Исправлено: у читателей появилось отдельное
отображаемое имя (`ReadFloatField(obj, "x", …, TEXT("player.x"))`), сообщения остались как в Godot.

### 4.2. Настройки (`VolchiySettings`)

Порт `game_options.gd` + `display.gd` + `quality.gd`. Один файл `Saved/settings.cfg` с секциями
`[game]` (`autosave`) и `[video]` (`fullscreen`, `resolution`, `quality`), доступ через `GConfig` —
чужие ключи и секции не затираются. Разрешения — те же 6 значений 16:9, допустимый диапазон
320×180…7680×4320. Пресеты `low/medium/high` несут свои числа (масштаб 0.8/1.0/1.0, MSAA 0/0/2,
тени 1024/2048/4096 и 2/2/4 каскада, дальность 42/58/96 м, туман 0.013/0.011/0.009, камера
140/180/230 м) и применяются к рендеру: `r.ScreenPercentage`, `r.MSAACount`, `r.Shadow.MaxResolution`,
`r.Shadow.CSM.MaxCascades`, `r.Shadow.MaxCSMViewDistance`, `r.ViewDistanceScale`, плюс плотность
тумана на актёре `ExponentialHeightFog`. Каскадные доли (`shadow_split_*`) в UE не задаются одной
переменной — они попадают в строку отчёта `DebugQualityApplied`, а не в cvar.

### 4.3. Звук (`VolchiyAudioDirector`)

20 WAV из `godot/assets/audio` импортированы в `/Game/Audio` (`music` и `wind` — петлёй).
Шины `Master/Music/SFX/Ambience/UI` сделаны «логически»: у шины есть ползунок 0…1, громкость
`gain = slider²`, 0 → тишина; звук играется с `VolumeMultiplier = Master × Bus × jitter`. Пул —
6 боевых + 2 UI-плеера (`bIsUISound`, поэтому звук не встаёт на паузу вместе с миром). Вариант не
повторяет предыдущий (как `_pick_variant` в Godot); у боевых повторов небольшой разброс pitch и
громкости, у петель и UI — нет. `ducking` в срезе отсутствует — так и здесь.

### 4.4. HUD и меню паузы (`VolchiyHud`)

Порт `hud.gd` на UMG, дерево строится кодом (без ассетов). Полоски героя и волка (`/100`),
подсказка управления, статусная строка с угасанием, баннеры победы/гибели, строка FPS, меню паузы:
громкости пяти шин, качество, полный экран, разрешение, автосохранение и кнопки
«Продолжить/Сохранить/Загрузить/Выйти». Ключевая деталь: интерфейс собирается в **`RebuildWidget`**,
а не в `NativeConstruct` — `NativeConstruct` вызывается уже *после* того, как Slate забрал корневой
виджет, так что построенное там дерево никогда не появлялось. Обновление идёт из
`AVolchiyPlayerController::Tick`, а контроллер тикает и на паузе (`bShouldPerformFullTickWhenPaused`),
поэтому строки статуса и FPS живы в меню. Паритет с `hud.gd` по цветам, текстам состояний волка
(«настороже/преследует/готовит бросок/переводит дух/повержен») и формату FPS
(`FPS: %d · кадр: %.1f мс · %d×%d · %s`).

### 4.5. Паритетный тест мета-систем

`unreal/tools/ue_test_meta.py` (PIE): **62/62 ок**. Проверяет, что шины дают `slider²`
(Master 1.0, Music 0.64, Ambience 0.7225, UI 0.81), петли музыки и ветра играют, пул SFX ограничен
6 плеерами (10 запросов → принято 6), пауза показывает меню и синхронизирует ползунки, ползунок
0.5 даёт gain 0.25, кнопка «Продолжить» снимает паузу, сохранение по test-пути пишет корректный
JSON v1 и загрузка восстанавливает hp, а битые документы (без `player`, `version=99`, `seed=-5`)
отвергаются, и пресеты `low/high` применяются.

**Важная поправка к методике:** редактор на первых кадрах идёт ~3 FPS, а игровое время реальное —
волк успевал дойти и убить героя прямо во время «мета»-проверок. Тест сразу после старта PIE
**морозит мир паузой** и выключает автосохранение (чтобы не тронуть реальный слот), а в конце
возвращает настройку. Тесты пишут только в `Saved/SaveGames/test_saves/*` и удаляют файлы за собой.

### 4.6. Мета-ввод

`AVolchiyPlayerController` создаёт `UInputAction`/`UInputMappingContext` в рантайме (Enhanced Input):
F5 — сохранить, F9 — загрузить, F3 — FPS, R — новый поход, Esc — пауза. Как в Godot, на паузе
работают только те действия, что помечены `bTriggerWhenPaused` (сохранение, загрузка, рестарт,
пауза), а `F3` — нет: игровой `_unhandled_input` на паузе молчит.

### 4.7. Результаты прогонов

- `ue_test_meta.py` — 62/62 ок (звук, HUD/пауза, сохранения, настройки).
- `ue_test_wolf.py` — 19/19 ок, `ue_test_hero.py` — 25/25 ок (регресса нет).
- Сборка `VolchiyBrodUeEditor` — `Result: Succeeded`.

## 5. Подача сцены (этап 5)

### 5.1. Листва профиля «high» (`AVolchiyFoliage`)

В Godot детализацию сцены даёт профиль «high»: при `world_chunk.gd:set_quality("high")` чанк
пересобирается и к нему добавляются два `MultiMeshInstance3D` — трава (620 травинок) и папоротник
(140), — а также 8 высокодетальных елей и 6 валунов. Расстановка зависит только от `seed`
(`rng.seed = seed * 104729 + 2718` для листвы, `seed * 130363 + 8191` для детализации), поэтому
считается один раз генератором, а не в игре.

- `world_gen.py` научился выводить эти объекты отдельным файлом:
  `python unreal/tools/world_gen.py --out unreal/Data/world.json --foliage-out unreal/Data/foliage.json`.
  Рефактор не тронул сам `world.json` — он побайтово совпадает с прежним (проверено сравнением).
  `foliage.json` (146 КБ) содержит 774 пропа: `tree` 8, `detail` 6, `grass` 620, `fern` 140.
  Держать их в `world.json` не стали: профиль «high» в Godot ещё и удваивает рельеф (193×193),
  из-за чего файл раздувался до 3,1 МБ, а базовая сетка 96×96 остаётся одной и той же.
- `AVolchiyFoliage` — два `UInstancedStaticMeshComponent` (трава, папоротник). Трансформы берутся
  из `foliage.json` (`position` → UE-сантиметры через общий `Volchiy::UeFromGodot`, `yaw` → `-yaw`,
  равномерный `scale`), ровно как сборщик уровня ставит обычные пропы. Коллизий нет, тени
  выключены (`cast_shadow = SHADOW_CASTING_SETTING_OFF` в Godot).
- Высокодетальные ели/валуны (`tree`/`detail`) ISM не нужны: это обычные статик-меш-актёры, их
  ставит тот же цикл сборщика, что и лес (`ue_build_level.py` читает `world.json` + `foliage.json`).
  Инстансы травы/папоротника из общего цикла исключены.

### 5.2. Материал листвы

`assets/high/foliage.gdshader` — двусторонний, `depth_draw_opaque`, цвет смешивается от
`base_color` к `tip_color` по высоте травинки, плюс мелкое ветровое смещение. В UE это `M_Foliage`
(создаётся в `ue_finalize_level.py`): двусторонний, шероховатость 0,96, базовый цвет —
среднее `base`/`tip` (0,22/0,38/0,20). Градиент по высоте и ветер в один материал-константу не
влезают и оставлены на будущее: это уже доработка материала, а не подача сцены.

### 5.3. Качество «high» = листва

`AVolchiyGameMode::ApplyQuality` теперь ещё и показывает/скрывает листву: `SetDetailVisible(quality
== "high")`. Так повторяется поведение `world_chunk.gd:set_quality`, только без пересборки рельефа —
отклонение в том, что UE держит одну сетку рельефа 96×96 (Godot на «high» строил 192×192).
В строку `DebugQualityApplied` добавлено `foliage=<показано>/<всего>`, чтобы это было видно в тесте.

### 5.4. Свет, небо, туман и постеффекты

Godot собирает `Environment` в `world_chunk.gd:_build_environment`; её числовые поля уже лежат в
`world.json` (блок `environment`). `ue_build_level.py:_build_environment` теперь переносит их целиком:

- **Солнце** — направление, цвет (1,00/0,89/0,76) и `shadow_enabled` из Godot, помечено «солнцем
  атмосферы» (`set_atmosphere_sun_light(True)`), поэтому `SkyAtmosphere` считает по нему диск и
  рассеяние. Интенсивность в люксах (`VB_SUN_INTENSITY`, по умолчанию 3,0) — величина UE, а не
  Godot-«энергия 1,25»: у движков разные единицы, значение подобрано по кадрам эталона.
- **SkyLight** — `real_time_capture = true`, яркость = `ambient_light_energy` (0,85): Godot берёт
  свет неба как источник ambient (`AMBIENT_SOURCE_SKY`, вклад 1,0).
- **SkyAtmosphere** — рассеяние Rayleigh/Mie (аналог `ProceduralSkyMaterial`).
- **ExponentialHeightFog** — плотность (0,011 / 0,009 / 0,013 по пресету) и цвет рассеяния
  `fog_light_color` (0,55/0,62/0,67), высотный спад 0.
- **PostProcessVolume** (unbound) — Lumen GI и отражения выставлены явно на уровне, свечение
  выключено (в Godot `glow` не включён), экспозиция — bias 0 и диапазон EV100.

Отличие: у Godot фиксированный линейный тонмаппер (`tonemap_exposure = 1.0`), у UE — авто-экспозиция
по гистограмме. Диапазон EV100 по умолчанию оставлен широким (−10…20), кадры совпадают с прежними;
переменные `VB_EXPOSURE_MIN/MAX/BIAS` позволяют сузить его без правки файла. Это честно записанный
разрыв, а не паритет.

### 5.5. Масштабируемость

«Низкая/Средняя/Высокая» из `quality.gd` прямого аналога в UE не имеют: там качество задаётся
группами масштабируемости `sg.*`. В `FVolchiyQualityPreset` добавлено поле `ScalabilityLevel`
(low 0, medium 1, high 3 = Epic), а `ApplyQuality` выставляет по нему `sg.ViewDistanceQuality`,
`sg.ShadowQuality`, `sg.GlobalIlluminationQuality`, `sg.ReflectionQuality`, `sg.PostProcessQuality`,
`sg.TextureQuality`, `sg.EffectsQuality`, `sg.FoliageQuality`, `sg.AntiAliasingQuality`,
`sg.ShadingQuality`. Godot-поля (`render_scale`, `msaa`, `shadow_atlas`, `camera_far`,
`fog_density`, `shadow_splits`) остаются отдельными cvars/свойствами, как и раньше. В строку
`DebugQualityApplied` добавлено `sg=<уровень>`.

### 5.6. Nanite

Godot-эталон Nanite не использует — это осознанное улучшение UE5: плотная геометрия леса и валунов
рисуется без LOD и поп-ина. Проверено, что Interchange уже собирает Nanite-данные при импорте
статических мешей: сразу после импорта все шесть (`fir`, `fir_variant1/2`, `rock`,
`rock_variant1/2`) имеют `has_valid_nanite_data() = true`. Шаг `ue_finalize_level.py:ensure_nanite`
это подтверждает и, если данных нет, включает Nanite через
`StaticMeshEditorSubsystem.set_nanite_settings`. Скелетные меши (герой, волк, рыцарь) и листва-ISM
(grass/fern) не трогаются.

### 5.7. Результаты прогонов

- Импорт `godot/assets/high` (Interchange) — 8 GLB, 0 ошибок: `grass`, `fern`, `fir_variant1/2`,
  `rock_variant1/2` (+ `pine_variant1/2` за компанию).
- Сборка уровня: рельеф 9409 вершин (96×96), 80 статик-меш-актёров (база + high detail), листва
  трава 620 / папоротник 140, плюс постпроцесс — 89 актёров уровня. Среда собрана без ошибок.
- `ue_test_render.py` — 36/36 ок (листва и материал, три пресета качества и `sg`, рельеф, пропы,
  свет/небо/туман/постэффекты, Nanite).
- Регрессия: `ue_test_hero.py` 25/25, `ue_test_wolf.py` 19/19, `ue_test_meta.py` 62/62.
- Кадры уровня — `%TEMP%/opencode/ue_shots/ue_capture.json` (`overview`, `trail_player`,
  `campfire`, `forest_air`): трава и папоротник на склонах, туман, Nanite-ели.

## 6. Замеры и упаковка (этап 6)

### 6.1. Автономный замер: порт `benchmark_runner.gd`

`AVolchiyBenchmarkRunner` (`Game/VolchiyBenchmark.{h,cpp}`) — порт `godot/scripts/benchmark_runner.gd`.
Флаг назван `-vbbench`, а не `-benchmark`: у UE уже есть собственный `-benchmark`
(`FApp::SetBenchmarking`), который включает фиксированный шаг времени и меняет подсчёт времени
кадра в `stat unit` — для честного FPS это недопустимо.

- Аргументы: `-vbbench-seconds` (1…600, по умолчанию 15), `-vbbench-width`/`-vbbench-height`
  (320…7680 / 180…4320), `-vbbench-quality` (`low`/`medium`/`high`, как `--quality=` в Godot;
  профиль применяется, но в `settings.cfg` не пишется), `-vbbench-output`,
  `-vbbench-screenshot`, `-vbbench-hud` (1 — кадр вместе с HUD, как Godot-эталон; 0 — только
  3D-вид).
- Прогрев 2 с и не меньше 60 кадров, затем замер; метрики как в Godot: средний FPS, 1% low, p95,
  p99, медиана, максимум и минимум времени кадра. Определение 1% low — «средний FPS по самым
  медленным 1% кадров: `1000·n / Σ мс`».
- Честный FPS: снято сглаживание кадров (`bForceDisableFrameRateSmoothing`), `t.MaxFPS=0`,
  `r.VSync=False` (и в `DefaultEngine.ini`); автосохранение выключено прямым полем
  `bAutosaveEnabled`, без записи `settings.cfg`.
- Сценарий без GUI-ввода (порт `_drive_scenario`): сближение с волком, «дыхание» камеры
  (`yaw`/`pitch`/`distance`), удары; после победы или гибели — новый поход. Перед съёмкой кадра
  пауза 0,35 с, чтобы камера снова встала за героем (в Godot кадр тоже снимается следующим
  отрисованным кадром) — поэтому на PNG видно живую сцену.
- Кадр — штатный `FScreenshotRequest` (HUD через Slate), отчёт — JSON в UTF-8 без BOM рядом с PNG;
  имя адаптера берётся из RHI (`GRHIAdapterName`), потому что `GetPrimaryGPUBrand` на этой машине
  отдаёт заглушку «GenericGPUBrand». Выход с кодом 0/1.
- Панель машины — 1920×1080, поэтому окно 2560×1440 система урезает (в Godot borderless окно
  2560×1440 действительно создавалось, то есть нагрузка была настоящей 1440p). Чтобы сравнение
  нагрузки осталось честным, при урезанном окне включается суперсэмплинг: `r.ScreenPercentage` =
  √(площадь запроса / площадь окна) — для «2560×1440» на панели 1080p это 133,33 % (та же
  пиксельная нагрузка). В отчёте это видно по `supersampled`, `screen_percentage` и `render`
  (фактическое разрешение рендера); PNG снимается в размере окна, о чём сказано в `window_note`.
  Смена нагрузки применяется один раз до начала замера (прогрев начинается заново).

### 6.2. Упаковка Windows Shipping

`unreal/tools/package_windows.ps1` — RunUAT `BuildCookRun -clientconfig=Shipping -cook -build
-stage -pak -archive`, затем копирует `unreal/Data/*.json` в `<архив>/Data`: `FVolchiyBalance`
ищет `../Data/balance.json` от `FPaths::ProjectDir()`, а в упакованной сборке проект лежит в
`<архив>/VolchiyBrodUe/`, значит данные — в `<архив>/Data`.

По ходу отладки нашлись две ловушки Windows PowerShell:

- `DirectoryInfo.Parent.ToString()` возвращает только имя папки (например, `windows`), поэтому
  `Join-Path $paksDir.Parent.Parent.Parent 'Data'` давал относительный путь `windows\Data` и данные
  уезжали в `<repo>/windows/Data`. Исправлено на `.FullName`.
- Скрипты `.ps1` сохранены в UTF-8 **с BOM**: без BOM Windows PowerShell 5.1 читает русские
  комментарии как ANSI и падает с ошибкой разбора (`TerminatorExpectedAtEndOfString`).

`unreal/tools/run_benchmark.ps1` гоняет упакованный `...-Win64-Shipping.exe` (корневой
`VolchiyBrodUe.exe` — лишь 174-КБ заглушка) по нескольким разрешениям и снимает занятую
видеопамять через `nvidia-smi`. Shipping-сборка **лог-файл не пишет** (`-abslog` файла не создаёт,
каталог `Saved` в архиве пуст), поэтому единственный машинный отчёт — JSON, и опираться на лог
нельзя. Вместо этого отчёт сам подтверждает источник чисел баланса: `balance_json_loaded` и
`balance_json_path`, а отсутствие `balance.json` — ошибка прогона (иначе замер молча шёл бы на
значениях по умолчанию).

Между прогонами скрипт держит паузу 4 с (окну и GPU нужно полностью освободиться: без паузы
новый процесс изредка падал на старте без отчёта) и один раз повторяет прогон, если JSON не
появился. Флаг `-Repeat N` делает N прогонов на разрешение и берёт **медианный по среднему FPS**
(разброс печатается как `SpreadFps`): на 1080p расхождение между прогонами доходит до ~7 %, поэтому
в отчёт попадает медиана, а не единственный замер.

### 6.3. Результаты замеров

Машина: RTX 3080 10 ГБ, драйвер 621.47, D3D12 (SM5), Windows; дисплей 1920×1080. Упакованная
Shipping-сборка, 30 с замера, HUD включён, медиана трёх прогонов (разброс в скобках); VRAM — пик
`nvidia-smi memory.used` за прогон.

| Разрешение | Профиль | Avg FPS | 1% low | p95, мс | VRAM, МБ | Разброс avg FPS |
|---|---|---|---|---|---|---|
| 1920×1080 | medium | 287,5 | 241,2 | 3,783 | 1883 | 286,5–288,2 |
| 2560×1440\* | medium | 193,7 | 170,3 | 5,468 | 2140 | 192,9–193,8 |
| 1920×1080 | high | 209,2 | 178,7 | 5,108 | 2074 | 208,6–209,5 |
| 2560×1440\* | high | 146,5 | 131,9 | 7,158 | 2329 | 146,4–147,0 |

\* Панель 1920×1080 урезает окно 2560×1440, поэтому нагрузка 1440p задана суперсэмплингом
(`r.ScreenPercentage` 133,33 %: рендер 2560×1440 → даунсэмпл в окно). PNG-кадр при этом 1920×1080 —
это видно по полям `render` (2560×1440), `window` (1920×1080) и `supersampled` в JSON.

Контрольные числа отчёта: p99 3,993 / 5,737 / 5,386 / 7,436 мс; медиана кадра
3,463 / 5,147 / 4,764 / 6,811 мс; ОЗУ процесса ≈0,94 ГБ; текстурный пул 600 МБ (medium) /
1000 МБ (high) при 10 053 МБ выделенной видеопамяти. Во всех четырёх отчётах `ok=true`,
`errors=[]`, `balance_json_loaded=true` и путь `<архив>/Data/balance.json` — значит числа баланса
из упакованной сборки действительно читаются (та самая правка копирования `Data`).

Упаковка: `RunUAT BuildCookRun` (Shipping, `-pak`, `-archive`) — успешно, время cook+package
**78,1 с**, размер архива **631,3 МБ**. Корневой `VolchiyBrodUe.exe` — лишь заглушка
174 080 Б (SHA-256 `A5B07847…A72F8`), настоящий монолитный бинарник
`VolchiyBrodUe\Binaries\Win64\VolchiyBrodUe-Win64-Shipping.exe` — 189 791 744 Б, SHA-256
`7B1B5B4A…109DD4`. Данные мира (`balance.json`, `foliage.json`, `world.json`) лежат в `<архив>\Data`.

#### Честное сравнение с Godot (тот же 3080, профиль high)

Godot-числа — `docs/evidence/3080/stage2/finalvariants-1080.json` и `finalvariants-1440.json` (та же
машина, тот же порядок: прогрев 2 с, затем 30 с замера, VSync выключен). Важное различие: у Godot
`renderer: gl_compatibility` (OpenGL-рендер без GI и отражений), у UE `D3D12 (SM5)` с Lumen,
Nanite, VSM и атмосферным небом.

| Разрешение | Godot avg / 1% low / p95 | UE avg / 1% low / p95 | Отношение avg |
|---|---|---|---|
| 1920×1080 | 732,7 / 513,5 / 1,715 мс | 209,2 / 178,7 / 5,108 мс | Godot 3,50× быстрее |
| 2560×1440 | 692,4 / 451,8 / 1,772 мс | 146,5 / 131,9 / 7,158 мс | Godot 4,73× быстрее |

Разрыв ожидаемый и честный: у UE включены Lumen (GI + отражения), Nanite, виртуальные
shadow maps и атмосферное небо, у Godot — OpenGL-рендер Compatibility без GI и отражений.
По 1 % low Godot быстрее в 2,9–3,4×, по p95 кадра — в 3,0–4,0×. При этом 1440p дорожает в UE
сильнее (193,7 → 146,5 avg, −24 %), чем в Godot (732,7 → 692,4, −5 %): экранные эффекты
Lumen/TSR масштабируются с разрешением почти линейно. То есть на 3080 обе версии далеки от
потолка, но запас у UE меньше.

Проверка на HD 620 (встроенная графика, на которой снимали Godot-эталон `godot-benchmark.json`)
для UE пока не сделана: такой машины под рукой нет, поэтому пункт остаётся со статусом
«требует проверки на HD 620 после возврата». Единственное измерение, которое для этого нужно, —
`-vbbench-quality=medium` на 1280×720 (в Godot там 61,83 avg FPS / 1% low 35,09 / p95 21,731 мс).

### 6.4. Проверки

- `ue_test_benchmark.py` — 55/55 ок (разбор аргументов: границы, `key=value` и `key value`,
  пропуск значения, профиль качества; метрики: 1% low, p95/p99 по ближайшему рангу, медиана,
  пустой набор без деления на ноль; суперсэмплинг: 1080p←1440p = 133,33 %, 720p←1080p = 150 %,
  окно больше запроса и совпадение размеров → 100 %, битые размеры → 100 %, ограничение 400 %).
- Регрессия (после правок раннера): `ue_test_hero.py` 25/25, `ue_test_wolf.py` 19/19,
  `ue_test_meta.py` 62/62, `ue_test_render.py` 36/36.
- `git diff --check` — чисто; `index.html`, `godot/` и `main` не тронуты.

