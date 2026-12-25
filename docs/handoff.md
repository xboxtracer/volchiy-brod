# Передача сессии — 25.12.2026 · вертикальный срез Godot завершён

## Среда и git

- Рабочая папка: `C:\Users\Курбатов\new` (Windows 10, PowerShell 5.1).
- Git: `C:\Users\Курбатов\AppData\Local\GitHubDesktop\app-4.0.1\resources\app\git\cmd\git.exe`.
- Node: `C:\Users\Курбатов\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe`.
- Godot: `C:\Users\Курбатов\Tools\Godot-4.8\Godot_v4.8-stable_win64_console.exe` (GUI-редактор без `_console`), версия 4.8 stable official; шаблоны в `C:\Users\Курбатов\AppData\Roaming\Godot\export_templates\4.8.stable`.
- Blender: `C:\Users\Курбатов\Tools\Blender-4.5.18\blender-4.5.18-windows-x64\blender.exe`, версия 4.5.18 LTS; поставка портативная.
- Ветка **`godot-migration`** — интеграционная и отправленная в `origin/godot-migration`.
  Последний запушенный коммит перед этим handoff: **`090945b`** (`090945b99929c5323c9333e1cf6a07379420917f`), «Завершить проверку среза Godot: benchmark, плейтест и отчёт».
  Сам `docs/handoff.md` обновлён следующим коммитом поверх него; актуальный HEAD смотрите `git log -1`.
- `main` и `origin/main` не менялись: **`6bb8f4a`** (v1.0.1). Правило ветки `main` не тронуто. PR, теги, релизы, GitHub Pages и настройки не создавались.
- Локальные ветки/worktree: `godot-code` в `.worktrees/godot-code` (итог `e52a461`, влита в интеграционную), `godot-art` в `.worktrees/godot-art` (`6628cea`, влита). Worktree не пушить; в `origin` только `godot-migration`.
- Пуш только `godot-migration` разрешён пользователем в этой задаче. Других публикаций без новой команды не делать.

## Что сделано

1. **GitHub.** Исходные незакоммиченные правки (топор, тесты, README/UI, AGENTS, docs) сохранены в новой ветке `godot-migration` первым коммитом `ccee334` и запушены; `main` не изменялся. Затем в ту же ветку добавлены план, окружение, модели, код, отладка и отчёт.
2. **Инструменты.** Из официальных источников установлены Godot 4.8 stable (MIT, Win64) и Blender 4.5.18 LTS (GPL-инструмент, портативный Win64). SHA-512 Godot и SHA-256 Blender сверены с официальными файлами; шаблоны экспорта Godot 4.8 установлены. Версии, пути, лицензии и контрольные суммы — в [toolchain.md](toolchain.md).
3. **Субагенты.** `blender-artist` (ветка/worktree `godot-art`) и `godot-dev` (`godot-code`) работали в раздельных зонах; тяжёлые приложения одновременно не запускались. Моделлер закончил `6628cea`: 5 GLB (521 688 Б, 7 652 треугольника), `.blend`, скрипты и превью. Программист закончил фазу 1 `d501c1b`. В фазе 2 он успел сделать импорт и три зелёных теста, затем субагент аварийно завершился с `AUTH 402` (ошибка сервиса, не кода). Лид завершил отладку и проверки сам.
4. **Вертикальный срез в `godot/`** (Godot 4.8, GDScript, `gl_compatibility`, 1280×720):
   - чанк 64×64 м (seed 1337): рельеф 97×97, тропа, 38 елей, 16 валунов, костёр, свет/тени, небо, туман;
   - воин от третьего лица, WASD/Shift, мышь-камера, колесо, один удар ЛКМ/J с дугой/дальностью/КД, Tween по `SwordPivot`;
   - один волк: агрессия, преследование, замах, удар по дистанции, урон, смерть;
   - HUD, победа/смерть, `R` — новый поход; F3 — FPS; Esc — пауза/настройки;
   - сохранение v1 (`user://saves/slot_1.json` F5, `autosave.json` после победы), `.tmp` → `.bak` → primary, защитная загрузка/валидация, отказ новой версии;
   - 20 оригинальных синтезированных WAV, шины Master/Music/SFX/Ambience/UI, `gain=slider²`, пулы/варианты, лимит one-shot;
   - benchmark-режим и экспорт Windows x64 с встроенным PCK: `godot/build/windows/VolchiyBrod.exe` (106 099 864 Б, SHA-256 `74C0F30C2E345A81B97C0E0BA5F96849BED176F2F4686F6844CC09DAFC2971A5`). Каталог `godot/build/` игнорируется git; файл локальный.
