# Передача сессии — 25.12.2026 · High-detail pass на RTX 3080 (этап 2)

> Этап 1 ТЗ на 3080-ПК выполнен, этап 2 продолжается: benchmark умеет разрешение, на одном
> участке добавлены грунт High, MultiMesh-растительность и варианты елей/камней, затем —
> настройки отображения (полный экран и разрешение), игровые опции (галочка автосохранения и
> кнопка выхода) и скелетные анимации воина и волка (этап 2.3: риг, скины, шесть клипов на
> персонажа, `character_anim.gd`).
> Следующий шаг — отдельный крупный этап физики (настоящие столкновения и высота рельефа),
> затем свет/туман/костёр.
> HD 620 недоступен: его 60 FPS **требует проверки на HD 620 после возврата**.

## Среда и git

- Рабочая папка: `C:\Users\Курбатов\new` (Windows 10, PowerShell 5.1).
- Git: `C:\Users\Курбатов\AppData\Local\GitHubDesktop\app-4.0.1\resources\app\git\cmd\git.exe`.
- Node: `C:\Users\Курбатов\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe`.
- Godot: `C:\Users\Курбатов\Tools\Godot-4.8\Godot_v4.8-stable_win64_console.exe` (GUI-редактор без `_console`), 4.8 stable official; шаблоны — `C:\Users\Курбатов\AppData\Roaming\Godot\export_templates\4.8.stable`.
- Blender: `C:\Users\Курбатов\Tools\Blender-4.5.18\blender-4.5.18-windows-x64\blender.exe`, 4.5.18 LTS.

### Стенд 3080 (домашний ПК, этап 1 выполнен, этап 2 продолжается)

- Репозиторий: `C:\Users\Overlord\Documents\volchiy-brod`, ветка `godot-migration`.
- Godot: `C:\Users\Overlord\Documents\Strata\Workspace\tools\godot\Godot_v4.8-stable_win64_console.exe` (`4.8.stable.official.6b1d9928d`); шаблоны — `%APPDATA%\Godot\export_templates\4.8.stable`.
- Git: `C:\Users\Overlord\AppData\Local\GitHubDesktop\app-4.0.1\resources\app\git\cmd\git.exe` (в `PATH` его нет).
- Node для браузерных проверок: ранее `C:\Users\Overlord\AppData\Local\Temp\opencode\node-v26.15.1-win-x64\node.exe`; при передаче этапа 2 этого файла в среде **уже нет**, браузерные `build.cjs`/`verify.cjs`/`test.cjs` в тот раз запустить не удалось. Нужно найти `node.exe` (или получить согласие на установку).
- Железо: RTX 3080 (10 ГБ, драйвер 32.0.16.2147), Ryzen 5 3600 6c/12t, 15,9 ГБ ОЗУ, Windows 10 Pro 19045.
- Blender 4.5.18 LTS установлен портативно: `C:\Users\Overlord\Tools\Blender-4.5.18\blender-4.5.18-windows-x64\blender.exe`; SHA-256 сверен с официальным `download.blender.org`; версия при запуске `4b433dc91dcc`, 2026-12-15. PATH не менялся.
- Интеграционная ветка **`godot-migration`**; на прошлой передаче локальный HEAD был **`616aa24`** и совпадал с `origin/godot-migration` (пуш по прямой команде пользователя; помогли `http.postBuffer` и `http.version HTTP/1.1`). Поверх него лежат **неотправленные** коммиты этапа 2.3 (скелетные анимации) — их пушить только по новой прямой команде.
- `main` и `origin/main` = **`6bb8f4a`** (v1.0.1), не менялись. PR, теги, релизы, GitHub Pages, настройки не трогались.
- Локальные worktree `godot-art` (`6628cea`) и `godot-code` (`e52a461`) влиты в интеграционную ветку и остаются локальными. Временный worktree A/B-сравнения удалён.
- Пуш разрешён только в `godot-migration` и только по прямой команде пользователя («выкладывай»/«запушь»); других публикаций без новой явной команды не делать.

