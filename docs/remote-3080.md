# Стенд 3080: что сделать, когда появится доступ

Готовый самодостаточный промт для нового чата на 3080-ПК — в [handoff-3080.md](handoff-3080.md).

Статус: **шаги 1–2 выполнены 25.12.2026** на домашнем ПК с RTX 3080 (Windows 10 Pro 19045,
Ryzen 5 3600, 15,9 ГБ ОЗУ). Фактические железо, тесты и FPS — в
[godot-vertical-slice.md](godot-vertical-slice.md) и [handoff.md](handoff.md); доказательства —
в [evidence/3080/](evidence/3080/). Остался шаг 3 (High-detail pass).

## Зачем он нужен

- отдельный **High-стенд** для проверки профиля «Высокая» и будущей высокодетальной графики;
- ускорение Blender для рендеров, запекания и тяжёлых ассетов;
- возможность запускать игру на 3080 и получать изображение на текущий ПК через поток
  (Parsec или Sunshine + Moonlight по локальной сети). Это не «видеокарта по сети» для
  текущего окна, а второй компьютер с игрой.

Локальный HD 620 остаётся обязательным Low/Medium-стендом: его 60 FPS и сохранения
нельзя приносить в жертву.

## Доступ и безопасность

Нужен явный доступ пользователя к 3080-ПК. Пароли, ключи и коды в чат и репозиторий не
писать. Возможные варианты, выбрать один:

1. **Parsec** или **Sunshine + Moonlight** по LAN — для просмотра и игры; на 3080-ПК
   ставится хост, на текущем ПК — клиент. Для настройки можно один раз подключиться по
   RDP, но не использовать RDP для оценки плавности и FPS.
2. **SSH/WinRM/DSH-сессия на 3080-ПК** — для запуска команд, тестов и benchmark без
   передачи изображения. Исходники — через git, только ветка `godot-migration`.
3. Если машины не в одной локальной сети — сначала отдельно решить вопрос безопасного
   канала (например, Tailscale/ZeroTier), не открывая порты в интернет вслепую.

## Шаг 1. Подготовить 3080-ПК (первый вечер)

- [ ] Установить официальный **Godot 4.8 stable** для Windows x64 и официальные шаблоны
  экспорта 4.8 (те же ссылки и контрольные суммы, что в [toolchain.md](toolchain.md)).
  Для ассетов позже — Blender 4.5.18 LTS, если его ещё нет.
- [ ] Клонировать/обновить репозиторий, перейти на `godot-migration`; проверить
  `git status`, `git log -1` и что `main` не изменён.
- [ ] Импортировать ресурсы и прогнать тесты:

  ```powershell
  $Godot = '<путь к Godot_v4.8-stable_win64_console.exe>'
  & $Godot --headless --path godot --import
  & $Godot --headless --path godot --script res://tests/test_balance.gd
  & $Godot --headless --path godot --script res://tests/test_save.gd
  & $Godot --headless --path godot --script res://tests/test_audio.gd
  & $Godot --headless --path godot --script res://tests/test_slice.gd
  & $Godot --headless --path godot --script res://tests/test_benchmark.gd
  & $Godot --headless --path godot --script res://tests/test_quality.gd
  & $Godot --path godot --script res://tests/playtest_visual.gd
  ```

- [ ] Собрать `.exe`:

  ```powershell
  New-Item -ItemType Directory -Force -Path godot\build\windows | Out-Null
  & $Godot --headless --path godot --export-release "Windows Desktop" build/windows/VolchiyBrod.exe
  ```

## Шаг 2. Первый замер 3080 (сравнение с HD 620)

Сначала мерить **1280×720** — так же, как на HD 620, чтобы сравнение было честным.
Запускать каждый профиль по 2–3 раза, окно не перекрывать, фоновые игры/обновления закрыть.

```powershell
$exe = '<путь к репозиторию>\godot\build\windows\VolchiyBrod.exe'
& $exe -- --benchmark --benchmark-seconds=30 --quality=medium `
  --benchmark-output=<путь>\3080-medium.json --benchmark-screenshot=<путь>\3080-medium.png
& $exe -- --benchmark --benchmark-seconds=30 --quality=high `
  --benchmark-output=<путь>\3080-high.json --benchmark-screenshot=<путь>\3080-high.png
```

`--quality=medium` должен воспроизвести настройки HD 620, `--quality=high` включает
MSAA 2×, атлас теней 4096, 4 каскада и дальность теней 96 м. JSON содержит поля
`quality`, `quality_preset`, `viewport_scaling_3d`, `viewport_msaa_3d`, `avg_fps`,
`low_1pct_fps`, `p95_frame_ms`, `window`, `renderer`.

Приёмка первого замера:

- `renderer == "gl_compatibility"`, окно и viewport 1280×720;
- оба профиля запускаются без ошибок, тесты и сохранения не меняются;
- High на 3080 должен дать заметный запас сверх 60 FPS; если его нет — сначала разобраться
  в узком месте (CPU/драйвер/фон), а не повышать детализацию вслепую;
- результаты положить в `docs/evidence/3080/` и записать в отчёт, не перезаписывая
  `docs/evidence/godot-benchmark.*` для HD 620.

Этот шаг **выполнен 25.12.2026** (по 3 прогона medium и high, 1280×720, `gl_compatibility`):
medium 1092,0 avg / 731,3 1% low / p95 1,131 мс; high 907,8 avg / 592,5 1% low / p95 1,391 мс.
JSON и PNG — в [evidence/3080/](evidence/3080/).

## Шаг 3. После базового замера — High-detail pass

Только после шага 2, на отдельной ветке/этапе и с замером после одного изменения:

1. добавить опцию разрешения benchmark (1080p/1440p) и проверить High на 3080;
2. улучшить один участок тракта: текстурные слои рельефа, трава/папоротники через
   `MultiMesh`, больше вариантов елей и камней, тени/туман;
3. переделать воина и волка: больше геометрии и **скелетные анимации** (покой, шаг, бег,
   удар, урон, смерть) — без них высокодетальная модель всё равно выглядит статичной;
4. сравнить скриншоты и FPS на обоих ПК. Критерий: HD 620 / Medium не ниже 60 FPS в
   1280×720; 3080 / High — 60+ FPS в выбранном разрешении; тесты и сохранения зелёные.

Не переносить сразу весь мир 6,8 км² и не включать топовые эффекты по умолчанию: сначала
один показательный участок, затем расширение.
