extends RefCounted
## Игровые предпочтения вне слотов сохранения: автосохранение.
##
## Хранится в общем user://settings.cfg (секция [game]) рядом с профилем качества
## и режимом отображения. Автосохранение пишет только отдельный слот автосейва и
## никогда не трогает ручной слот; выключение полностью запрещает запись.

const SECTION: String = "game"
const AUTOSAVE_KEY: String = "autosave"
const DEFAULT_AUTOSAVE: bool = true


## Прочитать предпочтения. Отсутствующий или повреждённый файл даёт значения по
## умолчанию (автосохранение включено), как в исходном срезе.
static func load_settings(path_text: String) -> Dictionary:
    var result: Dictionary = {"autosave": DEFAULT_AUTOSAVE}
    var config: ConfigFile = ConfigFile.new()
    if config.load(path_text) != OK:
        return result
    var raw: Variant = config.get_value(SECTION, AUTOSAVE_KEY, DEFAULT_AUTOSAVE)
    if typeof(raw) == TYPE_BOOL:
        result["autosave"] = bool(raw)
    return result


## Сохранить предпочтения, не трогая чужие секции и ключи (качество, отображение).
static func save_settings(path_text: String, autosave: bool) -> bool:
    var config: ConfigFile = ConfigFile.new()
    config.load(path_text)
    config.set_value(SECTION, AUTOSAVE_KEY, autosave)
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
