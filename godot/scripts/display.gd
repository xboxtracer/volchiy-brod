extends RefCounted
## Настройки отображения вертикального среза: полноэкранный режим и разрешение.
##
## Хранятся в user://settings.cfg (секция [video]) рядом с профилем качества и
## не попадают в слоты сохранения. Разрешение применяется явно: окно и viewport
## выставляются в выбранный размер, «молчаливого» масштабирования нет.
## В оконном режиме окно равно выбранному разрешению. В полноэкранном режиме окно
## занимает весь экран, а выбранное разрешение задаёт размер отрисовки
## (content_scale_size) — это реальное разрешение рендера, а не подмена окна.

const SETTINGS_SECTION: String = "video"
const FULLSCREEN_KEY: String = "fullscreen"
const RESOLUTION_KEY: String = "resolution"

const DEFAULT_RESOLUTION: Vector2i = Vector2i(1280, 720)
const MIN_WIDTH: int = 320
const MIN_HEIGHT: int = 180
const MAX_WIDTH: int = 7680
const MAX_HEIGHT: int = 4320

## Типовые разрешения 16:9 для выбора в паузе. Порядок — по возрастанию.
const RESOLUTIONS: Array = [
    Vector2i(1280, 720),
    Vector2i(1366, 768),
    Vector2i(1600, 900),
    Vector2i(1920, 1080),
    Vector2i(2560, 1440),
    Vector2i(3840, 2160),
]


## Разрешение попадает в допустимые границы по обеим осям.
static func is_allowed(size: Vector2i) -> bool:
    return size.x >= MIN_WIDTH and size.x <= MAX_WIDTH and size.y >= MIN_HEIGHT and size.y <= MAX_HEIGHT


static func label_of(size: Vector2i) -> String:
    return "%d × %d" % [size.x, size.y]


static func format_value(size: Vector2i) -> String:
    return "%dx%d" % [size.x, size.y]


## Разбор строки вида "1920x1080" (регистр «x»/«X» не важен, пробелы по краям
## допускаются). Возвращает Vector2i.ZERO, если строка не является допустимым
## разрешением.
static func parse_value(text: String) -> Vector2i:
    var cleaned: String = text.strip_edges()
    var separator: int = cleaned.find("x")
    if separator < 0:
        separator = cleaned.find("X")
    if separator <= 0 or separator >= cleaned.length() - 1:
        return Vector2i.ZERO
    var left: String = cleaned.substr(0, separator).strip_edges()
    var right: String = cleaned.substr(separator + 1).strip_edges()
    if left.length() > 4 or right.length() > 4:
        return Vector2i.ZERO
    if not left.is_valid_int() or not right.is_valid_int():
        return Vector2i.ZERO
    var size: Vector2i = Vector2i(left.to_int(), right.to_int())
    if not is_allowed(size):
        return Vector2i.ZERO
    return size


static func index_of(size: Vector2i) -> int:
    for i in range(RESOLUTIONS.size()):
        if RESOLUTIONS[i] == size:
            return i
    return -1


static func normalize_resolution(size: Vector2i) -> Vector2i:
    if is_allowed(size):
        return size
    return DEFAULT_RESOLUTION


## Разбор `--fullscreen`, `--windowed` и `--resolution=WxH` (или `--resolution WxH`)
## из аргументов после `--`. Значения «не задано» — null. Ошибки — список строк.
static func parse_cli(args: PackedStringArray) -> Dictionary:
    var parsed: Dictionary = {
        "fullscreen": null,
        "resolution": null,
        "errors": [],
    }
    var i: int = 0
    while i < args.size():
        var arg: String = String(args[i])
        if arg == "--fullscreen":
            parsed["fullscreen"] = true
        elif arg == "--windowed":
            parsed["fullscreen"] = false
        elif arg.begins_with("--resolution="):
            _set_resolution(parsed, _value_after_equals(arg))
        elif arg == "--resolution" and i + 1 < args.size() and not String(args[i + 1]).begins_with("--"):
            i += 1
            _set_resolution(parsed, String(args[i]))
        i += 1
    return parsed


