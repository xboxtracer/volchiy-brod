# Передача сессии — 25.12.2026 · после ручной приёмки, профили качества

> **Контекст исходного чата — около 400k токенов (выше порога AGENTS ~195–208k).** Новый крупный этап здесь не начинается. Следующая сессия — на домашнем ПК с RTX 3080 по [handoff-3080.md](handoff-3080.md) (готовый промт для копирования). Работаем на двух ПК по очереди.

## Среда и git

- Рабочая папка: `C:\Users\Курбатов\new` (Windows 10, PowerShell 5.1).
- Git: `C:\Users\Курбатов\AppData\Local\GitHubDesktop\app-4.0.1\resources\app\git\cmd\git.exe`.
- Node: `C:\Users\Курбатов\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe`.
- Godot: `C:\Users\Курбатов\Tools\Godot-4.8\Godot_v4.8-stable_win64_console.exe` (GUI-редактор без `_console`), 4.8 stable official; шаблоны — `C:\Users\Курбатов\AppData\Roaming\Godot\export_templates\4.8.stable`.
- Blender: `C:\Users\Курбатов\Tools\Blender-4.5.18\blender-4.5.18-windows-x64\blender.exe`, 4.5.18 LTS.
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

## Проверки (после всех изменений)

- Godot import — код 0. Шесть headless-тестов, суммарно **651 проверка, 0 провалов**:
  `test_balance` 46, `test_save` 104, `test_audio` 254, `test_slice` 143, `test_benchmark` 23, `test_quality` 81 — все exit 0.
- Визуальный плейтест `godot --path godot --script res://tests/playtest_visual.gd` — код 0, 25 проверок, 6 PNG 1280×720; в паузе OCR подтвердил выбор «качество / средняя» и пояснение. Кадр паузы обновлён.
- Benchmark (`.exe`, 1280×720, `gl_compatibility`, `opengl3_angle`, Intel HD Graphics 620):
  - финальный medium: 928 кадров за 15,01 с после 111 кадров прогрева; **avg 61,83 FPS, 1% low 35,09, p95 21,731 мс, p99 25,939, median 15,928, max 33,289**;
  - low (15 с): 55,78 avg / 31,40 low1 / p95 24,552; high (10 с): 33,48 avg / 23,62 low1 / p95 39,612. На HD 620 high не включать; low в шумном прогоне не дал выигрыша (вероятно, узкое место — CPU/фон).
  - Раньше до профилей medium давал 70,54 avg. Это не регрессия: A/B в одинаковых условиях старая сборка `5e8b366` — 57,68 и 52,60 avg, новая — 61,80 и 62,12 avg. Числа плавают из-за фоновой нагрузки общей машины.
  - JSON/PNG: [evidence/godot-benchmark.json](evidence/godot-benchmark.json), [PNG](evidence/godot-benchmark.png), [low](evidence/godot-quality-low-hd620.json), [high](evidence/godot-quality-high-hd620.json); сводка — [evidence/godot-tests.txt](evidence/godot-tests.txt).
- Браузерная версия: `build.cjs` (1138 KiB), `verify.cjs`, `test.cjs start|native|nogl` — код 0; `nogl` через CPU; `index.html` после сборки не изменился. `main` не менялся.
- Нефатальные предупреждения: `test_audio`, `test_slice`, `test_quality` при выходе печатают Godot-предупреждения об объектах/ресурсах (код 0) — технический долг тестов.

## Ограничения и что НЕ проверено

- **Доступа к 3080-ПК пока нет** (`RTX 3080 10 ГБ`, `16 ГБ ОЗУ`); на нём ничего не устанавливалось. High-детализация (текстуры рельефа, трава, новые модели, скелетные анимации) ещё **не начиналась** — сначала нужен базовый замер на 3080. См. [remote-3080.md](remote-3080.md).
- Ручной плейтест пользователем пройден; CUA-доступ к окну игры из этой сессии по-прежнему недоступен (таймаут). Автоматизированный визуальный плейтест — регрессионный, не замена ручному.
- Звук не прослушан; LUFS/true peak не измерялись. `fsync`/подписи `.exe` нет. Замеры FPS шумные, на общей машине; на 3080 замеров ещё нет.
- Полного переноса нет; браузерная версия остаётся основной. XP, лут, экипировка, квесты, другие враги, карта и survival-crafting не входят в срез.
- `godot/build/` в git не входит; `.exe` пересобирается командами из README (каталог `godot/build/windows` создать заранее).

