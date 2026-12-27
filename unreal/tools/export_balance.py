#!/usr/bin/env python3
"""Экспорт боевых чисел из godot/scripts/balance.gd в unreal/Data/balance.json.

Источник истины — GDScript-константы в balance.gd. Скрипт только читает их,
считает производные значения (урон, число ударов) и проверяет цели баланса.
Внешних зависимостей нет; при нарушении целей выходит с кодом 1.
"""

from __future__ import annotations

import json
import math
import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parents[2]
SRC = REPO / "godot" / "scripts" / "balance.gd"
DST = REPO / "unreal" / "Data" / "balance.json"

# const NAME: int|float = 123 или -1.5
LINE = re.compile(r"^const\s+([A-Z][A-Z0-9_]*)\s*:\s*(int|float)\s*=\s*(-?\d+(?:\.\d+)?)\s*$")

REQUIRED = (
    "WARRIOR_MAX_HP", "WARRIOR_ATTACK", "WARRIOR_DEFENSE",
    "WOLF_MAX_HP", "WOLF_ATTACK", "WOLF_DEFENSE", "MIN_DAMAGE",
    "TARGET_HITS_TO_KILL_MIN", "TARGET_HITS_TO_KILL_MAX",
    "TARGET_HITS_TO_DIE_MIN", "TARGET_HITS_TO_DIE_MAX",
    "ATTACK_WINDUP", "ATTACK_SWING_TIME", "ATTACK_RECOVER_TIME", "ATTACK_RETURN_TIME",
    "ATTACK_TOTAL_TIME", "ATTACK_ACTIVE_TIME", "ATTACK_COOLDOWN",
    "ATTACK_RANGE", "ATTACK_HALF_ARC_DEG", "ATTACK_AIM_ASSIST_RANGE",
    "ATTACK_AIM_ASSIST_ANGLE_DEG", "ATTACK_VERTICAL_TOLERANCE", "ATTACK_MOVE_FACTOR",
    "WARRIOR_WALK_SPEED", "WARRIOR_SPRINT_SPEED",
    "WOLF_SPEED", "WOLF_AGGRO_RANGE", "WOLF_ATTACK_RANGE", "WOLF_ATTACK_REACH",
    "WOLF_WINDUP", "WOLF_ATTACK_RECOVER_TIME", "WOLF_ATTACK_COOLDOWN",
    "WOLF_ATTACK_VERTICAL_TOLERANCE", "WOLF_STOP_DISTANCE",
)


def parse_constants(text: str) -> dict:
    out: dict = {}
    for raw in text.splitlines():
        match = LINE.match(raw.strip())
        if match:
            name, kind, value = match.group(1), match.group(2), match.group(3)
            out[name] = int(value) if kind == "int" else float(value)
    return out


def damage(attack: int, defense: int, min_damage: int) -> int:
    """round(attack * 100 / (100 + defense)), пол MIN_DAMAGE только для attack > 0."""
    if attack <= 0:
        return 0
    raw = float(attack) * 100.0 / float(100 + max(defense, 0))
    return max(min_damage, int(round(raw)))


def hits_to_kill(hit_points: int, damage_per_hit: int) -> int:
    if hit_points <= 0:
        return 0
    if damage_per_hit <= 0:
        return -1
    return int(math.ceil(float(hit_points) / float(damage_per_hit)))