5. **Документы.** [godot-vertical-slice.md](godot-vertical-slice.md) — фактические результаты, Game Loop, ограничения; [godot-art.md](godot-art.md) — ассеты; [godot-migration-plan.md](godot-migration-plan.md) — план; [godot/README.md](../godot/README.md) — команды; [selected-gamedev-skills.md](selected-gamedev-skills.md) — статус навыков. Корневой README получил раздел «Проба Godot».

## Проверки (фактические, после всех правок)

- Godot import — код 0. Пять headless-тестов — коды 0:
  - `test_balance.gd` — 46 проверок, `TEST_BALANCE ok`;
  - `test_save.gd` — 104, `SAVE_ROUNDTRIP ok`, `TEST_SAVE ok`;
  - `test_audio.gd` — 254, `TEST_AUDIO ok`;
  - `test_slice.gd` — 143, `TEST_SLICE ok`;
  - `test_benchmark.gd` — 23, `TEST_BENCHMARK ok`.
- Визуальный плейтест `godot --path godot --script res://tests/playtest_visual.gd` (окно 1280×720) — 25 проверок, `PLAYTEST_VISUAL ok`, 6 PNG; сцена пройдена действиями ввода: старт → сближение → три удара → победа/автосейв → `R` → `F5` → движение → `F9` → `Esc` → `Esc`. Скриншоты-доказательства: [start](images/godot-slice-start.png), [combat](images/godot-slice-combat.png), [victory](images/godot-slice-victory.png), [pause](images/godot-slice-pause.png). OCR подтвердил читаемый русский HUD.
- Benchmark экспортированного exe: 1280×720, `gl_compatibility`, `opengl3_angle`, Intel HD Graphics 620; 1059 кадров за 15,013 с после 123 кадров прогрева: **avg 70,54 FPS, 1% low 46,82 FPS, p95 16,434 мс, p99 18,69 мс, median 14,54 мс, max 25,218 мс**. JSON и PNG — [evidence/godot-benchmark.json](evidence/godot-benchmark.json), [PNG](evidence/godot-benchmark.png); сводка — [evidence/godot-tests.txt](evidence/godot-tests.txt).
  - На первом прогоне был дефект: 1% low считался по быстрым кадрам, а прогрев заканчивался через 2 кадра. Исправлено в `benchmark_runner.gd`: медленные кадры берутся с конца сортировки, прогрев ≥2 с и ≥30 кадров. `test_benchmark.gd` закрепляет формулу.
- Браузерная версия не сломана: `node build.cjs` (1138 KiB), `verify.cjs`, `test.cjs start`, `native`, `nogl` — коды 0; `nogl` идёт через `backend: cpu`. После `build.cjs` `index.html` не изменился. Сохранения браузера и оба рендера не трогались.
- `git diff --check` — чисто. `main` и `origin/main` = `6bb8f4a`; `origin/godot-migration` = `090945b` (плюс этот handoff-коммит после пуша).
- Известные нефатальные предупреждения: `test_audio`/`test_slice` при выходе печатают Godot-предупреждения об оставшихся объектах/ресурсах (код 0, проверки зелёные) — технический долг тестов.

## Ограничения и что НЕ проверено