## Следующие шаги

1. Когда пользователь включит 3080-ПК: выбрать доступ (Parsec либо Sunshine + Moonlight по LAN; для команд — SSH/WinRM/DSH-сессия), установить Godot 4.8 + шаблоны, клонировать `godot-migration`, прогнать тесты и benchmark medium/high по [remote-3080.md](remote-3080.md).
2. Если High на 3080 даёт запас >60 FPS — начинать High-detail pass на одном участке: рельефные текстуры, трава/папоротники, варианты елей/камней, более детальные воин и волк со скелетными анимациями, свет/туман. Одна проверяемая правка → замер на обоих ПК.
3. Не ломать HD 620 / Medium 60 FPS, сохранения и браузерную версию; следующие крупные изменения — отдельным циклом Game Loop.
4. Позже: XP/лут/квесты по RPG и save-systems, звук на слух, полный переезд и судьба браузерной версии.

## Самодостаточный промт для нового чата

```text
Продолжаем «Волчий брод — Северный тракт». Рабочая папка: C:\Users\Курбатов\new.
Сначала прочитай README.md, AGENTS.md, docs/handoff.md, docs/selected-gamedev-skills.md, docs/godot-vertical-slice.md, docs/remote-3080.md и docs/toolchain.md, затем проверь git status, git log -5 и git diff.
Git: C:\Users\Курбатов\AppData\Local\GitHubDesktop\app-4.0.1\resources\app\git\cmd\git.exe. Node: C:\Users\Курбатов\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe. Godot 4.8: C:\Users\Курбатов\Tools\Godot-4.8\Godot_v4.8-stable_win64_console.exe. Blender 4.5.18 LTS: C:\Users\Курбатов\Tools\Blender-4.5.18\blender-4.5.18-windows-x64\blender.exe.
Состояние: ветка godot-migration отправлена в origin (HEAD перед handoff 0429a23; main и origin/main = 6bb8f4a). В godot/ работает вертикальный срез Godot 4.8 Compatibility 1280×720: чанк 64×64, воин от третьего лица с камерой, один удар, один волк, HUD, сохранение v1, звук, benchmark, экспорт godot/build/windows/VolchiyBrod.exe (106 107 136 Б). Добавлены профили качества «Низкая/Средняя/Высокая» в паузе и через --quality=low|medium|high, settings.cfg, benchmark JSON с quality. 6 headless-тестов = 651 проверка, визуальный плейтест 25 проверок, браузерные build/verify/test start|native|nogl — зелёные. Пользователь вручную подтвердил: 60 FPS, волк убит, герой погиб, картинка работает. Финальный medium benchmark: 61.83 avg, 35.09 1% low, p95 21.731 мс; high на HD 620 ≈33 FPS (не включать), low ≈56. A/B подтвердил отсутствие регрессии medium. Доказательства — docs/evidence/ и docs/images/.
Следующая задача: [указать]. Пока нет доступа к 3080-ПК; когда появится — действовать по docs/remote-3080.md: сначала замеры medium/high на 3080, затем High-detail pass на одном участке (текстуры рельефа, растительность, модели и скелетные анимации). Ограничения: main не менять; index.html только через build.cjs; браузерные офлайн-сборка, сохранения и WebGL/CPU сохранять; без прямой команды не пушить ничего кроме разрешённой ветки, не открывать PR/теги/релизы/Pages и не менять настройки; внешние зависимости не тянуть без согласования; Godot/Blender одновременно не запускать (8 ГБ ОЗУ, 2 ядра, HD 620).
```
