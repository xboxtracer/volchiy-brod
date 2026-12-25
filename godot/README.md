# Волчий брод — Северный тракт · вертикальный срез Godot

Отдельный проект Godot 4.8 (GDScript, Compatibility / `gl_compatibility`, без C#, аддонов и
внешних зависимостей). Один чанк 64×64 м, воин от третьего лица, один волк, HUD, звук,
сохранения, экспорт `.exe` и автономный benchmark. Браузерная версия в корне репозитория
остаётся рабочей и этим проектом не затрагивается.

> **Статус на 25.12.2026.** Вертикальный срез работает: импорт GLB/WAV, 6 headless-тестов,
> визуальный плейтест (25 проверок, 6 кадров 1280×720), экспорт Windows x64 и benchmark
> выполнены. Итоги и ограничения — в [docs/godot-vertical-slice.md](../docs/godot-vertical-slice.md).
> Это проба переноса, а не полная замена браузерной игры: XP, уровни, лут, экипировка, квесты,
> другие враги, карта и survival-crafting в срез не входят.

## Быстрый старт (Windows PowerShell)

Рабочий каталог — корень репозитория (там, где лежит `godot/`). Пути ниже — для этой машины;
на другой машине укажите свой путь к Godot 4.8 stable.

```powershell
$Godot = 'C:\Users\Курбатов\Tools\Godot-4.8\Godot_v4.8-stable_win64_console.exe'

# 1. Импорт ресурсов (GLB, WAV, SVG) — нужен после изменения ассетов.
& $Godot --headless --path godot --import

# 2. Обычный запуск (окно 1280×720, Compatibility).
& $Godot --path godot

# 3. Готовый экспортированный файл (лежит локально, каталог build/ игнорируется git).
& 'C:\Users\Курбатов\new\godot\build\windows\VolchiyBrod.exe'
```

Без импорта GLB будут использованы примитивные запасные силуэты, а `test_slice.gd` не пройдёт
проверку моделей — это ожидаемо до `--import`. Для сборки `.exe` нужны официальные шаблоны
экспорта Godot 4.8 (установлены в `%APPDATA%\Godot\export_templates\4.8.stable`).

## Профили качества

В паузе (Esc → «Качество») выбираются три профиля. Выбор хранится отдельно от сохранений
игры в `user://settings.cfg` (`[video] quality=...`); смена качества не меняет HP, волка,
инвентарь, позицию или слоты сохранения.

| Профиль | 3D-масштаб | MSAA | Атлас теней | Каскады / дальность | Туман | Дальность камеры | Назначение |
|---|---:|---|---:|---|---:|---:|---|
| Низкая | 0.8× | выкл. | 1024 | 2 / 42 м | 0.013 | 140 м | облегчённый режим для слабых ПК |
| Средняя (по умолчанию) | 1.0× | выкл. | 2048 | 2 / 58 м | 0.011 | 180 м | исходные настройки среза, 60 FPS на HD 620 |
| Высокая | 1.0× | 2× | 4096 | 4 / 96 м | 0.009 | 230 м | для дискретной видеокарты (RTX 3080 и др.) |

Профиль можно задать на запуск: `VolchiyBrod.exe -- --quality=high` (или `--quality low`).
CLI-значение имеет приоритет над `settings.cfg` и не перезаписывает его. «Высокая» на
HD 620 в замерах даёт около 33 FPS — это стенд для 3080, не для текущего ноутбука.
Атлас теней остаётся 16-битным, как в исходном project setting: 32-битный вариант заметно
снижал FPS даже на «Средней».

В High на показательном участке используются сетка рельефа 193×193, бесшовные карты мха и
гравия, до 620 травяных и 140 папоротниковых MultiMesh-экземпляров, а также 8 дополнительных
елей и 6 камней из трёх вариантов каждого типа. Дополнительные модели распределяются по обеим
сторонам дороги. В Medium/Low остаются исходные сетка 97×97 и раскладка объектов. High-detail
замеры и скриншоты опубликованы в `docs/godot-vertical-slice.md`.

## Управление

