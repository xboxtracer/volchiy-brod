extends SceneTree
## Проверки единого источника боевых чисел.
## Запуск: godot --headless --path godot --script res://tests/test_balance.gd

const Balance = preload("res://scripts/balance.gd")

var _failures: Array = []
var _checks: int = 0


func _initialize() -> void:
    print("=== test_balance: таблица урона ===")
    for line in Balance.table_lines():
        print("БАЛАНС | " + line)

    _test_targets()
    _test_formula()
    _test_edges()
    _test_hits()
    _test_validate()

    if _failures.is_empty():
        print("Проверок: %d, провалов: 0" % _checks)
        print("TEST_BALANCE ok")
        quit(0)
    else:
        for failure in _failures:
            printerr("  FAIL: " + failure)
        print("Проверок: %d, провалов: %d" % [_checks, _failures.size()])
        print("TEST_BALANCE FAIL")
        quit(1)


func _check(condition: bool, label: String) -> void:
    _checks += 1
    if condition:
        print("  ok  " + label)
    else:
        _failures.append(label)
        printerr("  FAIL " + label)


func _test_targets() -> void:
    print("--- цели ---")
    var hits_to_kill_wolf: int = Balance.warrior_hits_to_kill_wolf()
    var hits_to_die: int = Balance.wolf_hits_to_kill_warrior()
    _check(hits_to_kill_wolf == 3, "волк умирает за 3 удара воина (цель 2–4)")
    _check(hits_to_kill_wolf >= 2 and hits_to_kill_wolf <= 4, "3 входит в цель 2–4")
    _check(hits_to_die == 6, "герой погибает от 6 ударов волка (цель 5–8)")
    _check(hits_to_die >= 5 and hits_to_die <= 8, "6 входит в цель 5–8")
    _check(Balance.warrior_damage() >= 1 and Balance.wolf_damage() >= 1, "оба удара положительны")
    _check(hits_to_kill_wolf * Balance.warrior_damage() >= Balance.WOLF_MAX_HP, "3 удара воина снимают всё здоровье волка")
    _check((hits_to_kill_wolf - 1) * Balance.warrior_damage() < Balance.WOLF_MAX_HP, "2 удара воина волка не убивают")
    _check((hits_to_die - 1) * Balance.wolf_damage() < Balance.WARRIOR_MAX_HP, "5 ударов волка героя не убивают")
    _check(hits_to_die * Balance.wolf_damage() >= Balance.WARRIOR_MAX_HP, "6 ударов волка снимают всё здоровье героя")


func _test_formula() -> void:
    print("--- формула round(attack * 100 / (100 + defense)) ---")
    _check(Balance.damage(20, 0) == 20, "defense 0: 20 → 20")
    _check(Balance.damage(18, 0) == 18, "defense 0: 18 → 18")
    _check(Balance.damage(10, 100) == 5, "defense 100 вдвое уменьшает урон: 10 → 5")
    _check(Balance.damage(10, 50) == 7, "10 при defense 50: 6.67 → 7 (следующий шаг после 6)")
    _check(Balance.damage(7, 33) == 5, "7 при defense 33: 5.26 → 5")
    _check(Balance.damage(3, 20) == 3, "3 при defense 20: 2.5 → 3 (round половины вверх)")
    _check(Balance.damage(9, 20) == 8, "9 при defense 20: 7.5 → 8 (round половины вверх)")
    _check(Balance.damage(6, 20) == 5, "6 при defense 20: ровно 5")

    # Сверка с эталонной записью контракта на сетке значений.
    var mismatches: int = 0
    var attacks: Array = [1, 3, 7, 10, 20, 37, 100, 999]
    var defenses: Array = [0, 1, 7, 20, 33, 50, 100, 250, 1000, 1000000]
    for attack in attacks:
        for defense in defenses:
            var expected: int = int(round(float(attack) * 100.0 / (100.0 + float(defense))))
            expected = maxi(Balance.MIN_DAMAGE, expected)
            if Balance.damage(int(attack), int(defense)) != expected:
                mismatches += 1
    _check(mismatches == 0, "сетка 80 пар attack×defense совпадает с формулой (расхождений: %d)" % mismatches)

    var non_monotonic: int = 0
    for attack in attacks:
        var previous: int = Balance.damage(int(attack), 0)
        for defense in defenses:
            var current: int = Balance.damage(int(attack), int(defense))
            if current > previous:
                non_monotonic += 1
            previous = current
    _check(non_monotonic == 0, "рост защиты никогда не увеличивает урон")


func _test_edges() -> void:
    print("--- граничные случаи ---")
    _check(Balance.damage(0, 0) == 0, "attack 0 → 0")
    _check(Balance.damage(-5, 10) == 0, "отрицательный attack → 0")
    _check(Balance.damage(20, -50) == 20, "отрицательная защита трактуется как 0")
    _check(Balance.damage(20, 1000000) == 1, "огромная защита не обнуляет удар: минимум 1")
    _check(Balance.damage(1, 1000000000) == 1, "attack 1 и огромная защита → минимум 1")
    _check(Balance.damage(20, 1000000000) == 1, "attack 20 и огромная защита → минимум 1")
    _check(Balance.damage(20, 1000000000) > 0, "урон с большой защитой положителен")
    _check(Balance.damage(20, 1000000000) == Balance.MIN_DAMAGE, "минимум урона равен MIN_DAMAGE")
    _check(Balance.damage(1000000, 0) == 1000000, "большой attack без защиты не теряет точность")
    _check(Balance.damage(20, 0) == Balance.damage(Balance.WARRIOR_ATTACK, Balance.WOLF_DEFENSE), "константа воина совпадает с формулой")
    _check(Balance.damage(18, 0) == Balance.damage(Balance.WOLF_ATTACK, Balance.WARRIOR_DEFENSE), "константа волка совпадает с формулой")


func _test_hits() -> void:
    print("--- удары до убийства ---")
    _check(Balance.hits_to_kill(60, 20) == 3, "60 HP / 20 = 3 удара")
    _check(Balance.hits_to_kill(100, 18) == 6, "100 HP / 18 = 6 ударов")
    _check(Balance.hits_to_kill(60, 19) == 4, "60 HP / 19 = 4 удара (округление вверх)")
    _check(Balance.hits_to_kill(1, 1) == 1, "1 HP / 1 = 1 удар")
    _check(Balance.hits_to_kill(5, 17) == 1, "хватает одного удара")
    _check(Balance.hits_to_kill(18, 17) == 2, "18 HP / 17 = 2 удара")
    _check(Balance.hits_to_kill(100, 0) == -1, "нулевой урон → -1")
    _check(Balance.hits_to_kill(0, 10) == 0, "нулевое здоровье → 0 ударов")
    _check(Balance.hits_to_kill(60, 60) == 1, "ровно хватает одного удара")


func _test_validate() -> void:
    print("--- валидатор целей ---")
    var result: Dictionary = Balance.validate()
    _check(result["ok"], "Balance.validate() возвращает ok")
    _check(result["errors"].is_empty(), "ошибок валидатора нет")
    _check(result["rows"].size() == 2, "две строки таблицы: воин→волк и волк→воин")
    for row in result["rows"]:
        _check(row["hits"] >= row["target_min"] and row["hits"] <= row["target_max"], "строка «%s → %s» в цели %d–%d" % [row["attacker"], row["defender"], row["target_min"], row["target_max"]])
        _check(row["damage"] == Balance.damage(row["attack"], row["defense"]), "строка «%s → %s» использует ту же формулу" % [row["attacker"], row["defender"]])
