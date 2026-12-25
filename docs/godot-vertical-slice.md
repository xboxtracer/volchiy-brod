# Godot: вертикальный срез «Волчий брод — Северный тракт»

Ветка разработки: `godot-code` (worktree `.worktrees/godot-code`). План и границы —
[godot-migration-plan.md](godot-migration-plan.md). Проект — `godot/`, инструкция по запуску —
[godot/README.md](../godot/README.md).

## Статус

| Этап | Состояние | Доказательство |
|---|---|---|
| Фаза 1. Код, звук, тесты, док без запуска Godot | **выполнена** | коммит в `godot-code`; `git diff --check`; статическая проверка скриптов Node (скобки, пути `res://`, WAV) — см. ниже |
| Слияние GLB из `godot-art` | ожидает лид | моделей в `godot-code` на момент коммита фазы 1 нет; код рассчитан на контракт имён |
| Фаза 2. Импорт, headless-тесты, запуск, экспорт, benchmark | **не выполнялась** | ждёт сигнал лида «слот свободен»; результатов нет и они не заявляются |

Запрет фазы 1: Godot, Blender и иные тяжёлые приложения не запускались. Всё, что ниже
написано о тестах и benchmark, — **что именно они проверяют и как запускаются**, а не
полученные результаты. Реальные выводы появятся в разделах «Журнал фазы 2» и «Game Loop».

## Что реализовано