| Клавиша | Действие |
|---|---|
| WASD | движение относительно камеры |
| Shift | бег (6.6 м/с вместо 4.2) |
| Мышь (при захвате) | орбитальная камера: yaw и наклон в пределах −10°…62° |
| Колесо мыши | дистанция камеры 3.6…10.5 м |
| ЛКМ / J | один удар с дугой 124°, дальностью 2.7 м и окном перезарядки 0.68 с |
| F5 | сохранить слот 1 (`user://saves/slot_1.json`) |
| F9 | загрузить самый свежий валидный слот (слот 1 или автосейв) |
| R | новый поход после победы или гибели героя |
| F3 | показать/скрыть панель FPS (кадр, разрешение, метод рендера) |
| Esc | пауза, ползунки громкости, выбор качества, кнопки Продолжить / Сохранить / Загрузить |
| Клик по сцене | вернуть захват мыши (после паузы, потери фокуса или выхода из окна) |

Старт: детерминированный seed 1337, герой на тропе лицом на север (yaw камеры 0), волк
впереди на тропе в пределах видимости. Победа — волк убит за 3 удара воина (20 урона при
60 HP); герой погибает от 6 ударов волка (18 урона при 100 HP). Числа и формула — только в
`scripts/balance.gd`. После победы пишется автосейв в отдельный файл, после гибели — экран
«Вы пали»; `R` запускает новый поход с полным здоровьем и живым волком.

Удар: при нажатии герой доворачивается к волку, если тот в пределах 2.7 + 1.3 м и не дальше
55° от направления камеры; иначе — по направлению камеры. Урон применяется один раз в
активной фазе (0.28 с от начала), затем проверяются дистанция и дуга. Анимация — Tween по
узлу `SwordPivot`, а если его нет в модели — Tween по корню модели (без правки GLB).
Волк проходит `idle → chase → windup → recover → dead`, бьёт только если в момент удара
цель в пределах 2.6 м (уход за время замаха = промах), обходит круговые препятствия
локальными пробами.

## Структура

```
godot/
  project.godot          Godot 4.8, gl_compatibility, 1280×720, input map
  export_presets.cfg     Windows Desktop, x86_64, embed_pck, build/windows/VolchiyBrod.exe
  scenes/main.tscn       корневой Node3D со скриптом game.gd
  scripts/
    balance.gd           единый источник боевых чисел, формула урона, валидатор целей
    save_system.gd       JSON v1: атомарная запись, .bak, отказ новой версии, валидация
    world_chunk.gd       чанк 64×64: рельеф/тропа/цвета, GLB, свет, небо, туман, препятствия
    model_library.gd     загрузка GLB (нормализует корень NorthTractAssets → Pine/Warrior/…)
    quality.gd           профили Низкая/Средняя/Высокая, CLI, settings.cfg, применение
    player.gd            герой: движение, удар, дуга, Tween-SwordPivot, урон
    wolf.gd              один волк: агрессия, погоня, удар по дистанции, смерть
    camera_rig.gd        орбитальная камера, ограничения, тряска
    audio_director.gd    шины, квадратичная кривая громкости, пулы one-shot, петли
    hud.gd               здоровье, подсказки, статусы, FPS, пауза и ползунки
    game.gd              главная сцена: состояние, сохранения, пауза, новый поход, benchmark
    benchmark_runner.gd  автономный сценарий, frame times, JSON+PNG через viewport
    input_actions.gd     runtime-гарантия действий ввода (страховка к project.godot)
    world_constants.gd   границы чанка, коридор тропы, стартовые позиции
  assets/audio/          20 оригинальных WAV (PCM 16 бит, 44100 Гц), сгенерированы Node
  assets/models/         5 оригинальных GLB из ветки godot-art + .import
  tools/gen_audio.mjs    детерминированный синтезатор WAV
  tools/gen_input_map.mjs генератор секции [input] для project.godot
  tests/
    test_balance.gd, test_save.gd, test_audio.gd, test_slice.gd,
    test_benchmark.gd, test_quality.gd, test_support.gd, playtest_visual.gd
  README.md              этот файл
art-source/blender/      исходник .blend, скрипты сборки/проверки и превью (см. docs/godot-art.md)
docs/godot-vertical-slice.md — итоговый отчёт, журнал Game Loop и ограничения
docs/remote-3080.md      — чек-лист первого замера на 3080-ПК
docs/evidence/           JSON/PNG финального benchmark
docs/images/             превью ассетов и кадры визуального плейтеста
```

## Сохранения

* `user://saves/slot_1.json` — F5 / кнопка «Сохранить».
* `user://saves/autosave.json` — только после победы над волком.
* Пути — экспортируемые свойства `save_path` и `autosave_path` главной сцены; тесты
  подставляют только `user://test_saves/...` и убирают за собой.
