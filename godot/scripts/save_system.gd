extends RefCounted
## Версионированные сохранения вертикального среза.
##
## Только простые данные JSON: никаких Node, Resource, store_var и var_to_str.
## Запись: temp → .bak → основной файл, с проверкой каждого шага.
## Чтение: primary → .bak только при повреждении/невалидности primary.
## Более новая версия отвергается, её .bak не подставляется.
##
## Публичные результаты:
##   validate()/migrate(): {ok, status, data, errors}
##   load_file()/load_freshest(): + {source, used_backup, path, message}
##   save_atomic(): {ok, error, message, errors}

const Balance = preload("res://scripts/balance.gd")
const WC = preload("res://scripts/world_constants.gd")

const SAVE_VERSION: int = 1
const MAX_SEED: int = 2147483647
const MAX_KILLS: int = 1000000
const SAVED_AT_MIN_LENGTH: int = 10
const SAVED_AT_MAX_LENGTH: int = 40
const MAX_SAVED_AT_UNIX: float = 4102444800.0
const POSITION_LIMIT: float = WC.HALF_EXTENT
const CAMERA_YAW_LIMIT: float = TAU
const WOLF_STATES: Array = ["alive", "dead"]


static func iso_from_unix(unix_seconds: float) -> String:
    return Time.get_datetime_string_from_unix_time(int(floor(unix_seconds)), true) + "Z"


static func _native_path(path: String) -> String:
    if path.begins_with("user://") or path.begins_with("res://"):
        return ProjectSettings.globalize_path(path)
    if path.is_relative_path():
        return ProjectSettings.globalize_path("user://").path_join(path)
    return path


static func _is_number(value: Variant) -> bool:
    return typeof(value) == TYPE_INT or typeof(value) == TYPE_FLOAT


static func _is_finite_number(value: Variant) -> bool:
    if typeof(value) == TYPE_INT:
        return true
    if typeof(value) == TYPE_FLOAT:
        return is_finite(value)
    return false


static func _is_integer_value(value: Variant) -> bool:
    if typeof(value) == TYPE_INT:
        return true
    if typeof(value) == TYPE_FLOAT:
        return is_finite(value) and float(value) == floor(float(value))
    return false


static func _read_int(d: Dictionary, key: String, lo: int, hi: int, errors: Array) -> int:
    if not d.has(key):
        errors.append("нет обязательного поля " + key)
        return 0
    var value: Variant = d[key]
    if not _is_integer_value(value):
        errors.append("%s: ожидается целое число" % key)
        return 0
    var as_float: float = float(value)
    if as_float < float(lo) or as_float > float(hi):
        errors.append("%s: значение вне диапазона %d..%d" % [key, lo, hi])
        return 0
    return int(value)


static func _read_float(d: Dictionary, key: String, lo: float, hi: float, errors: Array) -> float:
    if not d.has(key):
        errors.append("нет обязательного поля " + key)
        return 0.0
    var value: Variant = d[key]
    if not _is_finite_number(value):
        errors.append("%s: ожидается конечное число" % key)
        return 0.0
    var as_float: float = float(value)
    if as_float < lo or as_float > hi:
        errors.append("%s: значение вне диапазона %s..%s" % [key, str(lo), str(hi)])
        return 0.0
    return as_float


static func _read_string(d: Dictionary, key: String, min_length: int, max_length: int, errors: Array) -> String:
    if not d.has(key):
        errors.append("нет обязательного поля " + key)
        return ""
    var value: Variant = d[key]
    if typeof(value) != TYPE_STRING:
        errors.append("%s: ожидается строка" % key)
        return ""
    var text: String = value
    if text.length() < min_length or text.length() > max_length:
        errors.append("%s: недопустимая длина строки" % key)
        return ""
    return text


static func _read_dictionary(d: Dictionary, key: String, errors: Array) -> Dictionary:
    if not d.has(key):
        errors.append("нет обязательного поля " + key)
        return {}
    var value: Variant = d[key]
    if not (value is Dictionary):
        errors.append("%s: ожидается объект" % key)
        return {}
    return value


static func _invalid(errors: Array) -> Dictionary:
    return {"ok": false, "status": "invalid", "data": {}, "errors": errors}


static func _newer_failure(version: int) -> Dictionary:
    return {
        "ok": false,
        "status": "newer_version",
        "data": {},
        "errors": ["версия сохранения %d новее поддерживаемой %d" % [version, SAVE_VERSION]],
    }


