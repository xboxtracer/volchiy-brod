extends SceneTree
## Визуальная проверка нового героя в настоящей сцене (не headless):
## как он стоит и как ходит — руки/кисти не слипаются с туникой и штанами.
## Кадры сохраняются в docs/images/godot-hero-*.png.
##
## Запуск из корня worktree:
##   godot --path godot --script res://tests/capture_hero.gd

const TestSupport = preload("res://tests/test_support.gd")

const OUT_DIR: String = "res://../docs/images/"
const SIZE: Vector2i = Vector2i(1600, 900)


func _initialize() -> void:
    _run.call_deferred()


func _shot(file_name: String) -> void:
    await RenderingServer.frame_post_draw
    var image: Image = root.get_texture().get_image()
    var path: String = ProjectSettings.globalize_path(OUT_DIR + file_name)
    var err: int = image.save_png(path)
    print("HERO_PNG %s %dx%d err=%d" % [path, image.get_width(), image.get_height(), err])
    if err != OK:
        push_error("Не удалось сохранить " + path)


## Кадр орбитальной камеры: yaw — вокруг героя, dist — дистанция, pitch — наклон.
func _frame(yaw: float, dist: float, pitch: float) -> void:
    game.camera_rig.pitch_deg = pitch
    game.camera_rig.distance = dist
    game.camera_rig.set_yaw(yaw, true)
    game.camera_rig.snap()
    for i in range(4):
        await process_frame


func _walk(actions: Array, frames: int) -> void:
    for a in actions:
        Input.action_press(a)
    for i in range(frames):
        await process_frame
    for a in actions:
        Input.action_release(a)


var game: Node = null


func _run() -> void:
    TestSupport.clean_test_dir()
    TestSupport.ensure_test_dir()
    game = load("res://scenes/main.tscn").instantiate()
    game.save_path = TestSupport.TEST_DIR.path_join("hero-slot.json")
    game.autosave_path = TestSupport.TEST_DIR.path_join("hero-auto.json")
    game.settings_path = TestSupport.TEST_DIR.path_join("hero-settings.cfg")
    game.apply_display_settings = false
    root.add_child(game)
    root.size = SIZE
    DisplayServer.window_set_size(SIZE)
    Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
    for i in range(24):
        await process_frame

    var px: float = game.world.path_x(10.0)
    game.player.place_at(px, 10.0)
    game.player.rotation.y = PI
    game.wolf.reset_state(game.world.path_x(0.0) - 30.0, 0.0, 0, false)
    for i in range(20):
        await process_frame

    # 1. В мире — общий план (камера по умолчанию).
    await _frame(0.0, 7.4, 16.0)
    await _shot("godot-hero-world.png")

    # 2. Покой, вид спереди (камера перед героем).
    await _frame(PI, 3.2, 6.0)
    await _shot("godot-hero-idle-front.png")

    # 3. Покой, три четверти.
    await _frame(PI - 0.7, 3.2, 6.0)
    await _shot("godot-hero-idle-3q.png")

    # 4. Покой, вид сбоку (профиль).
    await _frame(PI * 0.5, 3.2, 6.0)
    await _shot("godot-hero-idle-side.png")

    # 5. Ходьба навстречу камере (герой развёрнут лицом) — качание рук.
    await _frame(0.0, 3.4, 6.0)
    for i in range(30):
        Input.action_press("move_back")
        await process_frame
    await _shot("godot-hero-walk-front.png")

    # 6. Ходьба в профиль (идёт на восток, камера с юга) — зазор рука/туника.
    await _walk(["move_back"], 8)
    await _frame(0.0, 2.8, 4.0)
    await _walk(["move_right"], 14)
    for i in range(18):
        Input.action_press("move_right")
        await process_frame
    await _shot("godot-hero-walk-side.png")
    Input.action_release("move_right")

    # 7. Ходьба крупно, три четверти — плечо/кисть/бедро.
    await _frame(0.5, 2.0, 2.0)
    for i in range(30):
        Input.action_press("move_back")
        await process_frame
    await _shot("godot-hero-walk-close.png")
    Input.action_release("move_back")

    await _walk([], 6)
    Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
    game.queue_free()
    for i in range(3):
        await process_frame
    TestSupport.clean_test_dir()
    print("HERO_CAPTURE ok")
    quit(0)