* Формат: JSON, `version: 1` (int), простые данные: `seed`, `saved_at` (ISO UTC),
  `saved_at_unix`, `kills`, `player{x,z,hp}`, `wolf{state: alive|dead, x,z,hp}`,
  `camera_yaw`. Никаких Node/Resource/store_var.
* Запись: проверка данных → `<slot>.tmp` → контрольное чтение → старый primary в `.bak`
  (предыдущий `.bak` заменяется) → `.tmp` на место primary. Каждый шаг проверяется;
  ошибка возвращается вызывающему и показывается в HUD.
* Загрузка: primary проверяется и валидируется (обязательные поля, диапазоны, конечные
  числа, целые как int, hp волка согласован с alive/dead). При повреждённом/невалидном
  primary читается `.bak`; при `version > 1` — отказ **без** подстановки `.bak`.
  F9 берёт самый свежий по `saved_at_unix` валидный слот; если хотя бы один слот новее
  поддерживаемой версии, загрузка отклоняется, чтобы не откатиться молча на старое.
* Известное ограничение: `FileAccess.flush()/close()` не вызывает `fsync`, поэтому
  внезапное отключение питания сразу после записи теоретически может потерять самый
  свежий файл (`.bak` при этом остаётся). Миграция пока одна — версия 1, шагов нет;
  каркас пошаговой миграции и отказ версий < 1 / > 1 реализованы.

## Звук

* Шины: `Master`, дочерние `Music`, `SFX`, `Ambience`, `UI` (создаются в `AudioDirector`).
* Ползунок 0..1 → `gain = slider²`; 0 → mute; иначе `linear_to_db(gain)`. Проверка:
  0 → mute, 0.5 → 0.25 (−12.04 дБ), 1 → 1 (0 дБ).
* Плееры: 1 Music, 1 Ambience (петли), пул из 6 SFX и 2 UI. Все на именованных шинах,
  базовая громкость 0 дБ. У боевых повторов — случайный pitch (≤ ±7%) и volume_db (≤ ±1.5 дБ)
  и выбор варианта, отличного от предыдущего; у UI и петель разброса нет.
* События: `swing` (3 варианта), `hit` (3), `wolf_growl` (2), `wolf_hurt` (2),
  `wolf_death`, `player_hurt` (2), `victory`, `defeat`, `ui_click`, `ui_confirm`, `ui_deny`.
  Петли: `music.wav` (16 с), `wind.wav` (12 с) со склейкой кроссфейдом.
* Все WAV синтезированы `tools/gen_audio.mjs` (шум, синусы, огибающие; без чужих сэмплов).
  Повторить: `node godot/tools/gen_audio.mjs` (нужен Node 20+). Файлы детерминированы.
* **Честно:** проверены программно только заголовки/PCM/не-тишина, шины, маршрутизация,
  кривая и наличие вариантов. На слух микс не прослушан, LUFS/true peak не измерялись;
  заявлений о качестве микса нет.

## Автотесты (headless, GDScript, `extends SceneTree`)

Из корня репозитория (перед первым прогоном нужен `--import`):

```powershell
& $Godot --headless --path godot --script res://tests/test_balance.gd
& $Godot --headless --path godot --script res://tests/test_save.gd
& $Godot --headless --path godot --script res://tests/test_audio.gd
& $Godot --headless --path godot --script res://tests/test_slice.gd
& $Godot --headless --path godot --script res://tests/test_benchmark.gd
& $Godot --headless --path godot --script res://tests/test_quality.gd
```

Успех — код возврата 0 и маркеры `TEST_BALANCE ok`, `SAVE_ROUNDTRIP ok` (плюс `TEST_SAVE ok`),
`TEST_AUDIO ok`, `TEST_SLICE ok`, `TEST_BENCHMARK ok`, `TEST_QUALITY ok`. Провал — `FAIL` и код 1. Тесты не
используют GUI-ввод (кроме `Input.action_press` и синтетического `InputEventAction`) и не
читают/не пишут реальные слоты: только `user://test_saves/...` с уборкой в конце.
`test_slice.gd` требует после `--import` настоящие GLB (source == `glb`) и проверяет
корни `Warrior`, `Wolf`, `Pine`, `Rock`, `Campfire`; `SwordPivot` найден в `warrior.glb`.
`test_audio.gd` и `test_slice.gd` при выходе печатают предупреждения Godot об оставшихся
объектах/ресурсах (код 0, проверки пройдены); это известный технический долг тестов.