static func _failure(status: String, message: String, errors: Array, path: String) -> Dictionary:
    return {
        "ok": false,
        "status": status,
        "data": {},
        "errors": errors,
        "source": "none",
        "used_backup": false,
        "path": path,
        "message": message,
    }


static func _loaded(data: Dictionary, source: String, used_backup: bool, path: String, message: String) -> Dictionary:
    return {
        "ok": true,
        "status": "ok",
        "data": data,
        "errors": [],
        "source": source,
        "used_backup": used_backup,
        "path": path,
        "message": message,
    }


## Проверка и нормализация текущей версии. JSON-числа приходят как float,
## поэтому целые поля после проверки приводятся к int.
static func validate(data: Variant) -> Dictionary:
    if not (data is Dictionary):
        return _invalid(["корень сохранения должен быть объектом"])
    var d: Dictionary = data
    if not d.has("version"):
        return _invalid(["нет обязательного поля version"])
    var raw_version: Variant = d["version"]
    if not _is_integer_value(raw_version):
        return _invalid(["version: ожидается целое число"])
    var version: int = int(raw_version)
    if version > SAVE_VERSION:
        return _newer_failure(version)
    if version < 1:
        return _invalid(["version: неизвестная версия %d" % version])
    if version < SAVE_VERSION:
        return _invalid(["version: требуется миграция с версии %d" % version])

    var errors: Array = []

    var seed_value: int = _read_int(d, "seed", 0, MAX_SEED, errors)
    var kills: int = _read_int(d, "kills", 0, MAX_KILLS, errors)
    var saved_at: String = _read_string(d, "saved_at", SAVED_AT_MIN_LENGTH, SAVED_AT_MAX_LENGTH, errors)
    var saved_at_unix: float = _read_float(d, "saved_at_unix", 1.0, MAX_SAVED_AT_UNIX, errors)
    var camera_yaw: float = _read_float(d, "camera_yaw", -CAMERA_YAW_LIMIT, CAMERA_YAW_LIMIT, errors)

    var player: Dictionary = _read_dictionary(d, "player", errors)
    var player_x: float = _read_float(player, "x", -POSITION_LIMIT, POSITION_LIMIT, errors)
    var player_z: float = _read_float(player, "z", -POSITION_LIMIT, POSITION_LIMIT, errors)
    var player_hp: int = _read_int(player, "hp", 1, Balance.WARRIOR_MAX_HP, errors)

    var wolf: Dictionary = _read_dictionary(d, "wolf", errors)
    var wolf_state: String = _read_string(wolf, "state", 1, 16, errors)
    var wolf_x: float = _read_float(wolf, "x", -POSITION_LIMIT, POSITION_LIMIT, errors)
    var wolf_z: float = _read_float(wolf, "z", -POSITION_LIMIT, POSITION_LIMIT, errors)
    var wolf_hp: int = _read_int(wolf, "hp", 0, Balance.WOLF_MAX_HP, errors)

    if wolf_state != "" and not WOLF_STATES.has(wolf_state):
        errors.append("wolf.state: допустимо только alive или dead")
    elif wolf_state == "dead" and wolf_hp != 0:
        errors.append("wolf.hp: у поверженного волка должно быть 0")
    elif wolf_state == "alive" and wolf_hp < 1:
        errors.append("wolf.hp: живой волк должен иметь здоровье не меньше 1")

    if not errors.is_empty():
        return _invalid(errors)

    var normalized: Dictionary = {
        "version": SAVE_VERSION,
        "seed": seed_value,
        "saved_at": saved_at,
        "saved_at_unix": saved_at_unix,
        "kills": kills,
        "player": {"x": player_x, "z": player_z, "hp": player_hp},
        "wolf": {"state": wolf_state, "x": wolf_x, "z": wolf_z, "hp": wolf_hp},
        "camera_yaw": wrapf(camera_yaw, -PI, PI),
    }
    return {"ok": true, "status": "ok", "data": normalized, "errors": []}