| Требование плана | Где | Как |
|---|---|---|
| Godot 4.8, GDScript, Compatibility, 1280×720 | `godot/project.godot`, `scenes/main.tscn` | `config/features=PackedStringArray("4.8","GL Compatibility")`, `renderer/rendering_method="gl_compatibility"`, viewport 1280×720, `scenes/main.tscn` — главная сцена |
| Ввод WASD/Shift/attack/save/load/restart/F3/Esc | `project.godot` `[input]` + `scripts/input_actions.gd` | действия `move_forward/back/left/right`, `sprint`, `attack` (ЛКМ+J), `quick_save` (F5), `quick_load` (F9), `restart` (R), `toggle_fps` (F3), `pause` (Esc); runtime-помощник добавляет недостающее, если карта не загружена |
| Чанк 64×64 м, сид, тропа, рельеф | `scripts/world_chunk.gd` | `height_at(x,z)` — детерминированная функция от seed (фазы RNG, тропа `path_x(z)`, холмы, гряда у краёв); меш 97×97 вершин (5632 треугольника) с `ARRAY_VERTEX/NORMAL/COLOR/INDEX`; 38 елей, 16 валунов, костёр; `resolve_position`/`is_free` — круговые препятствия без физдвижка |
| Северная атмосфера | `world_chunk.gd` | `WorldEnvironment` с `ProceduralSkyMaterial` (холодное небо, тёплый горизонт), туман (плотность 0.011), тёплый `DirectionalLight3D` с тенями, мерцающий `OmniLight3D` у костра, дальние гребни и подложка за чанком |
| Модели из `res://assets/models/{pine,rock,campfire,warrior,wolf}.glb` | `scripts/model_library.gd` | `PackedScene.instantiate()` без правки GLB; корни ожидаются `Pine`, `Rock`, `Campfire`, `Warrior`, `Wolf`; до импорта GLB — примитивные запасные силуэты (`source=="fallback"`), после — `glb`; `SwordPivot` ищется в `Warrior` |
| Игрок от третьего лица | `scripts/player.gd`, `scripts/camera_rig.gd` | WASD относительно yaw камеры; Shift-бег; орбитальная камера: yaw/наклон мышью при захвате, наклон −10°…62°, дистанция 3.6…10.5 м, колесо; клик по сцене возвращает захват; Esc открывает паузу и отпускает мышь |
| Один удар, дуга, окно | `player.gd`, `balance.gd` | `try_attack()` не чаще `ATTACK_COOLDOWN=0.68 с`; удар 124° (`±62°`), дальность 2.7 м; активная фаза на 0.28 с; урон один раз; мягкое доворачивание к волку (2.7+1.3 м, ±55°); Tween `SwordPivot` (замах→дуга→фиксация→возврат), при отсутствии — Tween корня модели |
| Формула урона, цели | `scripts/balance.gd` | `damage(attack, defense) = max(MIN_DAMAGE, round(attack*100/(100+defense)))`; `attack<=0 → 0`; защита <0 → 0; одно округление; `validate()` и `table_lines()` |
| Цели 3 / 6 | `balance.gd` | воин 20 урона × 3 = 60 HP волка; волк 18 урона × 6 = 108 ≥ 100 HP героя (после 5 ударов HP 10) |
| Волк | `scripts/wolf.gd` | один экземпляр; `idle→chase→windup→recover→dead`; агрессия ≤20 м; при `windup` 0.45 с стоит, удар наносится при дистанции ≤2.6 м в момент удара (ушёл — промах); кулдаун 1.15 с; получение урона/вспышка, смерть с Tween; локальный обход препятствий поворотом направления |
| Победа/смерть/новый поход | `scripts/game.gd` | смерть волка → `kills += 1`, `victory`, автосейв в отдельный слот (`autosave_path`), баннер; 0 HP героя → «Вы пали», F9 доступен; R (при `is_game_over()`) или `new_campaign()` → полный сброс (seed проекта, HP, волк, kills 0, камера) |
| HUD | `scripts/hud.gd` | здоровье героя и волка (ProgressBar + числа), статус волка, подсказки, сообщения сохранения/загрузки, баннер победы/смерти, FPS-панель по F3 (FPS, мс кадра, разрешение, метод рендера), стартовая подсказка |
| Пауза и звук | `hud.gd`, `game.gd`, `audio_director.gd` | Esc/кнопка → `tree.paused=true`, HUD `PROCESS_MODE_ALWAYS`; панель с ползунками Master/Music/SFX/Ambience/UI (0…1), кнопки Продолжить/Сохранить/Загрузить; снятие паузы снова захватывает мышь и не блокирует ввод; в паузе работают F5/F9/R |
| Звук | `audio_director.gd`, `assets/audio/*.wav`, `tools/gen_audio.mjs` | 20 оригинальных WAV; шины Master←Music/SFX/Ambience/UI; `gain=slider²`, 0 → mute, иначе `linear_to_db`; петли music/wind; пулы 6 SFX + 2 UI; вариации и малый разброс pitch/volume только у боевых повторов |
| Сохранение v1 | `scripts/save_system.gd` | см. раздел ниже |
| Benchmark | `scripts/benchmark_runner.gd`, `game.gd` | аргументы после `--`; окно 1280×720, vsync off, 2 с прогрева, автономный сценарий, frame times, JSON + PNG viewport, код 0/1; реальные слоты не трогает |
| Экспорт | `export_presets.cfg` | `Windows Desktop`, `x86_64`, `embed_pck=true`, путь `build/windows/VolchiyBrod.exe`, без своих шаблонов |
| Автотесты | `godot/tests/*.gd` | 4 независимых `extends SceneTree`, маркеры и коды возврата; пишут только в `user://test_saves/` |

**Осознанно вне среза:** XP, уровни, лут, экипировка, квесты, другие враги, карта,
survival-crafting, перенос браузерных сохранений. Браузерные исходники, `main`,
`index.html`, `art-source/` и план не изменялись.

## Баланс

| Атакующий → цель | HP цели | Атака | Защита | Урон | Ударов | Цель |
|---|---:|---:|---:|---:|---:|---|
| Воин → Волк | 60 | 20 | 0 | 20 | 3 | 2–4 |
| Волк → Воин | 100 | 18 | 0 | 18 | 6 | 5–8 |

`hits_to_kill(hp, dmg) = ceil(hp/dmg)`; при `dmg<=0` → −1. `test_balance.gd` печатает эти
строки, проверяет формулу на 80 парах attack×defense, границы (defense 0, defense 10⁶ и
10⁹ → минимум 1, attack 0/отрицательный → 0, отрицательная защита = 0), однократное
округление (2.5 → 3), монотонность, `hits_to_kill` и `Balance.validate()`. UI и логика
берут числа/подписи из `Balance` и `player.max_hp`/`wolf.max_hp`, не дублируют их.

