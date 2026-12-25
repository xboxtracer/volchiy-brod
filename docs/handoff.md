# Передача сессии — 25.12.2026 · базовый замер на RTX 3080 (этап 1)

> Этап 1 ТЗ на домашнем ПК с RTX 3080 выполнен: стенд проверен, срез импортирован, тесты и
> визуальный плейтест зелёные, `.exe` собран, профили medium/high измерены по 3 прогона в
> 1280×720. Следующий шаг — High-detail pass на одном участке ([remote-3080.md](remote-3080.md)).
> HD 620 остаётся недоступным: его 60 FPS **требует проверки на HD 620 после возврата**.

## Среда и git

- Рабочая папка: `C:\Users\Курбатов\new` (Windows 10, PowerShell 5.1).
- Git: `C:\Users\Курбатов\AppData\Local\GitHubDesktop\app-4.0.1\resources\app\git\cmd\git.exe`.
- Node: `C:\Users\Курбатов\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe`.
- Godot: `C:\Users\Курбатов\Tools\Godot-4.8\Godot_v4.8-stable_win64_console.exe` (GUI-редактор без `_console`), 4.8 stable official; шаблоны — `C:\Users\Курбатов\AppData\Roaming\Godot\export_templates\4.8.stable`.
- Blender: `C:\Users\Курбатов\Tools\Blender-4.5.18\blender-4.5.18-windows-x64\blender.exe`, 4.5.18 LTS.

### Стенд 3080 (домашний ПК, этап 1 выполнен)

- Репозиторий: `C:\Users\Overlord\Documents\volchiy-brod`, ветка `godot-migration`, `git status` чист.
- Godot: `C:\Users\Overlord\Documents\Strata\Workspace\tools\godot\Godot_v4.8-stable_win64_console.exe` (`4.8.stable.official.6b1d9928d`); шаблоны — `%APPDATA%\Godot\export_templates\4.8.stable`.
- Git: `C:\Users\Overlord\AppData\Local\GitHubDesktop\app-4.0.1\resources\app\git\cmd\git.exe` (в `PATH` его нет).
- Node для браузерных проверок: `C:\Users\Overlord\AppData\Local\Temp\opencode\node-v26.15.1-win-x64\node.exe`.
- Железо: RTX 3080 (10 ГБ, драйвер 32.0.16.2147), Ryzen 5 3600 6c/12t, 15,9 ГБ ОЗУ, Windows 10 Pro 19045.
- Blender 4.5.18 LTS на этом ПК ещё не ставился — нужен только для этапа 2.
- Интеграционная ветка **`godot-migration`** отправлена в `origin/godot-migration`.
  Последний коммит перед этим обновлением: **`8693803`** (`86938034443e2ca77894eaabb55c51088479ab93`) — «Обновить передачу после ручной приёмки и профилей качества». Коммит `0429a23` — сами профили качества. После `8693803` добавлены только документы для передачи на 3080; актуальный HEAD — `git log -1`.
- `main` и `origin/main` = **`6bb8f4a`** (v1.0.1), не менялись. PR, теги, релизы, GitHub Pages, настройки не трогались.
- Локальные worktree `godot-art` (`6628cea`) и `godot-code` (`e52a461`) влиты в интеграционную ветку и остаются локальными. Временный worktree A/B-сравнения удалён.
- Пуш разрешён только в `godot-migration`; других публикаций без новой явной команды не делать.

## Что уже сделано

- Вертикальный срез Godot 4.8 (Compatibility, 1280×720) в `godot/`: чанк 64×64 м, воин от третьего лица с камерой, один удар, один волк, HUD, сохранение v1 с `.bak`, звук, пауза, benchmark, экспорт Windows x64.
- **Ручная приёмка пользователем (25.12.2026):** 60 FPS, удалось убить волка, погибнуть от волка; картинка работает. Это закрывает главный пробел автотестов. Звук на слух и LUFS по-прежнему не оценены.
- **Профили качества** (новое в `0429a23`): «Низкая / Средняя / Высокая» в паузе (Esc → «Качество») и через `--quality=low|medium|high`. Хранятся в `user://settings.cfg` (отдельно от слотов), CLI имеет приоритет и не перезаписывает файл. «Средняя» — исходные настройки и профиль по умолчанию; «Высокая» — MSAA 2×, атлас теней 4096, 4 каскада, 96 м, дальность камеры 230 м, для 3080. Смена качества не меняет HP, волка, kills, позиции и сохранения.
- Исправлены находки: в `Quality.apply` атлас теней теперь 16-битный (`SHADOW_ATLAS_16_BITS = true`, как project setting; 32-битный заметно снижал FPS); benchmark-прогрев требует ≥2 с и ≥60 кадров; benchmark JSON пишет `quality`, `quality_preset`, `viewport_scaling_3d`, `viewport_msaa_3d`.
- Сборка: `godot/build/windows/VolchiyBrod.exe` — 106 107 136 Б, SHA-256 `DC33F46B6B94A503AAB372FBB26AD8944C29143A3C7006C8C25D88CE03EFF77F`; каталог `godot/build/` игнорируется git.
- Документы: [godot-vertical-slice.md](godot-vertical-slice.md) — итог, журнал, ограничения; [remote-3080.md](remote-3080.md) — чек-лист для 3080-ПК; [godot/README.md](../godot/README.md) — команды и профили; [godot-art.md](godot-art.md) — ассеты; [toolchain.md](toolchain.md) — инструменты; [godot-migration-plan.md](godot-migration-plan.md) — исходный план.
- Передача на домашний ПК: [handoff-3080.md](handoff-3080.md) — готовый промт и порядок первых шагов.
- **Базовый замер на 3080-ПК (этап 1, новое):** `--import` — код 0; 6 headless-тестов, суммарно 651 проверка, 0 провалов; визуальный плейтест 25/25 (6 PNG 1280×720); `--export-release "Windows Desktop"` — код 0, `VolchiyBrod.exe` 106 107 168 Б, SHA-256 `A138FD131A9CE4E7CF2C051688D877FD6CCE7DFF9B3759344B889F0916BD7CF0` (каталог `godot/build/` в git не входит). По 3 прогона `--benchmark-seconds=30` в 1280×720: **medium 1092,0 avg / 731,3 1% low / p95 1,131 мс**, **high 907,8 avg / 592,5 1% low / p95 1,391 мс**; `gl_compatibility` / `opengl3`, окно и viewport 1280×720. Доказательства — [docs/evidence/3080/](evidence/3080/), журнал — [godot-tests-3080.txt](evidence/3080/godot-tests-3080.txt).