## Что уже сделано

- Вертикальный срез Godot 4.8 (Compatibility, 1280×720) в `godot/`: чанк 64×64 м, воин от третьего лица с камерой, один удар, один волк, HUD, сохранение v1 с `.bak`, звук, пауза, benchmark, экспорт Windows x64.
- **Ручная приёмка пользователем (25.12.2026):** 60 FPS, удалось убить волка, погибнуть от волка; картинка работает. Это закрывает главный пробел автотестов. Звук на слух и LUFS по-прежнему не оценены.
- **Профили качества** (новое в `0429a23`): «Низкая / Средняя / Высокая» в паузе (Esc → «Качество») и через `--quality=low|medium|high`. Хранятся в `user://settings.cfg` (отдельно от слотов), CLI имеет приоритет и не перезаписывает файл. «Средняя» — исходные настройки и профиль по умолчанию; «Высокая» — MSAA 2×, атлас теней 4096, 4 каскада, 96 м, дальность камеры 230 м, для 3080. Смена качества не меняет HP, волка, kills, позиции и сохранения.
- **Настройки отображения (новое):** галочка «Полный экран» и список разрешений в паузе (Esc), CLI `--fullscreen`/`--windowed`/`--resolution=WxH` (диапазон 320×180…7680×4320), всё в том же `user://settings.cfg` (секция `[video]`), отдельно от слотов. В оконном режиме окно = viewport = разрешение (без масштабирования); в полноэкранном окно занимает экран, а разрешение задаёт размер отрисовки (viewport). После применения проверяются фактические `window.size` и viewport. `quality.gd` перечитывает файл перед записью, поэтому качество и отображение не затирают друг друга. Смена режима не создаёт и не меняет сохранения, не трогает HP/врагов/kills. В `--benchmark` приоритет у `--benchmark-width/--benchmark-height`.
- **Игровые опции (новое):** галочка «Автосохранение» и кнопка «Выйти из игры» в паузе. Настройка в общем `user://settings.cfg` (секция `[game]`, ключ `autosave`), по умолчанию включена, отдельно от слотов. Автосейв пишет только `autosave.json`: при победе и при выходе во время похода; после победы/гибели повторно не пишется; ручной слот (F5) не трогает. Кнопка выхода сохраняет текущий поход и завершает процесс; в `--benchmark` не срабатывает.
- Исправлены находки: в `Quality.apply` атлас теней теперь 16-битный (`SHADOW_ATLAS_16_BITS = true`, как project setting; 32-битный заметно снижал FPS); benchmark-прогрев требует ≥2 с и ≥60 кадров; benchmark JSON пишет `quality`, `quality_preset`, `viewport_scaling_3d`, `viewport_msaa_3d`.
- **Скелетные анимации воина и волка (новое, этап 2.3):** риг в `art-source/blender/build_assets.py` — арматуры `WarriorSkeleton` (17 костей) и `WolfSkeleton` (19 костей), детерминированные веса (две ближайшие кости цепочки, сумма 1) и шесть клипов на персонажа по 30 fps: `Idle`/`Walk`/`Run`/`Attack`/`Hurt`/`Death`. Меч больше не отдельный узел `SwordPivot`, а жёстко скинен к `hand.R` (поворот пивота запечён в вершины). Экспорт — со скинами и NLA-треками (`export_animation_mode="NLA_TRACKS"`, `export_force_sampling=True`), статические pine/rock/campfire — как раньше. В Godot новый `godot/scripts/character_anim.gd` находит `AnimationPlayer`, канонизирует имена клипов (хвост после «/»), ставит `LOOP_LINEAR` для `Idle`/`Walk`/`Run` и `LOOP_NONE` для `Attack`/`Hurt`/`Death`, умеет `play(..., restart)` и `play_to_end` (удержание `Death`). Тайминги согласованы с `balance.gd`: удар воина 0.6 с, удар волка 1.0 с. Без `AnimationPlayer` остаются прежние Tween-заглушки. Превью рига — `docs/images/rig-preview-{warrior,wolf}.png`, кадры сцены — `docs/images/godot-anim-*.png`.
- Сборка: `godot/build/windows/VolchiyBrod.exe` — 107 875 808 Б, SHA-256 `E9F1C4D1DCBBA06B92338024B22D073DD4F39F9B4883F4D7A65B9C1A217CBB93` (пересобрана после этапа скелетных анимаций); каталог `godot/build/` игнорируется git. По правилу проекта `.exe` пересобирается после каждого этапа, и его открывают прямо из чата.
- Документы: [godot-vertical-slice.md](godot-vertical-slice.md) — итог, журнал, ограничения; [remote-3080.md](remote-3080.md) — чек-лист для 3080-ПК; [godot/README.md](../godot/README.md) — команды и профили; [godot-art.md](godot-art.md) — ассеты; [toolchain.md](toolchain.md) — инструменты; [godot-migration-plan.md](godot-migration-plan.md) — исходный план.
- Передача на домашний ПК: [handoff-3080.md](handoff-3080.md) — готовый промт и порядок первых шагов.
- **Базовый замер на 3080-ПК (этап 1, новое):** `--import` — код 0; 6 headless-тестов, суммарно 651 проверка, 0 провалов; визуальный плейтест 25/25 (6 PNG 1280×720); `--export-release "Windows Desktop"` — код 0, `VolchiyBrod.exe` 106 107 168 Б, SHA-256 `A138FD131A9CE4E7CF2C051688D877FD6CCE7DFF9B3759344B889F0916BD7CF0` (каталог `godot/build/` в git не входит). По 3 прогона `--benchmark-seconds=30` в 1280×720: **medium 1092,0 avg / 731,3 1% low / p95 1,131 мс**, **high 907,8 avg / 592,5 1% low / p95 1,391 мс**; `gl_compatibility` / `opengl3`, окно и viewport 1280×720. Доказательства — [docs/evidence/3080/](evidence/3080/), журнал — [godot-tests-3080.txt](evidence/3080/godot-tests-3080.txt).