## Сохранение (v1)

```json
{
  "version": 1,
  "seed": 1337,
  "saved_at": "2026-12-25T10:00:00Z",
  "saved_at_unix": 1798192800.0,
  "kills": 0,
  "player": {"x": 1.25, "z": 14.5, "hp": 100},
  "wolf": {"state": "alive", "x": 2.5, "z": 2.0, "hp": 60},
  "camera_yaw": 0.25
}
```

* Слоты: `user://saves/slot_1.json` (F5) и `user://saves/autosave.json` (победа).
  `@export save_path`, `autosave_path` главной сцены позволяют тестам уйти в `user://test_saves`.
* `saved_at` — ISO-UTC из `saved_at_unix`; `saved_at_unix` — монотонно растущий штамп
  (`max(now, last+0.001)`), чтобы «самый свежий» слот определялся однозначно.
* Запись (`save_atomic`): `migrate()`-проверка → каталог → `.tmp` → `flush/close` →
  контрольное чтение `.tmp` → старый primary в `.bak` (старый `.bak` удаляется) → `.tmp`
  в primary; каждая ошибка возвращается `{ok:false,error,message}` и показывается в HUD.
* Загрузка (`load_file`): primary; если primary отсутствует/битый/невалидный — `.bak`;
  если primary или `.bak` имеют `version > SAVE_VERSION` — `status="newer_version"`,
  `ok=false`, `.bak` не подставляется. Нет файлов → `missing`. `load_freshest(paths)`
  выбирает валидный слот с максимальным `saved_at_unix`; наличие любого более нового
  слота — общий отказ (без тихого отката на старый слот).
* Валидация: обязательные поля; `version/seed/kills/hp` — целые (в т.ч. после JSON-float);
  `x/z` в ±32; `hp` героя 1…100; `wolf.hp` 0…60 и согласован с `state` (`alive|dead`);
  `camera_yaw` в ±2π и нормализуется; `saved_at_unix` конечный, 1…4102444800; `saved_at`
  строкой 10…40; NAN/INF, строки вместо чисел, полуцелые — отказ. Нормализованный результат
  содержит только int/float/String/Dictionary; `is_plain_data()` — рекурсивная проверка.
* Известное ограничение: `flush()/close()` не даёт `fsync`; при отключении питания сразу
  после записи возможна потеря самого свежего файла (остаётся `.bak`). Миграций пока нет
  (версия 1 — первая); каркас `migrate`/`_migrate_step` и отказ версий вне диапазона есть.

## Звук: инвентаризация (audio-design)

| Шина | Плееры | Назначение | Громкость по умолчанию |
|---|---|---|---:|
| Master | — (суммирующая) | общая | 1.00 |
| Music | 1 (`MusicPlayer`) | петля `music.wav` 16 с | 0.80 |
| SFX | 6 (`SfxPlayer1..6`) | бой: swing×3, hit×3, wolf_growl×2, wolf_hurt×2, wolf_death, player_hurt×2 | 1.00 |
| Ambience | 1 (`AmbiencePlayer`) | петля `wind.wav` 12 с | 0.85 |
| UI | 2 (`UiPlayer1..2`) | victory, defeat, ui_click, ui_confirm, ui_deny | 0.90 |

* Все `AudioStreamPlayer` создаются только в `AudioDirector`; `test_audio.gd` обходит дерево
  и проверяет шины, отсутствие `Master`, наличие потока и размеры пулов.
* Формула: `v=clamp(slider,0,1)`; `v==0` → `set_bus_mute(true)` и −80 дБ; иначе
  `set_bus_volume_db(linear_to_db(v*v))` и `mute=false`. Default-ползунки применяются в `_ready`.
* Петли: WAV загружается, дублируется, `loop_mode=LOOP_FORWARD`, `loop_end=length*mix_rate`.
* Повторы: выбор варианта не равен предыдущему; `pitch_scale = 1±jitter`, `volume_db = ±jitter`;
  лимит — физический размер SFX-пула (6) и UI-пула (2); если свободного плеера нет, `play_cue`
  возвращает `false` (звук пропускается, а не копится).
