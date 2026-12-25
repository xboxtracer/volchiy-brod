extends SceneTree
## Визуальный плейтест настоящей сцены в окне 1280×720 (не headless).
## Управляет игрой теми же действиями ввода, что и игрок, и сохраняет кадры
## в res://.tmp/playtest/. Пользовательские слоты не читает и не пишет:
## используются только user://test_saves/playtest_*.json с уборкой в конце.
##
## Запуск из корня worktree:
##   godot --path godot --script res://tests/playtest_visual.gd

const TestSupport = preload("res://tests/test_support.gd")
const Balance = preload("res://scripts/balance.gd")

const OUT_DIR: String = "res://.tmp/playtest"
const FRAME_LIMIT: int = 1800

var _game = null
var _checks: int = 0
var _failures: Array = []


func _initialize() -> void:
    _run.call_deferred()


func _check(condition: bool, label: String) -> void:
    _checks += 1
    if condition:
        print("  ok  " + label)
    else:
        _failures.append(label)
        printerr("  FAIL " + label)


func _shot(file_name: String) -> void:
    await RenderingServer.frame_post_draw
    var image: Image = root.get_texture().get_image()
    var path: String = ProjectSettings.globalize_path(OUT_DIR.path_join(file_name))
    var err: int = image.save_png(path)
    print("  SHOT %s %dx%d err=%d" % [path, image.get_width(), image.get_height(), err])
    _check(err == OK and image.get_width() == 1280 and image.get_height() == 720, "кадр " + file_name + " — PNG 1280×720")


func _send_action(action: String) -> void:
    for pressed in [true, false]:
        var event: InputEventAction = InputEventAction.new()
        event.action = action
        event.pressed = pressed
        Input.parse_input_event(event)
        await process_frame


func _send_pause() -> void:
    # HUD реагирует на событие действия, как и на настоящий Esc.
    var event: InputEventAction = InputEventAction.new()
    event.action = "pause"
    event.pressed = true
    Input.parse_input_event(event)
    await process_frame
    await process_frame


func _aim_camera_at_wolf() -> void:
    var dx: float = _game.wolf.global_position.x - _game.player.global_position.x
    var dz: float = _game.wolf.global_position.z - _game.player.global_position.z
    var wanted_yaw: float = atan2(-dx, -dz)
    var delta_yaw: float = wrapf(wanted_yaw - float(_game.camera_rig.get_yaw()), -PI, PI)
    if absf(delta_yaw) > 0.005:
        var previous_mode: int = Input.mouse_mode
        Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
        var motion: InputEventMouseMotion = InputEventMouseMotion.new()
        motion.relative = Vector2(-delta_yaw / float(_game.camera_rig.LOOK_SENS_X), 0.0)
        Input.parse_input_event(motion)
        await process_frame
        Input.mouse_mode = previous_mode


func _flat_distance() -> float:
    var a: Vector3 = _game.player.global_position
    var b: Vector3 = _game.wolf.global_position
    return Vector2(b.x - a.x, b.z - a.z).length()


func _close_to_attack_range() -> void:
    Input.action_press("move_forward")
    for i in range(FRAME_LIMIT):
        await _aim_camera_at_wolf()
        if _flat_distance() <= 2.15 or bool(_game.wolf.dead) or bool(_game.player.dead):
            break
        await process_frame
    Input.action_release("move_forward")
    await process_frame


func _attack_and_wait(previous_wolf_hp: int) -> bool:
    await _aim_camera_at_wolf()
    await _send_action("attack")
    for i in range(240):
        await process_frame
        if int(_game.wolf.hp) < previous_wolf_hp or bool(_game.wolf.dead) or bool(_game.player.dead):
            return true
    return false


func _finish() -> void:
    Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
    paused = false
    if _game != null and is_instance_valid(_game):
        _game.queue_free()
        _game = null
        for i in range(3):
            await process_frame
    TestSupport.clean_test_dir()
    if _failures.is_empty():
        print("PLAYTEST_CHECKS=%d" % _checks)
        print("PLAYTEST_VISUAL ok")
        quit(0)
    else:
        for failure in _failures:
            printerr("  FAIL: " + failure)
        print("PLAYTEST_CHECKS=%d FAILURES=%d" % [_checks, _failures.size()])
        print("PLAYTEST_VISUAL FAIL")
        quit(1)


