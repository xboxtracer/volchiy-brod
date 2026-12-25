extends SceneTree
## Парные кадры участка Medium / High с неизменными камерой и разрешением.

const TestSupport = preload("res://tests/test_support.gd")

func _initialize() -> void:
    _run.call_deferred()

func _run() -> void:
    var size := Vector2i(1920, 1080)
    root.size = size
    DisplayServer.window_set_size(size)
    await process_frame
    TestSupport.clean_test_dir()
    TestSupport.ensure_test_dir()
    var game = load("res://scenes/main.tscn").instantiate()
    game.save_path = TestSupport.TEST_DIR.path_join("detail-pair-slot.json")
    game.autosave_path = TestSupport.TEST_DIR.path_join("detail-pair-auto.json")
    game.settings_path = TestSupport.TEST_DIR.path_join("detail-pair-settings.cfg")
    # Кадры задают размер окна сами (1920×1080) — автоприменение настроек не нужно.
    game.apply_display_settings = false
    root.add_child(game)
    Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
    game.player.reset_state(100)
    game.wolf.reset_state(game.get_wolf_start_xz().x, game.get_wolf_start_xz().y, 60, true)
    game.camera_rig.reset_view()
    game.camera_rig.enabled = false
    game.set_process(false)
    game.player.set_process(false)
    game.player.set_physics_process(false)
    game.wolf.set_process(false)
    game.wolf.set_physics_process(false)
    for i in range(12): await process_frame
    await RenderingServer.frame_post_draw
    _save("detail-medium.png")
    var high_set: bool = game.set_quality("high", false)
    if not high_set:
        push_error("Не удалось включить High")
        quit(1)
        return
    game.player.reset_state(100)
    game.wolf.reset_state(game.get_wolf_start_xz().x, game.get_wolf_start_xz().y, 60, true)
    game.camera_rig.reset_view()
    for i in range(12): await process_frame
    await RenderingServer.frame_post_draw
    _save("detail-high.png")
    print("DETAIL_PAIR_OK 1920x1080")
    game.queue_free()
    await process_frame
    TestSupport.clean_test_dir()
    quit(0)

func _save(name: String) -> void:
    var path := ProjectSettings.globalize_path("res://../docs/evidence/3080/stage2/" + name)
    var err := root.get_texture().get_image().save_png(path)
    if err != OK:
        push_error("Не удалось сохранить %s: %s" % [path, error_string(err)])
        quit(1)
        return
    print("DETAIL_PNG " + path)