* `gen_audio.mjs`: 44.1 кГц, PCM 16 бит; mono для one-shot, stereo для петель; детерминированный
  PRNG; нормализация пика; для петель — кроссфейд последних 1.5 с с началом. Файлы и их
  SHA-256 (10 hex) печатаются при генерации. 20 файлов, ~5.55 МиБ.
* **Проверено программно (фаза 1):** файлы существуют, размеры, RIFF/WAVE, PCM 16/44.1,
  ненулевые сэмплы, peak/RMS; ссылки `AudioDirector` → файлы; структура `project.godot`.
  **Не проверено:** слышимость, баланс громкости на слух, LUFS/true peak, артефакты
  склейки, звучание на реальном аудиодрайвере (headless использует фиктивный драйвер).

## Benchmark

Аргументы после `--`: `--benchmark`, `--benchmark-seconds=15` (1…600, по умолчанию 15),
`--benchmark-output=<abs.json>` (обязателен), `--benchmark-screenshot=<abs.png>` (по
умолчанию `<output>.png`), поддерживаются формы `--name=value` и `--name value`.

* В `_enter_tree` при `--benchmark`: `Engine.max_fps=0`, `Window.MODE_WINDOWED`, `size=1280×720`,
  `DisplayServer.window_set_vsync_mode(VSYNC_DISABLED)`; метод рендера — из `project.godot`
  (`gl_compatibility`). Мышь не захватывается, `quick_save/quick_load` отключены,
  победа не вызывает автосейв.
* 2 с прогрева → измерение `--benchmark-seconds` секунд. Сценарий (`_drive_scenario`, без
  GUI): камера плавно целится в волка и «дышит» (yaw +0.12·sin, наклон 16±6°, дистанция
  7.4±1.2 м); герой идёт/бежит вперёд, пока волк дальше 0.82·2.7 м, боковое покачивание
  `move_left/right`; в радиусе удара — `try_attack()` каждый кадр (внутренний кулдаун
  ограничивает); после `is_game_over()` — `new_campaign()` через 0.4 с и повтор.
  Это задействует движение, орбиту камеры, удары, получения урона, победу, смерть,
  пересоздание похода, звук и HUD.
* Метрики: `avg_fps = frames / Σмс·1000`, `low_1pct_fps = 1000·n / Σ(самых медленных n)`,
  `n = max(1, floor(frames·0.01))`; `p95_frame_ms` — ближайший ранг `ceil(0.95·frames)`.
  В JSON также p99/median/max/min/avg frame ms, frames, duration_seconds (Σ кадров),
  measured_duration_seconds (по часам), warmup_seconds/frames, requested_seconds.
* Выход: `await RenderingServer.frame_post_draw` → `get_viewport().get_texture().get_image()` →
  PNG 1280×720 (при ином фактическом размере — запись `actual_viewport_size`+`resized=true`
  и resize); JSON пишется с `ok`, `errors`, `errors` пуст только при успехе. Каталоги
  создаются, ошибки открытия/записи не глотаются: stderr `BENCHMARK_FAIL`, код 1; успех —
  `BENCHMARK_OK ...`, `BENCHMARK_JSON ...`, `BENCHMARK_PNG ...`, код 0.
* Поля окружения: `engine_version`, `os`, `renderer`, `current_method`, `rendering_driver`,
  `adapter_name`, `adapter_vendor`, `window{width,height}`, `window_requested`,
  `viewport{width,height}` (логический размер), `timestamp`.
* Headless-запуск с `--benchmark` не является целевым: скриншот viewport недоступен → `ok:false`,
  код 1 (это документировано в README).

## Автотесты: что именно проверяется

