extends SceneTree
## Кадр тестового полигона с рыцарями (не headless) — доказательство этапа.
## Загружает showcase.tscn и сохраняет два ракурса: вид спереди по тропе и обзор
## четырёх моделей сбоку. Реальные сохранения не читаются и не изменяются.
## Запуск: godot --path godot --script res://tests/capture_showcase.gd

const TestSupport = preload("res://tests/test_support.gd")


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
    if not _shot("knight-polygon-front.png"):
        quit(1)
        return

    # Обзор сбоку и выше: все четыре модели вдоль тропы.
    game.camera_rig.set_yaw(0.7)
    game.camera_rig.distance = 11.5
    game.camera_rig.pitch_deg = 24.0
    for i in range(30):
        await process_frame
    if not _shot("knight-polygon-side.png"):
        quit(1)
        return

    print("SHOWCASE_OK objects=%d" % game.get_node("KnightShowcase").get_child_count())
    game.queue_free()
    await process_frame
    TestSupport.clean_test_dir()
    quit(0)


func _shot(name: String) -> bool:
    var dir: String = ProjectSettings.globalize_path("res://../docs/evidence/3080/stage-knights/")
    DirAccess.make_dir_recursive_absolute(dir)
    var path: String = dir + name
    var err: int = root.get_texture().get_image().save_png(path)
    if err != OK:
        push_error("Не удалось сохранить %s: %s" % [path, error_string(err)])
        return false
    print("SHOWCASE_PNG " + path)
    return true