## Проверки (после всех изменений)

- Godot import — код 0. Шесть headless-тестов, суммарно **651 проверка, 0 провалов**:
  `test_balance` 46, `test_save` 104, `test_audio` 254, `test_slice` 143, `test_benchmark` 23, `test_quality` 81 — все exit 0.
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

- **HD 620 сейчас недоступен** — его 60 FPS на этом ПК подтвердить нельзя: цифра **требует проверки на HD 620 после возврата**. На 3080 уже добавлены High-слои грунта, MultiMesh-растительность и варианты елей/камней. Детальные персонажи, скелетные анимации и отдельный проход света/тумана ещё впереди. См. [remote-3080.md](remote-3080.md).
- Ручной плейтест пользователем пройден; CUA-доступ к окну игры из этой сессии по-прежнему недоступен (таймаут). Автоматизированный визуальный плейтест — регрессионный, не замена ручному.
- Звук не прослушан; LUFS/true peak не измерялись. `fsync`/подписи `.exe` нет. Замеры на HD 620 шумные (общая машина); на 3080 три прогона стабильны — разброс среднего ≤0,2%.
- Полного переноса нет; браузерная версия остаётся основной. XP, лут, экипировка, квесты, другие враги, карта и survival-crafting не входят в срез.
- `godot/build/` в git не входит; `.exe` пересобирается командами из README (каталог `godot/build/windows` создать заранее).

## Следующие шаги

1. Этап 2 частично выполнен: benchmark поддерживает разрешение; грунт, MultiMesh и варианты деревьев/камней добавлены на одном участке. Последние 30-секундные High-замеры — 732,65 FPS avg в 1080p и 692,43 в 1440p; см. доказательства и ограничения в [godot-vertical-slice.md](godot-vertical-slice.md).
2. Следующий проход: оригинальные детальные модели воина и волка со скелетными анимациями; затем отдельно проверить свет, тени, туман и костёр. Каждый проход тестировать и замерять.
3. Blender 4.5.18 LTS установлен в пользовательский каталог; версия и способ установки записаны в [toolchain.md](toolchain.md).
4. Не ломать HD 620 / Medium 60 FPS, сохранения v1 и браузерную версию; следующие изменения — отдельным циклом Game Loop. HD 620 проверить после возврата.
5. Позже: XP/лут/квесты по RPG и save-systems, звук на слух, полный переезд и судьба браузерной версии.

## Самодостаточный промт для нового чата

```text
Продолжаем «Волчий брод — Северный тракт» на домашнем ПК с RTX 3080. Рабочая папка: C:\Users\Overlord\Documents\volchiy-brod (клонирована ветка godot-migration).
Сначала прочитай README.md, AGENTS.md, docs/handoff.md, docs/handoff-3080.md, docs/remote-3080.md, docs/godot-vertical-slice.md, docs/toolchain.md, docs/selected-gamedev-skills.md и godot/README.md, затем проверь git status, git log -5 --oneline и git diff.
Git: C:\Users\Overlord\AppData\Local\GitHubDesktop\app-4.0.1\resources\app\git\cmd\git.exe (в PATH его нет). Node (для браузерных проверок): C:\Users\Overlord\AppData\Local\Temp\opencode\node-v26.15.1-win-x64\node.exe. Godot 4.8: C:\Users\Overlord\Documents\Strata\Workspace\tools\godot\Godot_v4.8-stable_win64_console.exe. Blender 4.5.18 LTS: ещё не установлен — поставить официальный, когда дойдёт до ассетов.
Состояние: ветка godot-migration; main и origin/main = 6bb8f4a (v1.0.1, браузерная версия) — не менять. Этап 1 на 3080-ПК выполнен: --import, 6 headless-тестов (651 проверка), визуальный плейтест 25/25, экспорт release; по 3 прогона benchmark в 1280×720 — medium 1092,0 avg / 731,3 1% low / p95 1,131 мс, high 907,8 avg / 592,5 1% low / p95 1,391 мс, renderer gl_compatibility. Доказательства — docs/evidence/3080/. Профили «Низкая/Средняя/Высокая», сохранение v1 и браузерные build/verify/test — без изменений.
Следующая задача: этап 2 по docs/handoff-3080.md — добавить в benchmark --benchmark-width/--benchmark-height (с тестами, дефолт 1280×720 не менять), затем High-detail pass на одном участке (текстуры рельефа, растительность через MultiMesh, варианты елей и камней, более детальные воин и волк со скелетными анимациями, свет/туман), маленькими коммитами, с замером после каждой правки. Ограничения: main не менять; пушить только godot-migration; index.html и корневые браузерные исходники не менять; сохранения v1 не ломать; High не делать профилем по умолчанию; HD 620 недоступен — писать «требует проверки на HD 620 после возврата», не выдавать за проверенное; PR/теги/релизы/Pages/настройки и внешние зависимости — только по прямой команде; Godot и Blender одновременно не запускать.
```