| Тест | Проверки | Успешный маркер |
|---|---|---|
| `tests/test_balance.gd` | таблица, цели 2–4 / 5–8, формула на 80 парах, границы (defense 0/огромный, attack 0/отрицательный, defense<0), однократное округление, монотонность, `hits_to_kill`, `validate()` | `TEST_BALANCE ok` |
| `tests/test_save.gd` | отсутствие файла; round-trip; вторая запись → `.bak` с прежним снимком; битый JSON и невалидный primary → `.bak`; `version=2` primary и `.bak` → отказ без подмены; `load_freshest` (свежесть, missing, новая версия); миграция/`version` int из JSON-float; 20+ негативных случаев валидации (hp, range, NAN/INF, строки, поля, состояния волка); отказ записи невалидного; ошибка каталога; `is_plain_data`; сырой JSON без `Object(`/`store_var`; уборка `user://test_saves` | `SAVE_ROUNDTRIP ok`, `TEST_SAVE ok` |
| `tests/test_audio.gd` | (после инициализации главной сцены) шины есть и привязаны к Master; все плееры на именованных шинах, без Master, с потоком; 1 Music, 1 Ambience, 6 SFX, 2 UI; петли; для каждой шины 0 → mute/ноль, 0.5 → 0.25 и −12.04 дБ, 1 → 1, восстановление; HUD-ползунок Music → шина; события/варианты/`last_played`/pitch/volume; лимит одновременных SFX; WAV: RIFF/WAVE, PCM16/44.1, длительность, peak/RMS/ненулевые сэмплы (20 файлов) | `TEST_AUDIO ok` |
| `tests/test_slice.gd` | после импорта: 11 действий ввода + привязки; чанк (детерминизм, 97×97, цвета/нормали/обход, небо/туман/свет), GLB-модели и корни `Pine/Rock/Campfire/Warrior/Wolf`, SwordPivot (информативно), старт на тропе/лицом на север/волк впереди в кадре; HUD-значения/подсказки; F3; движение через `Input.action_press` + process-кадры; ручной шаг/бег; дуга (промах по волку за спиной), кулдаун, один урон за удар, 3 удара → смерть волка, kills=1, автосейв только в свой слот, HUD-баннер; F5/F9 (свежий слот), HP/XZ/волк/kills после загрузки, загрузка автосейва; волк (погоня ≤500 шагов, урон по формуле, состояния, удар в ближнем бою, промах по ушедшему герою); 5 ударов — жив, 6 — смерть, запрет сохранения мёртвому, новый поход; пауза (tree.paused, стояние на месте, кнопка «Сохранить» в паузе, «Продолжить», возобновление движения, Esc-действие открывает/закрывает); осиротевшие узлы ≤ baseline; очистка | `TEST_SLICE ok` |

Запуск — четыре отдельные команды из `godot/README.md`. Временные файлы — только
`user://test_saves/...`; `test_support.gd` удаляет только этот каталог (с проверкой, что путь
внутри `user://`). `test_audio.gd` и `test_slice.gd` после теста освобождают сцену и ждут
несколько кадров.

## Применение навыков (2edd54a)

* **RPG** — одна формула `round(attack·100/(100+defense))`, округление в конце, таблица
  «ударов до убийства/смерти», автотест целей и границ, числа только в `Balance`.
  Прогрессия (XP/уровни/лут/экипировка/квесты) в этот срез не входит — отдельным этапом.
* **audio-design** — сначала инвентаризация (таблица выше), раздельные шины, квадратичная
  кривая, варианты и малый разброс повторов, лимит одновременных one-shot, базовая
  громкость 0 дБ, громкость не зашита в клипы. Не заявляем прослушивание и LUFS.
* **save-systems** — версия с первого релиза (int 1), JSON простых данных, `.tmp`→`.bak`→
  primary с проверкой ошибок, защитная загрузка, отказ более новой версии, fallback на `.bak`
  только для повреждённого primary, автосейв в отдельный слот, round-trip и коррупционные
  тесты, снимок не содержит объектов. Ограничение `fsync` отмечено.
* **Game Loop** — бюджет Quick Play: 3 прохода. Фаза 1 даёт сборку-кандидата и журнал;
  проходы 1–3 выполняются только после сигнала лида и реального запуска (ниже — пустой
  журнал, заполняется по фактам).

## Журнал Game Loop (заполняется в фазе 2)

| Проход | Дата | Что наблюдал (реальные ввод/лог/скриншот) | Одна правка | Повторный прогон | Итог |
|---|---|---|---|---|---|
| — | — | проходы ещё не выполнялись: Godot не запускался в фазе 1 | — | — | — |