## Проверки (после всех изменений)

- Godot import — код 0. Шесть headless-тестов, суммарно **817 проверок, 0 провалов**:
  `test_balance` 46, `test_save` 104, `test_audio` 254, `test_slice` 180, `test_benchmark` 40,
  `test_quality` 193 — все exit 0. `test_quality` покрывает настройки: качество, отображение
  (CLI, общий `settings.cfg`, применение к сцене, синхронизация меню паузы) и игровые опции
  (автосохранение при победе/выходе, кнопка выхода). `test_slice` дополнительно проверяет
  скелет (17/19 костей), шесть клипов, их `LoopMode` и что клипы меняют позу (`Idle`) и держат
  упавшего (`Death`).
- Blender-проверка ассетов `art-source/blender/verify_assets.py` — `VERIFY_OK`: один скин на
  персонажа, список костей, веса (≤2 влияния, сумма 1), шесть клипов с длинами, жёсткая
  привязка меча к `hand.R`; реимпорт GLB даёт арматуры, 12 действий и группы вершин; в `.blend`
  арматуры и NLA-треки на месте.
- Не-headless кадры скелетной анимации: `godot --path godot --script res://tests/capture_animation.gd`
  сохраняет `docs/images/godot-anim-{wolf-run,warrior-swing,wolf-death}.png` (1600×900).
- Не-headless проверка отображения `godot --path godot --script res://tests/capture_display.gd -- --resolution=1600x900`:
  окно 1600×900 = viewport 1600×900 (`resized=false`), кадры меню паузы —
  [display-1600x900.png](evidence/3080/stage2/display-1600x900.png) и
  [display-1600x900-checked.png](evidence/3080/stage2/display-1600x900-checked.png).
  Benchmark в 1920×1080 (high, `--benchmark-width=1920 --benchmark-height=1080`): окно/viewport/PNG
  1920×1080, `resized=false`, `errors=0`.