func _run() -> void:
    TestSupport.clean_test_dir()
    TestSupport.ensure_test_dir()
    DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(OUT_DIR))
    root.size = Vector2i(1280, 720)
    DisplayServer.window_set_size(Vector2i(1280, 720))
    await process_frame

    var packed: PackedScene = load("res://scenes/main.tscn")
    _game = packed.instantiate()
    _game.save_path = TestSupport.TEST_DIR.path_join("playtest_slot.json")
    _game.autosave_path = TestSupport.TEST_DIR.path_join("playtest_auto.json")
    _game.settings_path = TestSupport.TEST_DIR.path_join("playtest_settings.cfg")
    _game.apply_display_settings = false  # плейтест сам выставляет окно 1280×720
    root.add_child(_game)
    # Не удерживаем системный указатель на время длинного сценария.
    Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
    for i in range(30):
        await process_frame

    _check(_game.player.model_source == "glb" and _game.wolf.model_source == "glb", "воин и волк — GLB (не заглушки)")
    _check(_flat_distance() > 8.0 and _flat_distance() < 20.0, "волк виден впереди на старте (%.1f м)" % _flat_distance())
    await _shot("01_start.png")

    # Реальный путь ввода мыши: относительное движение при захваченном указателе.
    var yaw_before: float = float(_game.camera_rig.get_yaw())
    Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
    var look_event: InputEventMouseMotion = InputEventMouseMotion.new()
    look_event.relative = Vector2(37.0, 0.0)
    Input.parse_input_event(look_event)
    await process_frame
    Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
    _check(absf(float(_game.camera_rig.get_yaw()) - yaw_before) > 0.01, "мышь поворачивает камеру")

    await _close_to_attack_range()
    _check(_flat_distance() <= 2.75, "герой подошёл на дистанцию удара: %.2f м" % _flat_distance())
    await _shot("02_combat.png")

    var hp0: int = int(_game.wolf.hp)
    _check(await _attack_and_wait(hp0), "первый удар дошёл до волка")
    var hp1: int = int(_game.wolf.hp)
    _check(hp1 == hp0 - Balance.warrior_damage(), "урон первого удара по формуле (%d → %d)" % [hp0, hp1])
    await _shot("03_after_first_hit.png")

    # Дожидаемся конца активной фазы/кулдауна и добиваем волка ещё двумя ударами.
    for expected_hp in [hp1 - Balance.warrior_damage(), 0]:
        for i in range(180):
            if float(_game.player.attack_cooldown) <= 0.0 and not bool(_game.player.attack_active):
                break
            await process_frame
        await _close_to_attack_range()
        var before: int = int(_game.wolf.hp)
        _check(await _attack_and_wait(before), "очередной удар дошёл (HP до: %d)" % before)
        _check(int(_game.wolf.hp) == expected_hp, "HP волка после удара = %d" % expected_hp)

    _check(bool(_game.is_victory()) and bool(_game.wolf.dead) and int(_game.kills) == 1, "победа: волк побеждён, kills=1")
    _check(FileAccess.file_exists(_game.autosave_path), "автосейв победы создан в отдельном слоте")
    await process_frame
    await _shot("04_victory.png")

    # R — новый поход, затем буквальный путь F5/F9 через действия ввода.
    await _send_action("restart")
    Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
    await process_frame
    _check(not bool(_game.is_game_over()) and not bool(_game.wolf.dead) and int(_game.wolf.hp) == Balance.WOLF_MAX_HP, "R начинает новый поход")
    var saved_pos: Vector3 = _game.player.global_position
    await _send_action("quick_save")
    _check(FileAccess.file_exists(_game.save_path), "F5 сохраняет ручной слот")
    Input.action_press("move_back")
    for i in range(18):
        await process_frame
    Input.action_release("move_back")
    await process_frame
    _check(_game.player.global_position.distance_to(saved_pos) > 0.02, "герой сдвинулся после сохранения")
    await _send_action("quick_load")
    await process_frame
    _check(_game.player.global_position.distance_to(saved_pos) < 0.08, "F9 вернул позицию из свежего ручного слота")
    await _shot("05_after_load.png")

    # Esc открывает паузу с ползунками, повторный Esc возвращает игру.
    await _send_pause()
    _check(bool(_game.is_paused()) and paused, "Esc открывает паузу")
    _check(_game.hud.is_pause_menu_open(), "меню паузы видно")
    await process_frame
    await _shot("06_pause.png")
    await _send_pause()
    Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
    _check(not bool(_game.is_paused()) and not paused, "повторный Esc снимает паузу")

    await _finish()
