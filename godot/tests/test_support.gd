extends RefCounted
## Общие помощники автотестов. Удаляет только user://test_saves.

const TEST_DIR: String = "user://test_saves"


static func clean_test_dir() -> void:
    var user_root: String = ProjectSettings.globalize_path("user://")
    var native_dir: String = ProjectSettings.globalize_path(TEST_DIR)
    if not native_dir.begins_with(user_root):
        push_error("clean_test_dir: путь вне user://")
        return
    if native_dir.get_file() != "test_saves":
        push_error("clean_test_dir: неожиданный каталог " + native_dir)
        return
    if DirAccess.dir_exists_absolute(native_dir):
        _remove_tree(native_dir)
        if DirAccess.dir_exists_absolute(native_dir):
            DirAccess.remove_absolute(native_dir)


static func ensure_test_dir() -> void:
    var native_dir: String = ProjectSettings.globalize_path(TEST_DIR)
    if not DirAccess.dir_exists_absolute(native_dir):
        var err: int = DirAccess.make_dir_recursive_absolute(native_dir)
        if err != OK:
            push_error("не удалось создать " + native_dir + ": " + error_string(err))


static func write_text(path: String, text: String) -> bool:
    var file: FileAccess = FileAccess.open(path, FileAccess.WRITE)
    if file == null:
        return false
    var stored: bool = file.store_string(text)
    file.close()
    return stored


static func _remove_tree(native_dir: String) -> void:
    var dir: DirAccess = DirAccess.open(native_dir)
    if dir == null:
        return
    dir.include_hidden = true
    dir.include_navigational = false
    dir.list_dir_begin()
    var entry: String = dir.get_next()
    while entry != "":
        var full: String = native_dir.path_join(entry)
        if dir.current_is_dir():
            _remove_tree(full)
        else:
            dir.remove(entry)
        entry = dir.get_next()
    dir.list_dir_end()
    DirAccess.remove_absolute(native_dir)