- Визуальный плейтест `godot --path godot --script res://tests/playtest_visual.gd` — код 0, 25 проверок, 6 PNG 1280×720; в паузе OCR подтвердил выбор «качество / средняя» и пояснение. Кадр паузы обновлён.
- Benchmark (`.exe`, 1280×720, `gl_compatibility`, `opengl3_angle`, Intel HD Graphics 620):
  - финальный medium: 928 кадров за 15,01 с после 111 кадров прогрева; **avg 61,83 FPS, 1% low 35,09, p95 21,731 мс, p99 25,939, median 15,928, max 33,289**;
  - low (15 с): 55,78 avg / 31,40 low1 / p95 24,552; high (10 с): 33,48 avg / 23,62 low1 / p95 39,612. На HD 620 high не включать; low в шумном прогоне не дал выигрыша (вероятно, узкое место — CPU/фон).
  - Раньше до профилей medium давал 70,54 avg. Это не регрессия: A/B в одинаковых условиях старая сборка `5e8b366` — 57,68 и 52,60 avg, новая — 61,80 и 62,12 avg. Числа плавают из-за фоновой нагрузки общей машины.
  - JSON/PNG: [evidence/godot-benchmark.json](evidence/godot-benchmark.json), [PNG](evidence/godot-benchmark.png), [low](evidence/godot-quality-low-hd620.json), [high](evidence/godot-quality-high-hd620.json); сводка — [evidence/godot-tests.txt](evidence/godot-tests.txt).
- **3080-ПК (этап 1):** `--import` код 0; те же 6 headless-тестов = 651 проверка, 0 провалов; визуальный плейтест 25/25; экспорт код 0. Benchmark 1280×720, 3 прогона на профиль: medium 1091,33 / 1091,75 / 1092,95 avg (1% low 738,94 / 724,74 / 730,15), high 904,39 / 909,49 / 909,42 avg (1% low 570,06 / 603,35 / 604,11). Все 6 JSON/PNG — в [docs/evidence/3080/](evidence/3080/).
- Браузерная версия: `build.cjs`, `verify.cjs`, `test.cjs start|native|nogl` — код 0; `nogl` через CPU; `index.html` после сборки не изменился (`main` = `6bb8f4a`, v1.0.1, локальные исходники совпадают с ним).
- Нефатальные предупреждения: `test_audio`, `test_slice`, `test_quality` при выходе печатают Godot-предупреждения об объектах/ресурсах (код 0) — технический долг тестов.

## Ограничения и что НЕ проверено

- **HD 620 сейчас недоступен** — его 60 FPS на этом ПК подтвердить нельзя: цифра **требует проверки на HD 620 после возврата**. На 3080 уже добавлены High-слои грунта, MultiMesh-растительность и варианты елей/камней, а также риг и скелетные анимации воина и волка. Отдельный проход света/тумана и этап физики ещё впереди. См. [remote-3080.md](remote-3080.md).
- Ручной плейтест пользователем пройден; CUA-доступ к окну игры из этой сессии по-прежнему недоступен (таймаут). Автоматизированный визуальный плейтест — регрессионный, не замена ручному.
- Звук не прослушан; LUFS/true peak не измерялись. `fsync`/подписи `.exe` нет. Замеры на HD 620 шумные (общая машина); на 3080 три прогона стабильны — разброс среднего ≤0,2%.
- Полного переноса нет; браузерная версия остаётся основной. XP, лут, экипировка, квесты, другие враги, карта и survival-crafting не входят в срез.
- `godot/build/` в git не входит; `.exe` пересобирается командами из README (каталог `godot/build/windows` создать заранее).

## Следующие шаги

