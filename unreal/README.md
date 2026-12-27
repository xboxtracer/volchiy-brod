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

## Статус

Этап 0 (гейт) пройден: UE 5.9.0 установлен, проект создан и собирается, headless-автоматизация
работает. Дальше — этап 1: импорт GLB (Interchange), скелеты/клипы, ретаргет, участок 64×64 м.
Godot-срез (`godot/`) остаётся замороженным эталоном для сравнения.