## Пошаговая миграция. Сейчас существует только версия 1, поэтому шагов нет;
## каркас оставлен, чтобы следующие версии добавляли чистые функции шагов.
static func migrate(data: Variant) -> Dictionary:
    if not (data is Dictionary):
        return _invalid(["корень сохранения должен быть объектом"])
    var d: Dictionary = data
    if not d.has("version"):
        return _invalid(["нет обязательного поля version"])
    var raw_version: Variant = d["version"]
    if not _is_integer_value(raw_version):
        return _invalid(["version: ожидается целое число"])
    var version: int = int(raw_version)
    if version > SAVE_VERSION:
        return _newer_failure(version)
    if version < 1:
        return _invalid(["version: неизвестная версия %d" % version])
    var current: Dictionary = d.duplicate(true)
    while version < SAVE_VERSION:
        var step: Variant = _migrate_step(version, current)
        if not (step is Dictionary):
            return _invalid(["не удалось выполнить миграцию %d→%d" % [version, version + 1]])
        current = step
        version += 1
        current["version"] = version
    return validate(current)


static func _migrate_step(_from_version: int, _data: Dictionary) -> Variant:
    # Следующий шаг: _from_version == 1 → вернуть словарь схемы v2 (или null).
    return null


## Рекурсивная проверка «только простые данные» (для тестов и самоконтроля).
static func is_plain_data(value: Variant) -> bool:
    match typeof(value):
        TYPE_DICTIONARY:
            var d: Dictionary = value
            for key in d.keys():
                if typeof(key) != TYPE_STRING:
                    return false
                if not is_plain_data(d[key]):
                    return false
            return true
        TYPE_ARRAY:
            var arr: Array = value
            for item in arr:
                if not is_plain_data(item):
                    return false
            return true
        TYPE_STRING, TYPE_INT, TYPE_FLOAT, TYPE_BOOL, TYPE_NIL:
            return true
        _:
            return false


static func _read_and_migrate(native_path: String) -> Dictionary:
    if not FileAccess.file_exists(native_path):
        return _invalid(["файл не найден"])
    var file: FileAccess = FileAccess.open(native_path, FileAccess.READ)
    if file == null:
        return _invalid(["не удалось открыть файл: " + error_string(FileAccess.get_open_error())])
    var text: String = file.get_as_text()
    file.close()
    if text.strip_edges().is_empty():
        return _invalid(["файл пуст"])
    var json: JSON = JSON.new()
    var parse_error: int = json.parse(text)
    if parse_error != OK:
        return _invalid(["JSON: %s (строка %d)" % [json.get_error_message(), json.get_error_line()]])
    return migrate(json.data)


## Загрузка по конкретному пути. Более новая версия primary — отказ без .bak.
static func load_file(path: String, allow_backup: bool = true) -> Dictionary:
    var native: String = _native_path(path)
    var backup: String = native + ".bak"
    var primary_exists: bool = FileAccess.file_exists(native)
    var backup_exists: bool = allow_backup and FileAccess.file_exists(backup)
    var primary_failure: Dictionary = {}

    if primary_exists:
        var primary_result: Dictionary = _read_and_migrate(native)
        if primary_result.get("ok", false):
            return _loaded(primary_result["data"], "primary", false, path, "")
        if primary_result.get("status", "") == "newer_version":
            return _failure(
                "newer_version",
                "Сохранение создано более новой версией игры; старый .bak не используется.",
                primary_result.get("errors", []),
                path
            )
        primary_failure = primary_result

    if backup_exists:
        var backup_result: Dictionary = _read_and_migrate(backup)
        if backup_result.get("ok", false):
            var message: String = "Основной файл сохранения отсутствует — загружена резервная копия .bak."
            if primary_exists:
                message = "Основной файл сохранения повреждён — загружена резервная копия .bak."
            return _loaded(backup_result["data"], "backup", true, path, message)
        if backup_result.get("status", "") == "newer_version":
            return _failure(
                "newer_version",
                "Резервная копия создана более новой версией игры и не загружается.",
                backup_result.get("errors", []),
                path
            )
        if not primary_exists:
            primary_failure = backup_result
        elif primary_failure.is_empty():
            primary_failure = backup_result

    if not primary_exists and not backup_exists:
        return _failure("missing", "Файл сохранения не найден.", [], path)
    if primary_failure.is_empty():
        primary_failure = _invalid(["файл не удалось прочитать"])
    return _failure(
        "invalid",
        "Сохранение повреждено или не прошло проверку; резервная копия не найдена или тоже повреждена.",
        primary_failure.get("errors", []),
        path
    )