Порядок согласован с пользователем; каждый пункт — отдельный проверяемый проход с тестами и замером.

1. **Настройки отображения и игровые опции — сделано.** Галочка «полный экран» и выбор разрешения в паузе, хранение в `user://settings.cfg` рядом с качеством (не в слотах), CLI-аргументы; галочка автосохранения и кнопка «Выйти из игры», автосейв при победе и выходе. Проверено: окно = viewport = разрешение без молчаливого масштабирования, смена режима не создаёт сохранения, автосейв пишет только отдельный слот, тесты в `test_quality.gd`, не-headless кадры. Поведение на HD 620-ноутбуке ещё не смотрели.
2. **Скелетные анимации воина и волка — сделано (этап 2.3).** Свои риг и шесть клипов на
   персонажа (покой, шаг, бег, удар, урон, смерть) в Blender 4.5.18 LTS, меч скинен к `hand.R`;
   в Godot клипы играет `character_anim.gd`. Превью и кадры — в `docs/images/`. На HD 620
   не смотрели (нужна проверка после возврата).
3. **Физика (следующий).** Сейчас физического движка нет: столкновения — круги в `world.obstacles` и `resolve_position`/`is_free`, высота — `height_at`. Переход на `CharacterBody3D`/`StaticBody3D` или RigidBody — крупный этап: он меняет ощущение управления, волка, камеру и benchmark-сценарий. Делать только после сделанного, отдельным этапом, со сравнением FPS до/после и сохранением формата сохранений v1.
4. Затем отдельно: свет, тени, туман, костёр; HD 620 проверить после возврата.
5. Позже: XP/лут/квесты по RPG и save-systems, звук на слух, полный переезд и судьба браузерной версии.

Состояние на момент передачи: этап 2 продолжается; benchmark поддерживает разрешение; настройки
отображения, автосохранение и выход добавлены и проверены; грунт, MultiMesh и варианты
деревьев/камней добавлены на одном участке; воин и волк ригованы и анимированы (шесть клипов на
персонажа). Последние 30-секундные High-замеры — 732,65 FPS avg
в 1080p и 692,43 в 1440p; см. доказательства в [godot-vertical-slice.md](godot-vertical-slice.md).
Blender 4.5.18 LTS установлен в пользовательский каталог, версия и способ установки —
в [toolchain.md](toolchain.md).

## Самодостаточный промт для нового чата

