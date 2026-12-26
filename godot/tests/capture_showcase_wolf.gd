extends SceneTree
## Кадры полигона после добавления волка TRELLIS.2 (не headless) — доказательство
## этапа. Показывает тропу с фигурами, обзор всех пяти и крупный план волка.
## Реальные сохранения не читаются и не изменяются.
## Запуск: godot --path godot --script res://tests/capture_showcase_wolf.gd

const TestSupport = preload("res://tests/test_support.gd")
const STAGE_DIR: String = "res://../docs/evidence/3080/stage-wolf/"


func _initialize() -> void:
    _run.call_deferred()


func _run() -> void:
    TestSupport.clean_test_dir()
    TestSupport.ensure_test_dir()
    var game = load("res://scenes/showcase.tscn").instantiate()
    game.save_path = TestSupport.TEST_DIR.path_join("showcase-slot.json")
    game.autosave_path = TestSupport.TEST_DIR.path_join("showcase-auto.json")
    game.settings_path = TestSupport.TEST_DIR.path_join("showcase-settings.cfg")
    root.add_child(game)
    Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
    for i in range(45):
        await process_frame

    # Вид по тропе от старта игрока: фигуры уходят вглубь.
    if not _shot("wolf-polygon-front.png"):
        quit(1)
        return

    # Обзор всех пяти фигур сбоку; героя прячем, чтобы не закрывал моделей.
    game.player.visible = false
    game.camera_rig.set_yaw(1.4)
    game.camera_rig.distance = 13.0
    game.camera_rig.pitch_deg = 22.0
    _place(game, 5.0)
    for i in range(30):
        await process_frame
    if not _shot("wolf-polygon-overview.png"):
        quit(1)
        return

    # Крупные планы волка — пятая фигура впереди по тропе.
    game.camera_rig.set_yaw(0.5)
    game.camera_rig.distance = 3.2
    game.camera_rig.pitch_deg = 12.0
    _place(game, 0.6)
    for i in range(30):
        await process_frame
    if not _shot("wolf-polygon-wolf.png"):
        quit(1)
        return

    game.camera_rig.set_yaw(1.2)
    game.camera_rig.distance = 3.2
    game.camera_rig.pitch_deg = 12.0
    _place(game, 0.6)
    for i in range(30):
        await process_frame
    if not _shot("wolf-polygon-wolf-side.png"):
        quit(1)
        return

    print("SHOWCASE_WOLF_OK objects=%d" % game.get_node("KnightShowcase").get_child_count())
    game.queue_free()
    await process_frame
    TestSupport.clean_test_dir()
    quit(0)


## Ставит игрока в точку тропы по Z и сразу переснимает камеру.
func _place(game, z: float) -> void:
    var x: float = game.world.path_x(z)
    game.player.place_at(x, z)
    game.camera_rig.snap()


func _shot(name: String) -> bool:
    var dir: String = ProjectSettings.globalize_path(STAGE_DIR)
    DirAccess.make_dir_recursive_absolute(dir)
    var path: String = dir + name
    var err: int = root.get_texture().get_image().save_png(path)
    if err != OK:
        push_error("Не удалось сохранить %s: %s" % [path, error_string(err)])
        return false
    print("SHOWCASE_PNG " + path)
    return true
