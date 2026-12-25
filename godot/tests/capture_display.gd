extends SceneTree
## Проверка настроек отображения на реальном (не headless) окне: выбранное
## разрешение применяется без масштабирования, а меню паузы показывает галочку
## «Полный экран» и список разрешений. Сохраняет кадр меню как доказательство.
##
## Запуск:
##   godot --path godot --script res://tests/capture_display.gd -- --resolution=1600x900

const TestSupport = preload("res://tests/test_support.gd")
const Display = preload("res://scripts/display.gd")

func _initialize() -> void:
    _run.call_deferred()


func _run() -> void:
    TestSupport.clean_test_dir()
    TestSupport.ensure_test_dir()
    var game = load("res://scenes/main.tscn").instantiate()
    game.save_path = TestSupport.TEST_DIR.path_join("display-slot.json")
    game.autosave_path = TestSupport.TEST_DIR.path_join("display-auto.json")
    game.settings_path = TestSupport.TEST_DIR.path_join("display-settings.cfg")
    root.add_child(game)
    Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
    for i in range(20):
        await process_frame

    var expected: Vector2i = game.get_resolution()
    var window: Window = root
    var problems: Array = Display.verify(window, game.is_fullscreen(), expected)
    if not problems.is_empty():
        push_error("Отображение не совпало: " + " | ".join(problems))
        quit(1)
        return
    var viewport: Vector2i = Vector2i(window.get_visible_rect().size)
    print("DISPLAY_WINDOW %dx%d" % [window.size.x, window.size.y])
    print("DISPLAY_VIEWPORT %dx%d" % [viewport.x, viewport.y])

    game.toggle_pause()
    for i in range(6):
        await process_frame
    await RenderingServer.frame_post_draw
    if not _shot("display-%dx%d.png" % [expected.x, expected.y]):
        quit(1)
        return
    # Показываем включённое состояние галочки, оставаясь в оконном режиме.
    game.hud.fullscreen_check.set_pressed_no_signal(true)
    for i in range(3):
        await process_frame
    await RenderingServer.frame_post_draw
    if not _shot("display-%dx%d-checked.png" % [expected.x, expected.y]):
        quit(1)
        return
    print("DISPLAY_OK %dx%d fullscreen=%s" % [expected.x, expected.y, str(game.is_fullscreen())])
    game.queue_free()
    await process_frame
    TestSupport.clean_test_dir()
    quit(0)


func _shot(name: String) -> bool:
    var path: String = ProjectSettings.globalize_path("res://../docs/evidence/3080/stage2/" + name)
    var err: int = root.get_texture().get_image().save_png(path)
    if err != OK:
        push_error("Не удалось сохранить %s: %s" % [path, error_string(err)])
        return false
    print("DISPLAY_PNG " + path)
    return true