```text
Продолжаем «Волчий брод — Северный тракт» на домашнем ПК с RTX 3080. Рабочая папка: C:\Users\Overlord\Documents\volchiy-brod (ветка godot-migration, клон уже есть).
Сначала прочитай README.md, AGENTS.md, docs/handoff.md, docs/handoff-3080.md, docs/remote-3080.md, docs/godot-vertical-slice.md, docs/toolchain.md, docs/selected-gamedev-skills.md и godot/README.md, затем проверь git status, git log -5 --oneline и git diff.
Инструменты: Git C:\Users\Overlord\AppData\Local\GitHubDesktop\app-4.0.1\resources\app\git\cmd\git.exe (в PATH его нет). Godot 4.8: C:\Users\Overlord\Documents\Strata\Workspace\tools\godot\Godot_v4.8-stable_win64_console.exe. Blender 4.5.18 LTS: C:\Users\Overlord\Tools\Blender-4.5.18\blender-4.5.18-windows-x64\blender.exe (установлен, SHA-256 сверен). Node для браузерных проверок в прошлый раз был C:\Users\Overlord\AppData\Local\Temp\opencode\node-v26.15.1-win-x64\node.exe, но в этой среде он отсутствует — найди node или сообщи, что браузерные build.cjs/verify.cjs/test.cjs запустить не удалось; корневые файлы не меняй.
Состояние: ветка godot-migration, на origin последний — c84ed4a; поверх него лежат неотправленные коммиты этапа 2.3 (см. git log). main и origin/main = 6bb8f4a (v1.0.1, браузерная версия) — не менять, не пушить. Коммиты этапа 2.3 (скелетные анимации): 790d455 (риг и клипы в build_assets.py, GLB, превью), 9d12d97 (character_anim.gd и интеграция в player.gd/wolf.gd), d9de9ad (проверки test_slice.gd и кадры capture_animation.gd), 69f0a4e (документация), f893168 (передача), затем коммит с записью новой сборки.
Уже сделано на 3080: этап 1 (база, medium 1092,0 / high 907,8 FPS в 1280×720); этап 2 — benchmark с --benchmark-width/--benchmark-height (дефолт 1280×720), High-грунт (сетка 193×193, гравий/мох с уклонами), MultiMesh травы/папоротников, по 8 елей и 6 камней с двумя вариантами каждого; настройки отображения — галочка «полный экран» и список разрешений в паузе, CLI --fullscreen/--windowed/--resolution, общий user://settings.cfg (секция [video]); игровые опции — галочка автосохранения (секция [game]) и кнопка «Выйти из игры» (автосейв при победе и выходе); этап 2.3 — риг воина (17 костей) и волка (19 костей), шесть клипов на персонажа (Idle/Walk/Run/Attack/Hurt/Death, 30 fps), меч скинен к hand.R, в Godot новый godot/scripts/character_anim.gd (loop-режимы, play(..., restart), play_to_end с удержанием Death), интеграция в player.gd/wolf.gd, превью рига и кадры сцены в docs/images/. Последние 30-секундные High-замеры: 732,65 FPS avg / 513,52 1% low / p95 1,715 мс в 1920×1080; 692,43 / 451,78 / 1,772 мс в 2560×1440, gl_compatibility/opengl3. Доказательства — docs/evidence/3080/stage2/ (в т.ч. finalvariants-{1080,1440}.* и display-1600x900{,-checked}.png). Тесты: import и экспорт код 0, 6 headless-наборов = 817 проверок 0 провалов (test_slice 180 — было 143), art-source/blender/verify_assets.py — VERIFY_OK, визуальный плейтест 25/25, не-headless кадры анимации (есть нефатальные предупреждения о ресурсах при выходе в audio/slice/quality).
Следующие задачи по порядку: (1) СДЕЛАНО — полный экран и разрешение, автосохранение и выход в меню паузы, хранение в user://settings.cfg (не в слотах), CLI, проверка фактического окна и viewport без молчаливого масштабирования, тесты; (2) СДЕЛАНО — оригинальные детальные воин и волк со скелетными анимациями покоя, шага, бега, удара, урона и смерти (Blender 4.5.18, свои ассеты, art-source/blender/; шесть клипов на персонажа, меч на hand.R); (3) СЛЕДУЮЩЕЕ — отдельным крупным этапом физика: сейчас её нет, столкновения это круги в world.obstacles и resolve_position/is_free, высота height_at; переход на CharacterBody3D/StaticBody3D меняет ощущение управления и benchmark, поэтому делать отдельным этапом со сравнением FPS до/после и сохранением формата сохранений v1. Затем свет/туман/костёр.
Правила: каждый проход — тесты, замер и скриншот, маленькие коммиты; после изменений git diff --check, build через Godot и релевантные verify/тесты; завершив этап, пересобирать godot/build/windows/VolchiyBrod.exe и открывать новый .exe прямо из чата (см. AGENTS.md, «Сборка .exe после этапа»). Ограничения: main не менять; пушить только godot-migration; index.html и корневые браузерные исходники не менять; сохранения v1 не ломать; High не делать профилем по умолчанию, Medium остаётся дефолтом; HD 620 недоступен — писать «требует проверки на HD 620 после возврата», не выдавать за проверенное; PR/теги/релизы/Pages/настройки и внешние зависимости — только по прямой команде; Godot и Blender одновременно не запускать; Blender запускать как --background --factory-startup --python-exit-code 1.
```
