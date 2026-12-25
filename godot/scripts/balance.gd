extends RefCounted
## Единый источник боевых чисел и формул вертикального среза.
##
## Формула урона: round(attack * 100 / (100 + defense)), округление один раз.
## Защита не может сделать урон отрицательным или нулевым: для attack > 0
## действует пол MIN_DAMAGE. Отрицательная защита трактуется как ноль.
## XP, уровни, лут, экипировка и квесты в срез не входят.

const WARRIOR_MAX_HP: int = 100
const WARRIOR_ATTACK: int = 20
const WARRIOR_DEFENSE: int = 0

const WOLF_MAX_HP: int = 60
const WOLF_ATTACK: int = 18
const WOLF_DEFENSE: int = 0

const MIN_DAMAGE: int = 1

# Цели баланса из плана: обычный враг умирает за 2–4 удара,
# герой выдерживает 5–8 ударов волка.
const TARGET_HITS_TO_KILL_MIN: int = 2
const TARGET_HITS_TO_KILL_MAX: int = 4
const TARGET_HITS_TO_DIE_MIN: int = 5
const TARGET_HITS_TO_DIE_MAX: int = 8

# Один удар: замах → рубящая дуга → короткая фиксация → возврат стойки.
const ATTACK_WINDUP: float = 0.12
const ATTACK_SWING_TIME: float = 0.16
const ATTACK_RECOVER_TIME: float = 0.10
const ATTACK_RETURN_TIME: float = 0.24
const ATTACK_TOTAL_TIME: float = 0.62
const ATTACK_ACTIVE_TIME: float = 0.28
const ATTACK_COOLDOWN: float = 0.68

const ATTACK_RANGE: float = 2.7
const ATTACK_HALF_ARC_DEG: float = 62.0
const ATTACK_AIM_ASSIST_RANGE: float = 1.3
const ATTACK_AIM_ASSIST_ANGLE_DEG: float = 55.0
const ATTACK_VERTICAL_TOLERANCE: float = 1.6
const ATTACK_MOVE_FACTOR: float = 0.35

const WARRIOR_WALK_SPEED: float = 4.2
const WARRIOR_SPRINT_SPEED: float = 6.6

const WOLF_SPEED: float = 4.8
const WOLF_AGGRO_RANGE: float = 20.0
const WOLF_ATTACK_RANGE: float = 2.25
const WOLF_ATTACK_REACH: float = 2.6
const WOLF_WINDUP: float = 0.45
const WOLF_ATTACK_RECOVER_TIME: float = 0.55
const WOLF_ATTACK_COOLDOWN: float = 1.15
const WOLF_ATTACK_VERTICAL_TOLERANCE: float = 1.6
const WOLF_STOP_DISTANCE: float = 1.9


## Урон после одной защиты. Для attack <= 0 урона нет (0).
static func damage(attack: int, defense: int) -> int:
    if attack <= 0:
        return 0
    var safe_defense: int = maxi(defense, 0)
    var raw: float = float(attack) * 100.0 / float(100 + safe_defense)
    var rounded: int = int(round(raw))
    return maxi(MIN_DAMAGE, rounded)


static func warrior_damage() -> int:
    return damage(WARRIOR_ATTACK, WOLF_DEFENSE)


static func wolf_damage() -> int:
    return damage(WOLF_ATTACK, WARRIOR_DEFENSE)


## Сколько ударов нужно, чтобы снять hit_points. -1 — урон нулевой.
static func hits_to_kill(hit_points: int, damage_per_hit: int) -> int:
    if hit_points <= 0:
        return 0
    if damage_per_hit <= 0:
        return -1
    return int(ceil(float(hit_points) / float(damage_per_hit)))


static func warrior_hits_to_kill_wolf() -> int:
    return hits_to_kill(WOLF_MAX_HP, warrior_damage())


static func wolf_hits_to_kill_warrior() -> int:
    return hits_to_kill(WARRIOR_MAX_HP, wolf_damage())


## Проверка целей баланса. Возвращает {ok, errors, rows}.
static func validate() -> Dictionary:
    var errors: Array = []
    var hits_to_kill_wolf: int = warrior_hits_to_kill_wolf()
    var hits_to_die: int = wolf_hits_to_kill_warrior()

    if warrior_damage() <= 0:
        errors.append("Урон воина по волку должен быть положительным.")
    if wolf_damage() <= 0:
        errors.append("Урон волка по воину должен быть положительным.")
    if warrior_damage() >= WOLF_MAX_HP:
        errors.append("Волк не должен умирать с одного удара.")
    if hits_to_kill_wolf < TARGET_HITS_TO_KILL_MIN or hits_to_kill_wolf > TARGET_HITS_TO_KILL_MAX:
        errors.append("Ударов до убийства волка: %d, цель %d–%d." % [
            hits_to_kill_wolf, TARGET_HITS_TO_KILL_MIN, TARGET_HITS_TO_KILL_MAX,
        ])
    if hits_to_die < TARGET_HITS_TO_DIE_MIN or hits_to_die > TARGET_HITS_TO_DIE_MAX:
        errors.append("Ударов до гибели героя: %d, цель %d–%d." % [
            hits_to_die, TARGET_HITS_TO_DIE_MIN, TARGET_HITS_TO_DIE_MAX,
        ])
    if WOLF_DEFENSE < 0 or WARRIOR_DEFENSE < 0:
        errors.append("Защита в таблице не может быть отрицательной.")
    if WOLF_MAX_HP <= 0 or WARRIOR_MAX_HP <= 0:
        errors.append("Здоровье должно быть положительным.")

    var rows: Array = [
        {
            "attacker": "Воин",
            "defender": "Волк",
            "hp": WOLF_MAX_HP,
            "attack": WARRIOR_ATTACK,
            "defense": WOLF_DEFENSE,
            "damage": warrior_damage(),
            "hits": hits_to_kill_wolf,
            "target_min": TARGET_HITS_TO_KILL_MIN,
            "target_max": TARGET_HITS_TO_KILL_MAX,
        },
        {
            "attacker": "Волк",
            "defender": "Воин",
            "hp": WARRIOR_MAX_HP,
            "attack": WOLF_ATTACK,
            "defense": WARRIOR_DEFENSE,
            "damage": wolf_damage(),
            "hits": hits_to_die,
            "target_min": TARGET_HITS_TO_DIE_MIN,
            "target_max": TARGET_HITS_TO_DIE_MAX,
        },
    ]
    return {"ok": errors.is_empty(), "errors": errors, "rows": rows}


## Строки таблицы для лога теста и документации.
static func table_lines() -> Array:
    var lines: Array = []
    for row in validate()["rows"]:
        lines.append("%s → %s | HP %d | урон %d | ударов %d | цель %d–%d" % [
            row["attacker"], row["defender"], row["hp"], row["damage"], row["hits"],
            row["target_min"], row["target_max"],
        ])
    return lines
