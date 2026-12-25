extends RefCounted
## Runtime-гарантия действий ввода. Основная карта лежит в project.godot;
## помощник добавляет недостающее, если карта не загружена (чистый headless-запуск
## без редактора) или повреждена. Дублирования событий не создаёт.

const KEY_BINDINGS: Dictionary = {
    "move_forward": [KEY_W],
    "move_back": [KEY_S],
    "move_left": [KEY_A],
    "move_right": [KEY_D],
    "sprint": [KEY_SHIFT],
    "attack": [KEY_J],
    "quick_save": [KEY_F5],
    "quick_load": [KEY_F9],
    "restart": [KEY_R],
    "toggle_fps": [KEY_F3],
    "pause": [KEY_ESCAPE],
}


static func ensure() -> void:
    for action in KEY_BINDINGS.keys():
        _ensure_action(String(action))
        for keycode in KEY_BINDINGS[action]:
            _ensure_physical_key(String(action), int(keycode))
    _ensure_action("attack")
    _ensure_mouse_left("attack")


static func _ensure_action(action: String) -> void:
    if not InputMap.has_action(action):
        InputMap.add_action(action, 0.2)


static func _ensure_physical_key(action: String, keycode: int) -> void:
    for event in InputMap.action_get_events(action):
        if event is InputEventKey:
            var key_event: InputEventKey = event
            if key_event.physical_keycode == keycode or key_event.keycode == keycode:
                return
    var new_event: InputEventKey = InputEventKey.new()
    new_event.physical_keycode = keycode
    InputMap.action_add_event(action, new_event)


static func _ensure_mouse_left(action: String) -> void:
    for event in InputMap.action_get_events(action):
        if event is InputEventMouseButton:
            var mouse_event: InputEventMouseButton = event
            if mouse_event.button_index == MOUSE_BUTTON_LEFT:
                return
    var new_event: InputEventMouseButton = InputEventMouseButton.new()
    new_event.button_index = MOUSE_BUTTON_LEFT
    InputMap.action_add_event(action, new_event)