## Загрузка самого свежего валидного слота из списка путей.
## Если хотя бы один слот создан более новой версией — общий отказ,
## чтобы не откатиться молча на более старое состояние.
static func load_freshest(paths: Array) -> Dictionary:
    var best: Dictionary = {}
    var fallback: Dictionary = {}
    for path_value in paths:
        var path_text: String = String(path_value)
        var result: Dictionary = load_file(path_text, true)
        if result.get("ok", false):
            if best.is_empty() or float(result["data"]["saved_at_unix"]) > float(best["data"]["saved_at_unix"]):
                best = result
        elif result.get("status", "") == "newer_version":
            return result
        elif fallback.is_empty() or (fallback.get("status", "") == "missing" and result.get("status", "") == "invalid"):
            fallback = result
    if not best.is_empty():
        return best
    if not fallback.is_empty():
        return fallback
    return _failure("missing", "Файлы сохранений не найдены.", [], "")


static func _write_failure(error_code: int, message: String) -> Dictionary:
    return {"ok": false, "error": error_code, "message": message, "errors": [message]}


## Атомарная запись: .tmp → (старый primary → .bak) → primary.
## Каждый шаг проверяется; при сбое возвращается {ok:false, error, message}.
static func save_atomic(path: String, data: Dictionary) -> Dictionary:
    var checked: Dictionary = migrate(data)
    if not checked.get("ok", false):
        var check_errors: Array = checked.get("errors", [])
        var detail: String = "Данные не прошли проверку."
        for item in check_errors:
            detail += " " + str(item)
        return _write_failure(ERR_INVALID_DATA, detail)

    if path.strip_edges().is_empty():
        return _write_failure(ERR_INVALID_PARAMETER, "Путь сохранения пуст.")

    var native: String = _native_path(path)
    var dir_path: String = native.get_base_dir()
    if dir_path != "" and not DirAccess.dir_exists_absolute(dir_path):
        var dir_error: int = DirAccess.make_dir_recursive_absolute(dir_path)
        if dir_error != OK:
            return _write_failure(dir_error, "Не удалось создать каталог сохранений: " + error_string(dir_error))

    var json_text: String = JSON.stringify(checked["data"], "  ") + "\n"
    var tmp_path: String = native + ".tmp"
    var bak_path: String = native + ".bak"

    # 1. Временный файл.
    var file: FileAccess = FileAccess.open(tmp_path, FileAccess.WRITE)
    if file == null:
        var open_error: int = FileAccess.get_open_error()
        return _write_failure(open_error, "Не удалось открыть временный файл: " + error_string(open_error))
    var stored: bool = file.store_string(json_text)
    file.flush()
    file.close()
    if not stored:
        DirAccess.remove_absolute(tmp_path)
        return _write_failure(ERR_FILE_CANT_WRITE, "Не удалось записать временный файл сохранения.")

    # 2. Контрольное чтение временного файла до любых переименований.
    var readback: Dictionary = _read_and_migrate(tmp_path)
    if not readback.get("ok", false):
        DirAccess.remove_absolute(tmp_path)
        return _write_failure(ERR_FILE_CANT_WRITE, "Временный файл не прошёл контрольное чтение.")

    # 3. Старый основной файл — в .bak (предыдущая резервная копия заменяется).
    if FileAccess.file_exists(native):
        if FileAccess.file_exists(bak_path):
            var remove_bak_error: int = DirAccess.remove_absolute(bak_path)
            if remove_bak_error != OK:
                DirAccess.remove_absolute(tmp_path)
                return _write_failure(remove_bak_error, "Не удалось обновить резервную копию: " + error_string(remove_bak_error))
        var to_bak_error: int = DirAccess.rename_absolute(native, bak_path)
        if to_bak_error != OK:
            DirAccess.remove_absolute(tmp_path)
            return _write_failure(to_bak_error, "Не удалось сохранить резервную копию: " + error_string(to_bak_error))

    # 4. Временный файл — на место основного.
    var to_primary_error: int = DirAccess.rename_absolute(tmp_path, native)
    if to_primary_error != OK:
        # Пытаемся вернуть прежний основной файл из .bak; если не вышло,
        # загрузчик всё равно найдёт .bak как резервную копию.
        if not FileAccess.file_exists(native) and FileAccess.file_exists(bak_path):
            DirAccess.rename_absolute(bak_path, native)
        DirAccess.remove_absolute(tmp_path)
        return _write_failure(to_primary_error, "Не удалось заменить файл сохранения: " + error_string(to_primary_error))

    return {"ok": true, "error": OK, "message": "Сохранение записано.", "errors": []}