Порядок фазы 2 (когда лид вольёт GLB и разрешит слот):

1. `git status`; осмотреть фактические корни/размеры GLB и `SwordPivot`; при необходимости
   подстроить только код (не GLB) под контракт.
2. `godot --headless --path godot --import`; проверить лог на ошибки импорта.
3. Прогнать 4 теста по очереди; исправить падения; вывести реальные маркеры и коды в этот файл.
4. Запуск проекта (окно), пройти управлением: движение, бой, пауза, F5/F9, победа/смерть/R,
   проверить HUD на 1280×720 глазами; скриншоты — в отчёт/доказательства.
5. Экспорт `.exe`; запуск экспортированного `.exe`; F5 → закрыть → снова открыть → F9.
6. Benchmark на `.exe` с `--benchmark-seconds=15`; приложить путь JSON/PNG и цифры; проверить
   `renderer == "gl_compatibility"`, окно/viewport 1280×720, PNG 1280×720.
7. До трёх проходов Game Loop: наблюдение → одна проверяемая правка → повтор.

## Статические проверки фазы 1 (что реально сделано)

* `git diff --check` — без замечаний (перед коммитом).
* Node-скрипт (временный, вне репозитория): баланс скобок/кавычек в 18 `.gd`; отсутствие
  табов; все литеральные `res://` пути (кроме пока отсутствующих `res://assets/models/*.glb`)
  существуют; все 20 имён WAV из `AudioDirector` есть в `godot/assets/audio/`; 4 маркера
  успеха в тестах присутствуют. `node --check` для `gen_audio.mjs` и `gen_input_map.mjs` — ок.
* `gen_audio.mjs` запущен Node 24.22.3: 20 WAV, 5.55 МиБ, печать peak/RMS/SHA-256; тишины
  нет (RMS 0.064…0.252, peak 0.34…0.86).
* **Не выполнялось:** парсинг GDScript движком, импорт GLB/WAV, запуск сцен, headless-тесты,
  экспорт, любые замеры FPS, проверки на слух. Возможны синтаксические/рантайм-ошибки,
  которые проявятся только в фазе 2 — это ожидаемый риск фазы 1.

## Риски и вопросы к фазе 2

* Имена/структура GLB от моделлера: ожидаются корни `Pine`, `Rock`, `Campfire`, `Warrior`,
  `Wolf`; `SwordPivot` может отсутствовать (есть fallback-анимация). Если корень назван
  иначе, тест `test_slice.gd` укажет конкретное место; править будем код/ожидания, не GLB.
* Масштаб/ориентация моделей: контракт — +Z, метры, origin у земли. Если превью покажет
  иное, понадобится кодовая поправка масштаба/поворота только в коде размещения.
* `project.godot` `[input]` сериализован вручную (генератор `gen_input_map.mjs`); в фазе 2
  проверить, что Godot загружает все 11 действий без предупреждений. Страховка —
  `InputActions.ensure()`.
* Синтаксис/типы GDScript 4.8, `Tween.is_valid()`, `Window`/`DisplayServer` vsync,
  `RenderingServer.get_current_rendering_method()`, `set_value_no_signal`,
  `Input.parse_input_event(InputEventAction)` в тесте паузы — проверить на реальном 4.8.
* Шаблоны экспорта 4.8: если ещё не установлены, `--export-release` завершится ошибкой —
  сообщить лиду, не подменять шаблоны.
* Производительность на Intel HD 620: 97×97 рельеф, ~54 объекта, 2 directional shadow
  splits (2048), один omni без теней; ожидается приемлемо, но реальные цифры даст только
  benchmark. При необходимости — уменьшить число елей/теней (правка в коде, не в моделях).
* `test_slice.gd` использует `Input.parse_input_event` для Esc; если синтетическое действие
  в headless не дойдёт до `_unhandled_input`, заменить проверку на прямой вызов
  `hud._unhandled_input()`/`game.toggle_pause()` и отметить это в отчёте.
* Сгенерированные `.wav.import` и `.glb.import` появятся после `--import` — закоммитить их
  в `godot-code` вместе с результатами фазы 2.
