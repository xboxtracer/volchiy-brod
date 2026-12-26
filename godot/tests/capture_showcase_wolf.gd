extends SceneTree
## Кадры полигона со скелетным волком TRELLIS.2 (не headless) — доказательство
## этапа: тропа с фигурами, обзор обеих моделей TRELLIS.2 и полоса шага волка
## прямо в движке.
## Реальные сохранения не читаются и не изменяются.
## Запуск: godot --path godot --script res://tests/capture_showcase_wolf.gd

const TestSupport = preload("res://tests/test_support.gd")
const CharacterAnim = preload("res://scripts/character_anim.gd")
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

    # Волк — последняя фигура полигона; его AnimationPlayer держим для съёмки клипов.
    var showcase: Node = game.get_node("KnightShowcase")
    var wolf: Node = showcase.get_child(showcase.get_child_count() - 1)
    var ap: AnimationPlayer = CharacterAnim.find_player(wolf)
    print("WOLF_CLIPS ", ap.get_animation_list() if ap != null else "none")

    # Вид по тропе от старта игрока.
    if not _shot("wolf-polygon-front.png"):
        quit(1)
        return

    # Обзор обеих фигур сбоку; героя прячем, чтобы не закрывал моделей.
    game.player.visible = false
    game.camera_rig.set_yaw(1.4)
    game.camera_rig.distance = 13.0
    game.camera_rig.pitch_deg = 22.0
    _place(game, (12.0 + wolf.global_position.z) * 0.5)
    for i in range(30):
        await process_frame
    if not _shot("wolf-polygon-overview.png"):
        quit(1)
        return

    # Полоса шага: камера сбоку у самого волка, замораживаем кадры клипа Walk.
    var wolf_z: float = wolf.global_position.z
    game.camera_rig.set_yaw(1.2)
    game.camera_rig.distance = 3.4
    game.camera_rig.pitch_deg = 12.0
    _place(game, wolf_z)
    for i in range(30):
        await process_frame
    if ap != null:
        ap.play(CharacterAnim.WALK)
        ap.pause()
        for k in 4:
            ap.seek(float(k) * 0.2, true)
            await process_frame
            await process_frame
            if not _shot("wolf-polygon-walk-%02d.png" % k):
                quit(1)
                return
    else:
        if not _shot("wolf-polygon-wolf-side.png"):
            quit(1)
            return

    print("SHOWCASE_WOLF_OK objects=%d" % showcase.get_child_count())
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
