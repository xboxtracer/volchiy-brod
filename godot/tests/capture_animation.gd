extends SceneTree
## Визуальные доказательства скелетной анимации в настоящей сцене (не headless):
## бегущий на сближение волк, замах воина по волку и завалившийся волк.
## Кадры сохраняются в docs/images/godot-anim-*.png.
##
## Запуск из корня worktree:
##   godot --path godot --script res://tests/capture_animation.gd

const TestSupport = preload("res://tests/test_support.gd")
const Balance = preload("res://scripts/balance.gd")

const OUT_DIR: String = "res://../docs/images/"
const SIZE: Vector2i = Vector2i(1600, 900)


func _initialize() -> void:
    _run.call_deferred()


func _shot(file_name: String) -> void:
    await RenderingServer.frame_post_draw
    var image: Image = root.get_texture().get_image()
    var path: String = ProjectSettings.globalize_path(OUT_DIR + file_name)
    var err: int = image.save_png(path)
    print("ANIM_PNG %s %dx%d err=%d" % [path, image.get_width(), image.get_height(), err])
    if err != OK:
        push_error("Не удалось сохранить " + path)


func _run() -> void:
    TestSupport.clean_test_dir()
    TestSupport.ensure_test_dir()
    var game = load("res://scenes/main.tscn").instantiate()
    game.save_path = TestSupport.TEST_DIR.path_join("anim-slot.json")
    game.autosave_path = TestSupport.TEST_DIR.path_join("anim-auto.json")
    game.settings_path = TestSupport.TEST_DIR.path_join("anim-settings.cfg")
    game.apply_display_settings = false
    root.add_child(game)
    root.size = SIZE
    DisplayServer.window_set_size(SIZE)
    Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
    for i in range(20):
        await process_frame

    game.camera_rig.set_yaw(0.0, true)
    # Север — это -Z, а герой смотрит на север при rotation.y = PI. Волка
    # ставим со смещением вбок: иначе он оказывается точно за силуэтом героя.
    var px: float = game.world.path_x(10.0)
    game.player.place_at(px, 10.0)
    game.player.rotation.y = PI

    # 1. Волк бежит на сближение: клип Run.
    game.wolf.reset_state(game.world.path_x(0.0) + 2.2, 0.0, Balance.WOLF_MAX_HP, true)
    for i in range(6):
        await process_frame
    print("WOLF_STATE %s clip=%s distance=%.1f" % [
        game.wolf.state, game.wolf.anim.current,
        Vector2(game.wolf.global_position.x - game.player.global_position.x, game.wolf.global_position.z - game.player.global_position.z).length(),
    ])
    await _shot("godot-anim-wolf-run.png")

    # 2. Замах воина: активная фаза удара (клип Attack). Волк — вне радиуса
    # автонаведения (4.6 м), чтобы герой не разворачивался к нему спиной.
    game.wolf.reset_state(game.world.path_x(5.4) + 3.0, 5.4, Balance.WOLF_MAX_HP, true)
    game.player.place_at(px, 10.0)
    game.player.rotation.y = PI
    game.player.try_attack()
    for i in range(120):
        await process_frame
        if float(game.player.attack_elapsed) >= Balance.ATTACK_ACTIVE_TIME * 0.85:
            break
    print("WARRIOR_ATTACK clip=%s elapsed=%.2f" % [game.player.anim.current, float(game.player.attack_elapsed)])
    await _shot("godot-anim-warrior-swing.png")

    # 3. Волк побеждён: клип Death держит последнюю позу. Состояние ставим
    # напрямую (как при загрузке сохранения), чтобы кадр не закрывал баннер.
    game.wolf.reset_state(game.world.path_x(5.0) + 1.6, 5.0, 0, false)
    for i in range(6):
        await process_frame
    print("WOLF_DEAD clip=%s pos=%.2f dead=%s" % [
        game.wolf.anim.current, float(game.wolf.anim.player.current_animation_position), str(game.wolf.dead),
    ])
    await _shot("godot-anim-wolf-death.png")

    Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
    game.queue_free()
    for i in range(3):
        await process_frame
    TestSupport.clean_test_dir()
    print("ANIM_CAPTURE ok")
    quit(0)
