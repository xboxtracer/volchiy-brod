extends SceneTree
## Кадры игрового мира с елями TRELLIS.2 (не headless) — доказательство этапа
## «использование»: массовый лес (medium, лёгкая ель fir.glb) и ближняя
## HIGH-группа (детальная fir_variant*.glb), плюс крупный план ели.
## Реальные сохранения не читаются и не изменяются.
## Запуск: godot --path godot --script res://tests/capture_fir_world.gd

const TestSupport = preload("res://tests/test_support.gd")
const STAGE_DIR: String = "res://../docs/evidence/3080/stage-fir/"


func _initialize() -> void:
    _run.call_deferred()


func _run() -> void:
    var size := Vector2i(1600, 900)
    root.size = size
    DisplayServer.window_set_size(size)
    await process_frame
    TestSupport.clean_test_dir()
    TestSupport.ensure_test_dir()

    var game = load("res://scenes/main.tscn").instantiate()
    game.save_path = TestSupport.TEST_DIR.path_join("fir-world-slot.json")
    game.autosave_path = TestSupport.TEST_DIR.path_join("fir-world-auto.json")
    game.settings_path = TestSupport.TEST_DIR.path_join("fir-world-settings.cfg")
    game.apply_display_settings = false
    root.add_child(game)
    Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
    game.player.reset_state(100)
    game.wolf.reset_state(game.get_wolf_start_xz().x, game.get_wolf_start_xz().y, 60, true)
    game.camera_rig.reset_view()
    game.player.set_process(false)
    game.player.set_physics_process(false)
    game.wolf.set_process(false)
    game.wolf.set_physics_process(false)
    for i in range(12):
        await process_frame
    await RenderingServer.frame_post_draw
    if not _shot("fir-world-medium.png"):
        quit(1)
        return

    if not game.set_quality("high", false):
        push_error("Не удалось включить High")
        quit(1)
        return
    for i in range(12):
        await process_frame
    await RenderingServer.frame_post_draw
    if not _shot("fir-world-high.png"):
        quit(1)
        return

    # Крупный план ближайшей ели: героя прячем, камеру ставим к самому дереву.
    var world = game.world
    print("FIR_INSTANCES %d" % world.fir_instances.size())
    if world.fir_instances.is_empty():
        quit(1)
        return
    var fir: Node3D = world.fir_instances[0]
    game.player.visible = false
    game.camera_rig.enabled = true
    game.player.place_at(fir.position.x, fir.position.z)
    game.camera_rig.set_yaw(0.55)
    game.camera_rig.distance = 6.2
    game.camera_rig.pitch_deg = 9.0
    game.camera_rig.snap()
    for i in range(12):
        await process_frame
    await RenderingServer.frame_post_draw
    if not _shot("fir-close-high.png"):
        quit(1)
        return

    print("FIR_WORLD_OK")
    game.queue_free()
    await process_frame
    TestSupport.clean_test_dir()
    quit(0)


func _shot(name: String) -> bool:
    var dir: String = ProjectSettings.globalize_path(STAGE_DIR)
    DirAccess.make_dir_recursive_absolute(dir)
    var path: String = dir + name
    var err: int = root.get_texture().get_image().save_png(path)
    if err != OK:
        push_error("Не удалось сохранить %s: %s" % [path, error_string(err)])
        return false
    print("FIR_PNG " + path)
    return true
