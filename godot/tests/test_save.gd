extends SceneTree
## Проверки версионированных сохранений (только user://test_saves, с уборкой).
## Запуск: godot --headless --path godot --script res://tests/test_save.gd

const TestSupport = preload("res://tests/test_support.gd")
const SaveSystem = preload("res://scripts/save_system.gd")

var _failures: Array = []
var _checks: int = 0


func _initialize() -> void:
    TestSupport.clean_test_dir()
    TestSupport.ensure_test_dir()
    print("=== test_save: round-trip, .bak, версии, валидация ===")
    _run()
    TestSupport.clean_test_dir()

    if _failures.is_empty():
        print("Проверок: %d, провалов: 0" % _checks)
        print("SAVE_ROUNDTRIP ok")
        print("TEST_SAVE ok")
        quit(0)
    else:
        for failure in _failures:
            printerr("  FAIL: " + failure)
        print("Проверок: %d, провалов: %d" % [_checks, _failures.size()])
        print("SAVE_ROUNDTRIP FAIL")
        print("TEST_SAVE FAIL")
        quit(1)


func _check(condition: bool, label: String) -> void:
    _checks += 1
    if condition:
        print("  ok  " + label)
    else:
        _failures.append(label)
        printerr("  FAIL " + label)


func _snapshot_a() -> Dictionary:
    return {
        "version": 1,
        "seed": 1337,
        "saved_at": "2026-12-25T10:00:00Z",
        "saved_at_unix": 1798192800.0,
        "kills": 0,
        "player": {"x": 1.25, "z": 14.5, "hp": 100},
        "wolf": {"state": "alive", "x": 2.5, "z": 2.0, "hp": 60},
        "camera_yaw": 0.25,
    }


func _snapshot_b() -> Dictionary:
    return {
        "version": 1,
        "seed": 1337,
        "saved_at": "2026-12-25T10:05:00Z",
        "saved_at_unix": 1798193100.0,
        "kills": 1,
        "player": {"x": 3.5, "z": 8.25, "hp": 82},
        "wolf": {"state": "dead", "x": 2.0, "z": 4.0, "hp": 0},
        "camera_yaw": -0.5,
    }