def main() -> int:
    if not SRC.is_file():
        print(f"ERROR: not found: {SRC}")
        return 1

    c = parse_constants(SRC.read_text(encoding="utf-8"))
    missing = [name for name in REQUIRED if name not in c]
    if missing:
        print("ERROR: constants missing in balance.gd: " + ", ".join(missing))
        return 1

    warrior_damage = damage(c["WARRIOR_ATTACK"], c["WOLF_DEFENSE"], c["MIN_DAMAGE"])
    wolf_damage = damage(c["WOLF_ATTACK"], c["WARRIOR_DEFENSE"], c["MIN_DAMAGE"])
    hits_kill_wolf = hits_to_kill(c["WOLF_MAX_HP"], warrior_damage)
    hits_die_hero = hits_to_kill(c["WARRIOR_MAX_HP"], wolf_damage)

    errors = []
    if warrior_damage <= 0 or wolf_damage <= 0:
        errors.append("damage must be positive on both sides")
    if warrior_damage >= c["WOLF_MAX_HP"]:
        errors.append("wolf must not die in one hit")
    if not (c["TARGET_HITS_TO_KILL_MIN"] <= hits_kill_wolf <= c["TARGET_HITS_TO_KILL_MAX"]):
        errors.append(
            f"hits to kill wolf = {hits_kill_wolf}, target "
            f"{c['TARGET_HITS_TO_KILL_MIN']}-{c['TARGET_HITS_TO_KILL_MAX']}"
        )
    if not (c["TARGET_HITS_TO_DIE_MIN"] <= hits_die_hero <= c["TARGET_HITS_TO_DIE_MAX"]):
        errors.append(
            f"hits to die hero = {hits_die_hero}, target "
            f"{c['TARGET_HITS_TO_DIE_MIN']}-{c['TARGET_HITS_TO_DIE_MAX']}"
        )
    if c["WOLF_DEFENSE"] < 0 or c["WARRIOR_DEFENSE"] < 0:
        errors.append("defense must not be negative")
    if c["WOLF_MAX_HP"] <= 0 or c["WARRIOR_MAX_HP"] <= 0:
        errors.append("hit points must be positive")

    data = {
        "_comment": (
            "Экспорт godot/scripts/balance.gd; источник истины — GDScript-константы. "
            "Файл пересобирается unreal/tools/export_balance.py, вручную не правится."
        ),
        "source": "godot/scripts/balance.gd",
        "generated_by": "unreal/tools/export_balance.py",
        "formula": {
            "damage": "attack <= 0 ? 0 : max(MIN_DAMAGE, round(attack * 100 / (100 + max(defense, 0))))",
            "hits_to_kill": "hit_points <= 0 ? 0 : ceil(hit_points / damage)",
        },
        "stats": {
            "warrior": {
                "max_hp": c["WARRIOR_MAX_HP"],
                "attack": c["WARRIOR_ATTACK"],
                "defense": c["WARRIOR_DEFENSE"],
            },
            "wolf": {
                "max_hp": c["WOLF_MAX_HP"],
                "attack": c["WOLF_ATTACK"],
                "defense": c["WOLF_DEFENSE"],
            },
            "min_damage": c["MIN_DAMAGE"],
        },
        "damage": {
            "warrior_to_wolf": warrior_damage,
            "wolf_to_warrior": wolf_damage,
        },
        "derived": {
            "hits_to_kill_wolf": hits_kill_wolf,
            "hits_to_die_hero": hits_die_hero,
            "target_hits_to_kill_wolf": [c["TARGET_HITS_TO_KILL_MIN"], c["TARGET_HITS_TO_KILL_MAX"]],
            "target_hits_to_die_hero": [c["TARGET_HITS_TO_DIE_MIN"], c["TARGET_HITS_TO_DIE_MAX"]],
        },
        "warrior_attack": {
            "windup_s": c["ATTACK_WINDUP"],
            "swing_s": c["ATTACK_SWING_TIME"],
            "recover_s": c["ATTACK_RECOVER_TIME"],
            "return_s": c["ATTACK_RETURN_TIME"],
            "total_s": c["ATTACK_TOTAL_TIME"],
            "active_s": c["ATTACK_ACTIVE_TIME"],
            "cooldown_s": c["ATTACK_COOLDOWN"],
            "range_m": c["ATTACK_RANGE"],
            "half_arc_deg": c["ATTACK_HALF_ARC_DEG"],
            "aim_assist_range_m": c["ATTACK_AIM_ASSIST_RANGE"],
            "aim_assist_angle_deg": c["ATTACK_AIM_ASSIST_ANGLE_DEG"],
            "vertical_tolerance_m": c["ATTACK_VERTICAL_TOLERANCE"],
            "move_factor": c["ATTACK_MOVE_FACTOR"],
        },
        "movement": {
            "warrior_walk_speed": c["WARRIOR_WALK_SPEED"],
            "warrior_sprint_speed": c["WARRIOR_SPRINT_SPEED"],
            "wolf_speed": c["WOLF_SPEED"],
        },
        "wolf_ai": {
            "aggro_range_m": c["WOLF_AGGRO_RANGE"],
            "attack_range_m": c["WOLF_ATTACK_RANGE"],
            "attack_reach_m": c["WOLF_ATTACK_REACH"],
            "windup_s": c["WOLF_WINDUP"],
            "recover_s": c["WOLF_ATTACK_RECOVER_TIME"],
            "cooldown_s": c["WOLF_ATTACK_COOLDOWN"],
            "vertical_tolerance_m": c["WOLF_ATTACK_VERTICAL_TOLERANCE"],
            "stop_distance_m": c["WOLF_STOP_DISTANCE"],
        },
        "constants_raw": {name: c[name] for name in sorted(c)},
    }

    DST.parent.mkdir(parents=True, exist_ok=True)
    # newline="\n": файл всегда в LF, как требует .gitattributes (text=auto eol=lf).
    DST.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    print(f"OK: wrote {DST.relative_to(REPO)}")
    print(f"warrior -> wolf: damage {warrior_damage}, hits {hits_kill_wolf} "
          f"(target {c['TARGET_HITS_TO_KILL_MIN']}-{c['TARGET_HITS_TO_KILL_MAX']})")
    print(f"wolf -> warrior: damage {wolf_damage}, hits {hits_die_hero} "
          f"(target {c['TARGET_HITS_TO_DIE_MIN']}-{c['TARGET_HITS_TO_DIE_MAX']})")
    if errors:
        for item in errors:
            print("FAIL: " + item)
        return 1
    print("balance targets OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