### Визуальный плейтест в окне 1280×720

```powershell
& $Godot --path godot --script res://tests/playtest_visual.gd
```

Скрипт сам проходит сцену игровыми действиями (движение, мышь, удар, три удара до победы,
R, F5/F9, Esc), печатает 25 проверок и сохраняет 6 PNG в `godot/.tmp/playtest/` (каталог
игнорируется git). Успех — `PLAYTEST_VISUAL ok`. Он не использует пользовательские слоты и
не удерживает указатель мыши между шагами. Это автоматизированный внутриигровой плейтест,
а не ручное управление физической мышью.

## Экспорт и benchmark

Шаблоны экспорта Godot 4.8 должны быть установлены. Каталог `godot/build/windows` нужно
создать заранее — иначе Godot 4.8 сообщает «Указанный путь экспорта не существует».

```powershell
New-Item -ItemType Directory -Force -Path godot\build\windows | Out-Null
& $Godot --headless --path godot --export-release "Windows Desktop" build/windows/VolchiyBrod.exe
# результат: godot\build\windows\VolchiyBrod.exe (PCK встроен, x86_64, release, ~101 МиБ)
```

Замер (после `--` идут пользовательские аргументы; vsync отключается кодом, окно по умолчанию 1280×720,
рендер Compatibility из `project.godot`, 2 с прогрева и минимум 60 кадров, затем автономный
сценарий: сближение с волком, движение камеры, удары, новый поход после победы/гибели):

```powershell
$exe = 'C:\Users\Курбатов\new\godot\build\windows\VolchiyBrod.exe'
& $exe -- --benchmark --benchmark-seconds=15 --quality=medium `
  --benchmark-output=C:\Users\Курбатов\new\docs\evidence\godot-benchmark.json `
  --benchmark-screenshot=C:\Users\Курбатов\new\docs\evidence\godot-benchmark.png

# Профиль для 3080-стенда (на HD 620 не включать):
& $exe -- --benchmark --benchmark-seconds=30 --quality=high `
  --benchmark-width=2560 --benchmark-height=1440 `
  --benchmark-output=C:\temp\3080-high.json --benchmark-screenshot=C:\temp\3080-high.png
```

`--benchmark-width` (320…7680) и `--benchmark-height` (180…4320) задаются независимо,
целыми числами через `=` или пробел. Например, `--benchmark-width 1920 --benchmark-height 1080`.
Без `--benchmark` параметры не действуют. При размере от ширины или высоты экрана окно
открывается без рамки; на меньшем мониторе часть окна может быть за пределами экрана.
Изменение размера в ходе измерения или несовпадение окна, viewport и PNG с запросом — ошибка.
У Low внутренний 3D-масштаб остаётся 0.8× независимо от размера кадра.

Код 0 — JSON и PNG записаны; иначе 1 и `BENCHMARK_FAIL ...` в stderr. Скриншот берётся из
`get_viewport().get_texture().get_image()` после `RenderingServer.frame_post_draw` и
сохраняется без масштабирования. JSON содержит:
`avg_fps`, `low_1pct_fps` (средний FPS по самым медленным 1% кадров = 1000·n/Σмс),
`p95_frame_ms`, `p99_frame_ms`, `median_frame_ms`, `max_frame_ms`, `avg_frame_ms`, `frames`,
`duration_seconds`, `measured_duration_seconds`, `warmup_seconds`, `warmup_frames`,
`window`, `viewport`, `window_requested`, `renderer`, `current_method`, `rendering_driver`,
`adapter_name`, `adapter_vendor`, `engine_version`, `os`, `timestamp`, `screenshot`, `ok`,
`errors`, `quality`, `quality_preset`, `viewport_scaling_3d`, `viewport_msaa_3d`.
Benchmark не читает и не пишет реальные сохранения, не захватывает мышь и не
зависит от GUI-ввода. Обычный запуск benchmark-режим не включает.

## Вне рамок среза

XP, уровни, лут, экипировка, квесты, другие враги, карта и сохранения браузерной версии не
реализуются и не изменяются. `index.html`, корневые исходники и `main` не трогаются.