func _run() -> void:
    var first: Dictionary = _snapshot_a()
    var second: Dictionary = _snapshot_b()
    var norm_first: Dictionary = SaveSystem.migrate(first)["data"]
    var norm_second: Dictionary = SaveSystem.migrate(second)["data"]
    _check(SaveSystem.migrate(first)["ok"], "валидный снимок A проходит migrate")
    _check(SaveSystem.migrate(second)["ok"], "валидный снимок B проходит migrate")

    # --- Отсутствие файла ---
    var path: String = "user://test_saves/roundtrip.json"
    var missing: Dictionary = SaveSystem.load_file(path)
    _check(not missing["ok"] and missing["status"] == "missing", "отсутствующий файл → missing")
    _check(not missing["used_backup"], "missing: used_backup = false")
    _check(not SaveSystem.load_freshest([path])["ok"], "load_freshest без файлов → отказ")

    # --- Первая запись ---
    var write_one: Dictionary = SaveSystem.save_atomic(path, first)
    _check(write_one["ok"], "первая атомарная запись")
    _check(FileAccess.file_exists(path), "primary создан")
    _check(not FileAccess.file_exists(path + ".bak"), "после первой записи .bak нет")
    _check(not FileAccess.file_exists(path + ".tmp"), "временный .tmp не остался")
    var loaded_one: Dictionary = SaveSystem.load_file(path)
    _check(loaded_one["ok"] and not loaded_one["used_backup"] and loaded_one["source"] == "primary", "round-trip: прочитан primary")
    _check(loaded_one["data"] == norm_first, "round-trip: данные совпадают с нормализованным снимком A")
    _check(typeof(loaded_one["data"]["version"]) == TYPE_INT and loaded_one["data"]["version"] == 1, "версия после загрузки — int 1")
    _check(typeof(loaded_one["data"]["player"]["hp"]) == TYPE_INT, "hp после загрузки — int")
    _check(typeof(loaded_one["data"]["seed"]) == TYPE_INT, "seed после загрузки — int")
    _check(SaveSystem.is_plain_data(loaded_one["data"]), "загруженные данные состоят из простых типов")
    _assert_plain_types(loaded_one["data"], "data")
    var raw_one: String = FileAccess.get_file_as_string(path)
    _check(raw_one.length() > 20 and not raw_one.contains("Object(") and not raw_one.contains("store_var") and not raw_one.contains("resource_name"), "в JSON нет объектов/ресурсов/store_var")

    # --- JSON-числа приходят float, migrate нормализует version к int ---
    var parsed: Variant = JSON.parse_string(JSON.stringify(first))
    _check(parsed is Dictionary and typeof(parsed["version"]) == TYPE_FLOAT, "JSON.parse_string даёт version как float")
    var migrated: Dictionary = SaveSystem.migrate(parsed)
    _check(migrated["ok"] and typeof(migrated["data"]["version"]) == TYPE_INT and migrated["data"]["version"] == 1, "migrate нормализует version к int")
    _check(migrated["data"] == norm_first, "migrate(JSON) даёт тот же нормализованный снимок")

    # --- Вторая запись создаёт .bak ---
    var write_two: Dictionary = SaveSystem.save_atomic(path, second)
    _check(write_two["ok"], "вторая атомарная запись")
    _check(FileAccess.file_exists(path + ".bak"), "вторая запись создала .bak")
    _check(not FileAccess.file_exists(path + ".tmp"), ".tmp не остался после второй записи")
    var loaded_two: Dictionary = SaveSystem.load_file(path)
    _check(loaded_two["ok"] and loaded_two["data"] == norm_second, "primary содержит снимок B")
    var loaded_bak: Dictionary = SaveSystem.load_file(path + ".bak")
    _check(loaded_bak["ok"] and loaded_bak["data"] == norm_first, ".bak содержит прежний снимок A")

    # --- Повреждённый primary читает .bak ---
    TestSupport.write_text(path, "{\"version\": 1, \"player\": {")
    var after_corrupt: Dictionary = SaveSystem.load_file(path)
    _check(after_corrupt["ok"] and after_corrupt["used_backup"] and after_corrupt["source"] == "backup", "повреждённый primary → загружен .bak")
    _check(after_corrupt["data"] == norm_first, "из .bak пришёл валидный прежний снимок A (B был в повреждённом primary)")

    # --- Невалидный primary (JSON валиден, hp вне диапазона) читает .bak ---
    var invalid_primary: Dictionary = second.duplicate(true)
    invalid_primary["player"]["hp"] = 999
    TestSupport.write_text(path, JSON.stringify(invalid_primary))
    var after_invalid: Dictionary = SaveSystem.load_file(path)
    _check(after_invalid["ok"] and after_invalid["used_backup"], "невалидный primary (hp 999) → загружен .bak")
    _check(after_invalid["data"] == norm_first, "после невалидного primary данные из .bak (снимок A)")
    _check(not after_invalid["data"].has("player") or int(after_invalid["data"]["player"]["hp"]) == 100, "невалидный hp 999 не попал в игру")

    # --- Более новая версия primary: отказ без подмены .bak ---
    var newer_primary: Dictionary = second.duplicate(true)
    newer_primary["version"] = 2
    newer_primary["future_field"] = "не должно читаться"
    TestSupport.write_text(path, JSON.stringify(newer_primary))
    _check(FileAccess.file_exists(path + ".bak"), "валидный .bak существует перед проверкой новой версии")
    var after_newer: Dictionary = SaveSystem.load_file(path)
    _check(not after_newer["ok"] and after_newer["status"] == "newer_version", "primary версии 2 отвергнут (newer_version)")
    _check(not after_newer["used_backup"] and after_newer["data"].is_empty(), "новая версия не подменилась старым .bak")
    var freshest_newer: Dictionary = SaveSystem.load_freshest([path])
    _check(not freshest_newer["ok"] and freshest_newer["status"] == "newer_version", "load_freshest тоже отказывает при новой версии")

    # --- Новая версия в .bak не подставляется вместо сломанного primary ---
    var path2: String = "user://test_saves/newer_backup.json"
    _check(SaveSystem.save_atomic(path2, first)["ok"], "подготовка path2: запись A")
    _check(SaveSystem.save_atomic(path2, second)["ok"], "подготовка path2: запись B (A → .bak)")
    var newer_backup: Dictionary = first.duplicate(true)
    newer_backup["version"] = 2
    TestSupport.write_text(path2 + ".bak", JSON.stringify(newer_backup))
    TestSupport.write_text(path2, "{broken")
    var newer_bak_result: Dictionary = SaveSystem.load_file(path2)
    _check(not newer_bak_result["ok"] and newer_bak_result["status"] == "newer_version" and not newer_bak_result["used_backup"], "новая .bak отвергнута и не загружена молча")

    # --- Primary отсутствует, есть только .bak (сбой между переименованиями) ---
    var path3: String = "user://test_saves/only_backup.json"
    TestSupport.write_text(path3 + ".bak", JSON.stringify(second))
    var only_backup: Dictionary = SaveSystem.load_file(path3)
    _check(only_backup["ok"] and only_backup["used_backup"] and only_backup["data"] == norm_second, "primary отсутствует → валидный .bak загружен")
    _check(not FileAccess.file_exists(path3), "тест не создавал primary для only_backup")

    # --- Выбор самого свежего слота ---
    var fresh_a: String = "user://test_saves/fresh_a.json"
    var fresh_b: String = "user://test_saves/fresh_b.json"
    _check(SaveSystem.save_atomic(fresh_a, first)["ok"], "подготовка fresh_a")
    _check(SaveSystem.save_atomic(fresh_b, second)["ok"], "подготовка fresh_b")
    var freshest: Dictionary = SaveSystem.load_freshest([fresh_a, fresh_b])
    _check(freshest["ok"] and freshest["path"] == fresh_b and int(freshest["data"]["kills"]) == 1, "load_freshest выбирает самый свежий валидный слот")
    var freshest_reversed: Dictionary = SaveSystem.load_freshest([fresh_b, fresh_a])
    _check(freshest_reversed["ok"] and freshest_reversed["path"] == fresh_b, "порядок аргументов не мешает выбрать свежий слот")
    var freshest_missing: Dictionary = SaveSystem.load_freshest(["user://test_saves/no_a.json", "user://test_saves/no_b.json"])
    _check(not freshest_missing["ok"] and freshest_missing["status"] == "missing", "load_freshest без файлов → missing")

    # --- Версия/миграция ---
    _check(typeof(SaveSystem.migrate(first)["data"]["version"]) == TYPE_INT, "migrate: version — int")
    _check(SaveSystem.migrate(first)["data"]["version"] == SaveSystem.SAVE_VERSION, "migrate: версия равна SAVE_VERSION")
    _check(not SaveSystem.migrate({"version": 1})["ok"], "migrate: неполный снимок отвергнут")
    _check(not SaveSystem.migrate(null)["ok"], "migrate: null отвергнут")
    _check(not SaveSystem.migrate([])["ok"], "migrate: массив вместо объекта отвергнут")

    var bad_cases: Array = []
    var bad: Dictionary = first.duplicate(true); bad["player"]["hp"] = 0; bad_cases.append(["hp 0", bad])
    bad = first.duplicate(true); bad["player"]["hp"] = 101; bad_cases.append(["hp 101", bad])
    bad = first.duplicate(true); bad["wolf"]["hp"] = 0; bad_cases.append(["живой волк с hp 0", bad])
    bad = first.duplicate(true); bad["wolf"]["state"] = "dead"; bad_cases.append(["мёртвый волк с hp 60", bad])
    bad = first.duplicate(true); bad["wolf"]["state"] = "sleeping"; bad_cases.append(["неизвестное состояние волка", bad])
    bad = first.duplicate(true); bad["player"]["x"] = 999.0; bad_cases.append(["x вне мира", bad])
    bad = first.duplicate(true); bad["wolf"]["z"] = -33.0; bad_cases.append(["z вне мира", bad])
    bad = first.duplicate(true); bad["camera_yaw"] = 99.0; bad_cases.append(["yaw вне диапазона", bad])
    bad = first.duplicate(true); bad["saved_at_unix"] = NAN; bad_cases.append(["saved_at_unix NAN", bad])
    bad = first.duplicate(true); bad["saved_at_unix"] = INF; bad_cases.append(["saved_at_unix INF", bad])
    bad = first.duplicate(true); bad["seed"] = 1.5; bad_cases.append(["seed не целое", bad])
    bad = first.duplicate(true); bad["kills"] = -1; bad_cases.append(["kills отрицательный", bad])
    bad = first.duplicate(true); bad["version"] = 1.5; bad_cases.append(["version 1.5", bad])
    bad = first.duplicate(true); bad["version"] = 0; bad_cases.append(["version 0", bad])
    bad = first.duplicate(true); bad.erase("saved_at"); bad_cases.append(["нет saved_at", bad])
    bad = first.duplicate(true); bad.erase("version"); bad_cases.append(["нет version", bad])
    bad = first.duplicate(true); bad["player"].erase("hp"); bad_cases.append(["нет player.hp", bad])
    bad = first.duplicate(true); bad["player"]["z"] = "abc"; bad_cases.append(["player.z строка", bad])
    bad = first.duplicate(true); bad["player"]["x"] = NAN; bad_cases.append(["player.x NAN", bad])
    bad = first.duplicate(true); bad["version"] = "1"; bad_cases.append(["version строка", bad])
    for entry in bad_cases:
        var result: Dictionary = SaveSystem.migrate(entry[1])
        _check(not result["ok"] and result["status"] == "invalid", "валидация отвергает: " + String(entry[0]))

    # --- save_atomic не пишет невалидное и сообщает об ошибках ---
    var invalid_path: String = "user://test_saves/invalid_write.json"
    var bad_snapshot: Dictionary = first.duplicate(true)
    bad_snapshot["player"]["hp"] = 101
    var refused_write: Dictionary = SaveSystem.save_atomic(invalid_path, bad_snapshot)
    _check(not refused_write["ok"] and String(refused_write.get("message", "")).length() > 0, "save_atomic отвергает невалидный снимок с сообщением")
    _check(not FileAccess.file_exists(invalid_path) and not FileAccess.file_exists(invalid_path + ".tmp"), "невалидная запись не создала файлов")

    var blocker: String = "user://test_saves/blocker"
    _check(TestSupport.write_text(blocker, "not a directory"), "подготовка файла-блокера каталога")
    var blocked_write: Dictionary = SaveSystem.save_atomic("user://test_saves/blocker/save.json", first)
    _check(not blocked_write["ok"], "save_atomic возвращает ok=false при недоступном каталоге")
    _check(String(blocked_write.get("message", "")).length() > 0, "save_atomic сообщает текст ошибки записи")
    _check(not FileAccess.file_exists("user://test_saves/blocker/save.json"), "файл в заблокированном каталоге не создан")

    # --- Явно битый JSON: повреждение primary не роняет загрузчик ---
    var bad_json_path: String = "user://test_saves/bad_json.json"
    TestSupport.write_text(bad_json_path, "{\"version\": 1, \"seed\": ")
    var bad_json_result: Dictionary = SaveSystem.load_file(bad_json_path)
    _check(not bad_json_result["ok"] and bad_json_result["status"] == "invalid", "битый JSON без .bak → invalid, без падения")
    _check(not SaveSystem.load_file("user://test_saves/empty.json")["ok"], "отсутствующий empty.json → отказ")


func _assert_plain_types(value: Variant, path: String) -> void:
    var value_type: int = typeof(value)
    if value_type == TYPE_DICTIONARY:
        var dictionary: Dictionary = value
        for key in dictionary.keys():
            _check(typeof(key) == TYPE_STRING, path + ": ключ — строка")
            _assert_plain_types(dictionary[key], path + "." + str(key))
    elif value_type == TYPE_ARRAY:
        var array_value: Array = value
        for index in range(array_value.size()):
            _assert_plain_types(array_value[index], path + "[%d]" % index)
    else:
        _check(value_type == TYPE_STRING or value_type == TYPE_INT or value_type == TYPE_FLOAT or value_type == TYPE_BOOL or value_type == TYPE_NIL, path + ": простой тип")