static func _set_resolution(parsed: Dictionary, text: String) -> void:
    var size: Vector2i = parse_value(text)
    if size == Vector2i.ZERO:
        parsed["errors"].append("--resolution: ожидается WxH в пределах %dx%d..%dx%d, получено '%s'" % [
            MIN_WIDTH, MIN_HEIGHT, MAX_WIDTH, MAX_HEIGHT, text,
        ])
        return
    parsed["resolution"] = size


static func _value_after_equals(arg: String) -> String:
    var equals_index: int = arg.find("=")
    if equals_index < 0:
        return ""
    return arg.substr(equals_index + 1)


## Прочитать выбор игрока из отдельного файла настроек (не из слотов сохранения).
static func load_settings(path_text: String) -> Dictionary:
    var result: Dictionary = {
        "fullscreen": false,
        "resolution": DEFAULT_RESOLUTION,
    }
    var config: ConfigFile = ConfigFile.new()
    if config.load(path_text) != OK:
        return result
    var fullscreen: Variant = config.get_value(SETTINGS_SECTION, FULLSCREEN_KEY, false)
    if typeof(fullscreen) == TYPE_BOOL:
        result["fullscreen"] = bool(fullscreen)
    var raw: String = String(config.get_value(SETTINGS_SECTION, RESOLUTION_KEY, ""))
    var size: Vector2i = parse_value(raw)
    if size != Vector2i.ZERO:
        result["resolution"] = size
    return result


## Сохранить выбор игрока, не трогая остальные ключи файла (например, качество).
static func save_settings(path_text: String, fullscreen: bool, resolution: Vector2i) -> bool:
    var config: ConfigFile = ConfigFile.new()
    config.load(path_text)
    config.set_value(SETTINGS_SECTION, FULLSCREEN_KEY, fullscreen)
    config.set_value(SETTINGS_SECTION, RESOLUTION_KEY, format_value(normalize_resolution(resolution)))
    return _write_config(config, path_text)


static func _write_config(config: ConfigFile, path_text: String) -> bool:
    var native_path: String = path_text
    if path_text.begins_with("user://") or path_text.begins_with("res://"):
        native_path = ProjectSettings.globalize_path(path_text)
    elif path_text.is_relative_path():
        native_path = ProjectSettings.globalize_path("user://").path_join(path_text)
    var dir_path: String = native_path.get_base_dir()
    if dir_path != "" and not DirAccess.dir_exists_absolute(dir_path):
        var dir_err: int = DirAccess.make_dir_recursive_absolute(dir_path)
        if dir_err != OK:
            return false
    return config.save(native_path) == OK


## Применить режим и разрешение к окну. Возвращает фактические значения после
## применения для проверки: запрошенное и полученное разрешение, размер окна,
## размер отрисовки (viewport) и режим окна.
static func apply(window: Window, fullscreen: bool, resolution: Vector2i) -> Dictionary:
    var requested: Vector2i = normalize_resolution(resolution)
    window.content_scale_size = requested
    if fullscreen:
        window.mode = Window.MODE_FULLSCREEN
    else:
        window.mode = Window.MODE_WINDOWED
        window.size = requested
    return {
        "fullscreen": fullscreen,
        "requested": requested,
        "window_size": window.size,
        "content_scale_size": window.content_scale_size,
        "viewport_size": Vector2i(window.get_visible_rect().size),
        "mode": window.mode,
    }


## Список замечаний, если после apply фактические размеры не совпали с
## запрошенными. В оконном режиме окно обязано совпасть; viewport (размер
## отрисовки) обязан совпасть в обоих режимах.
static func verify(window: Window, fullscreen: bool, resolution: Vector2i) -> Array:
    var expected: Vector2i = normalize_resolution(resolution)
    var problems: Array = []
    var viewport_size: Vector2i = Vector2i(window.get_visible_rect().size)
    if viewport_size != expected:
        problems.append("viewport %s вместо %s" % [viewport_size, expected])
    if not fullscreen and window.size != expected:
        problems.append("окно %s вместо %s" % [window.size, expected])
    return problems
