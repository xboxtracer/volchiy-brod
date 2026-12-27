# Волчий брод — Северный тракт · порт на Unreal Engine 5.9

Эта папка — место для UE-проекта переноса. Ветка `ue-migration` (worktree
`.worktrees/ue-migration`). План и гейт — [../docs/ue-migration-plan.md](../docs/ue-migration-plan.md).

## Состав

- `Data/balance.json` — боевые числа, экспортированные из `godot/scripts/balance.gd`
  (источник истины остаётся в Godot). Ими будут наполняться Data Table / настройки в UE.
- `tools/export_balance.py` — генератор `Data/balance.json`; заодно проверяет цели баланса.
- `VolchiyBrodUe/` — сам UE-проект (появится после установки UE 5.9).

## Регенерация баланса

```powershell
python unreal\tools\export_balance.py
```

Скрипт без внешних зависимостей, читает `godot/scripts/balance.gd`, пишет `unreal/Data/balance.json`
и выходит с кодом 1, если цели баланса нарушены (волк умирает за 2–4 удара, герой за 5–8).

## Статус

UE 5.9 на машине не установлен — проект ещё не создан, работы на этапе 0 (гейт).
Godot-срез продолжает собираться из `godot-migration` и остаётся эталоном для сравнения.