- Полного переноса нет; браузерная версия остаётся основной. XP, уровни, лут, экипировка, квесты, другие враги, карта и survival-crafting не входят в срез.
- **Ручное управление физической мышью/клавиатурой на рабочем столе не выполнено:** CUA-запрос доступа к окну игры завершился таймаутом (`APP_ACCESS_TIMED_OUT`); повторять CUA для этого приложения без явного согласия пользователя нельзя. Проверка — автоматизированный внутриигровой плейтест + benchmark, а не замена живому плейтесту.
- Звук не прослушан; LUFS/true peak не измерялись; проверены WAV/PCM, шины, маршрутизация, кривая, варианты, лимит.
- `FileAccess.flush()/close()` не вызывает `fsync`; `.bak` остаётся страховкой. `.exe` не подписан. Замер FPS — один короткий на рабочей машине с фоновыми приложениями.
- `godot/build/` в git не входит; `.exe` после клонирования надо пересобирать командами из README (создать каталог `godot/build/windows` до экспорта).
- В `origin` отправлена только `godot-migration`; PR/теги/релизы/Pages/настройки не трогать без новой явной команды.

## Следующие шаги (не начаты)

1. Живой плейтест человеком (управление, ощущение удара/камеры, читаемость HUD, звук на слух).
2. Если продолжаем перенос: XP/лут/экипировка/квесты по RPG и save-systems, больше врагов, карта, расширение чанка; отдельно решить полный переезд и судьбу браузерной версии.
3. Подчистить предупреждения утечек в тестах, добавить `fsync`/атомарность на уровне ОС при необходимости, подпись `.exe`, замеры FPS на других сценах/машинах.
4. Survival-crafting — позже, только когда появятся сбор/рецепты/потребности/строительство.

## Самодостаточный промт для нового чата

```text
Продолжаем «Волчий брод — Северный тракт». Рабочая папка: C:\Users\Курбатов\new.
Сначала прочитай README.md, AGENTS.md, docs/handoff.md, docs/selected-gamedev-skills.md, docs/godot-vertical-slice.md и docs/toolchain.md, затем проверь git status, git log -5 и git diff.
Git: C:\Users\Курбатов\AppData\Local\GitHubDesktop\app-4.0.1\resources\app\git\cmd\git.exe. Node: C:\Users\Курбатов\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe. Godot 4.8: C:\Users\Курбатов\Tools\Godot-4.8\Godot_v4.8-stable_win64_console.exe. Blender 4.5.18 LTS: C:\Users\Курбатов\Tools\Blender-4.5.18\blender-4.5.18-windows-x64\blender.exe.
Состояние: ветка godot-migration отправлена в origin (перед handoff-коммитом HEAD 090945b; main и origin/main = 6bb8f4a, не менялись). Ветки/работы godot-art (6628cea) и godot-code (e52a461) влиты. В godot/ готов вертикальный срез Godot 4.8 Compatibility 1280×720: чанк 64×64, воин от третьего лица с камерой, один удар, один волк, HUD, сохранение v1, звук, benchmark и экспорт godot/build/windows/VolchiyBrod.exe (106 099 864 Б). Импорт, 5 headless-тестов (46+104+254+143+23 проверки), визуальный плейтест (25 проверок), браузерные build/verify/test start|native|nogl — зелёные. Benchmark: avg 70.54 FPS, 1% low 46.82, p95 16.434 мс. Доказательства — docs/evidence/ и docs/images/.
Не проверено: ручное управление физической мышью (CUA-доступ завершился таймаутом), прослушивание звука/LUFS; известны нефатальные предупреждения утечек в test_audio/test_slice. Полного переноса ещё нет.
Следующая задача: [указать]. Ограничения: main не менять; index.html только через build.cjs; браузерные офлайн-сборка, сохранения и WebGL/CPU сохранять; без новой прямой команды не пушить ничего кроме разрешённой ветки, не открывать PR/теги/релизы/Pages и не менять настройки; внешние зависимости не тянуть без согласования; Godot/Blender одновременно не запускать (8 ГБ ОЗУ, 2 ядра, HD 620).
```
