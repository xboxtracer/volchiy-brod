extends SceneTree
## Настройки: профили качества, режим отображения (полный экран и разрешение) и
## игровые опции (автосохранение, выход). Проверяются данные, CLI, общий
## settings.cfg, применение к сцене и HUD.
## Запуск: godot --headless --path godot --script res://tests/test_quality.gd
## Пользовательские слоты и настройки не читаются и не изменяются.

const TestSupport = preload("res://tests/test_support.gd")
const Quality = preload("res://scripts/quality.gd")
const Display = preload("res://scripts/display.gd")
const GameOptions = preload("res://scripts/game_options.gd")
const SaveSystem = preload("res://scripts/save_system.gd")

const REQUIRED: Array = [
    "title", "note", "render_scale", "msaa", "shadow_atlas", "shadow_splits",
    "shadow_max_distance", "shadow_split_1", "shadow_split_2", "shadow_split_3",
    "fog_density", "camera_far",
]

var _checks: int = 0
var _failures: Array = []
var _game = null


func _initialize() -> void:
    _run.call_deferred()


func _check(condition: bool, label: String) -> void:
    _checks += 1
    if condition:
        print("  ok  " + label)
    else:
        _failures.append(label)
        printerr("  FAIL " + label)


func _finish() -> void:
    TestSupport.clean_test_dir()
    if _failures.is_empty():
        print("Проверок: %d, провалов: 0" % _checks)
        print("TEST_QUALITY ok")
        quit(0)
    else:
        for failure in _failures:
            printerr("  FAIL: " + failure)
        print("Проверок: %d, провалов: %d" % [_checks, _failures.size()])
        print("TEST_QUALITY FAIL")
        quit(1)


func _all_numeric_finite(preset: Dictionary) -> bool:
    for key in ["render_scale", "shadow_max_distance", "shadow_split_1", "shadow_split_2", "shadow_split_3", "fog_density", "camera_far"]:
        var value: float = float(preset[key])
        if not is_finite(value) or value <= 0.0:
            return false
    return true


func _test_presets() -> void:
    print("--- профили ---")
    _check(Quality.ORDER == ["low", "medium", "high"], "порядок профилей low/medium/high")
    _check(Quality.DEFAULT_PRESET == "medium", "по умолчанию medium")
    _check(Quality.SHADOW_ATLAS_16_BITS == true, "атлас теней остаётся 16-битным, как project setting")
    for preset_id in Quality.ORDER:
        var preset: Dictionary = Quality.get_preset(String(preset_id))
        _check(Quality.is_valid(String(preset_id)), "профиль существует: " + String(preset_id))
        var complete: bool = true
        for key in REQUIRED:
            if not preset.has(key):
                complete = false
        _check(complete, "%s: все обязательные поля" % preset_id)
        _check(_all_numeric_finite(preset), "%s: числовые параметры конечны и положительны" % preset_id)
        _check(String(preset["msaa"]) in ["off", "2x"], "%s: допустимый MSAA" % preset_id)
        _check(int(preset["shadow_splits"]) in [2, 4], "%s: 2 или 4 каскада теней" % preset_id)
        _check(String(preset["title"]).length() > 2 and String(preset["note"]).length() > 10, "%s: есть название и пояснение" % preset_id)

    var low: Dictionary = Quality.get_preset("low")
    var medium: Dictionary = Quality.get_preset("medium")
    var high: Dictionary = Quality.get_preset("high")
    _check(is_equal_approx(float(medium["render_scale"]), 1.0) and String(medium["msaa"]) == "off", "medium — исходный рендер 1.0× без MSAA")
    _check(int(medium["shadow_atlas"]) == 2048 and int(medium["shadow_splits"]) == 2 and is_equal_approx(float(medium["shadow_max_distance"]), 58.0), "medium — исходные тени 2048/2/58")
    _check(is_equal_approx(float(medium["fog_density"]), 0.011) and is_equal_approx(float(medium["camera_far"]), 180.0), "medium — исходные туман/дальность")
    _check(is_equal_approx(float(low["render_scale"]), 0.8) and int(low["shadow_atlas"]) == 1024 and float(low["shadow_max_distance"]) < float(medium["shadow_max_distance"]), "low облегчает 3D/тени")
    _check(int(high["shadow_atlas"]) == 4096 and int(high["shadow_splits"]) == 4 and String(high["msaa"]) == "2x", "high — 4096/4 каскада/MSAA 2×")
    _check(float(high["shadow_max_distance"]) > float(medium["shadow_max_distance"]) and float(high["camera_far"]) > float(medium["camera_far"]), "high увеличивает дальность тени и камеры")
    _check(int(low["shadow_atlas"]) < int(medium["shadow_atlas"]) and int(medium["shadow_atlas"]) < int(high["shadow_atlas"]), "атлас теней растёт low→medium→high")

    _check(Quality.normalize("bogus") == "medium", "неизвестный профиль нормализуется в medium")
    var copy: Dictionary = Quality.get_preset("high")
    copy["shadow_atlas"] = 1
    _check(int(Quality.get_preset("high")["shadow_atlas"]) == 4096, "get_preset возвращает копию, PRESETS не мутирует")


func _test_cli_and_settings() -> void:
    print("--- CLI и settings.cfg ---")
    _check(Quality.parse_cli_quality(PackedStringArray([])) == "", "без --quality — пусто")
    _check(Quality.parse_cli_quality(PackedStringArray(["--benchmark", "--quality=high"])) == "high", "--quality=high разобран")
    _check(Quality.parse_cli_quality(PackedStringArray(["--quality", "low"])) == "low", "--quality low разобран")
    _check(Quality.parse_cli_quality(PackedStringArray(["--quality=nonsense"])) == "medium", "неизвестный --quality → medium с предупреждением")
    _check(Quality.parse_cli_quality(PackedStringArray(["--quality"])) == "", "голый --quality без значения игнорируется")

    var path: String = TestSupport.TEST_DIR.path_join("quality_settings.cfg")
    _check(Quality.load_settings(path) == "medium", "отсутствующий settings.cfg → medium")
    _check(Quality.save_settings(path, "low"), "save_settings(low) успешен")
    _check(Quality.load_settings(path) == "low", "settings.cfg round-trip low")
    _check(Quality.save_settings(path, "high"), "save_settings(high) успешен")
    _check(Quality.load_settings(path) == "high", "settings.cfg round-trip high")
    TestSupport.write_text(path, "[video]\nquality=\"bogus\"\n")
    _check(Quality.load_settings(path) == "medium", "неизвестный профиль в файле → medium")
    TestSupport.write_text(path, "это не INI {{{")
    _check(Quality.load_settings(path) == "medium", "повреждённый settings.cfg → medium, без падения")

    var nested: String = TestSupport.TEST_DIR.path_join("nested/deeper/quality.cfg")
    _check(Quality.save_settings(nested, "high"), "save_settings создаёт вложенный каталог")
    _check(FileAccess.file_exists(nested) and Quality.load_settings(nested) == "high", "вложенный settings.cfg записан")
    DirAccess.remove_absolute(ProjectSettings.globalize_path(nested))
    DirAccess.remove_absolute(ProjectSettings.globalize_path(path))


func _test_display_data() -> void:
    print("--- режим отображения: данные, CLI и общий файл ---")
    _check(Display.DEFAULT_RESOLUTION == Vector2i(1280, 720), "разрешение по умолчанию 1280×720")
    _check(Display.RESOLUTIONS.size() >= 5, "список типовых разрешений не пуст")
    var ascending: bool = true
    for i in range(1, Display.RESOLUTIONS.size()):
        var a: Vector2i = Display.RESOLUTIONS[i - 1]
        var b: Vector2i = Display.RESOLUTIONS[i]
        if a.x * a.y >= b.x * b.y:
            ascending = false
    _check(ascending, "типовые разрешения идут по возрастанию площади")
    _check(Display.RESOLUTIONS.has(Vector2i(1280, 720)) and Display.RESOLUTIONS.has(Vector2i(1920, 1080)) and Display.RESOLUTIONS.has(Vector2i(2560, 1440)), "в списке есть 720p/1080p/1440p")
    _check(Display.label_of(Vector2i(1920, 1080)) == "1920 × 1080", "подпись разрешения 1920 × 1080")
    _check(Display.format_value(Vector2i(1280, 720)) == "1280x720", "запись разрешения в файл 1280x720")

    _check(Display.parse_value("1920x1080") == Vector2i(1920, 1080), "parse_value 1920x1080")
    _check(Display.parse_value(" 1280 X 720 ") == Vector2i(1280, 720), "parse_value допускает пробелы и заглавный X")
    for bad in ["", "1920", "1920x", "x1080", "abcx1080", "1920x1080x2", "319x1080", "1920x179", "7681x1080", "1920x4321", "99999x1080"]:
        _check(Display.parse_value(String(bad)) == Vector2i.ZERO, "parse_value отвергает '%s'" % String(bad))
    _check(Display.is_allowed(Vector2i(320, 180)) and Display.is_allowed(Vector2i(7680, 4320)), "границы 320×180..7680×4320 допустимы")
    _check(not Display.is_allowed(Vector2i(319, 180)) and not Display.is_allowed(Vector2i(1280, 179)), "значения за границами недопустимы")
    _check(Display.normalize_resolution(Vector2i(0, 0)) == Display.DEFAULT_RESOLUTION, "недопустимое разрешение нормализуется в 1280×720")
    _check(Display.index_of(Vector2i(1920, 1080)) >= 0 and Display.index_of(Vector2i(1921, 1080)) < 0, "index_of находит только точное совпадение")

    var empty_cli: Dictionary = Display.parse_cli(PackedStringArray([]))
    _check(empty_cli["fullscreen"] == null and empty_cli["resolution"] == null, "CLI без аргументов ничего не задаёт")
    _check((Display.parse_cli(PackedStringArray(["--benchmark", "--fullscreen"]))["fullscreen"]) == true, "--fullscreen включает режим")
    _check((Display.parse_cli(PackedStringArray(["--windowed"]))["fullscreen"]) == false, "--windowed выключает режим")
    _check((Display.parse_cli(PackedStringArray(["--resolution=1920x1080"]))["resolution"]) == Vector2i(1920, 1080), "--resolution=1920x1080 разобран")
    _check((Display.parse_cli(PackedStringArray(["--resolution", "1600x900"]))["resolution"]) == Vector2i(1600, 900), "--resolution 1600x900 разобран")
    var last_wins: Dictionary = Display.parse_cli(PackedStringArray(["--fullscreen", "--windowed", "--resolution=1280x720", "--resolution=2560x1440"]))
    _check(last_wins["fullscreen"] == false and last_wins["resolution"] == Vector2i(2560, 1440), "берётся последнее значение аргумента")
    var bad_res: Dictionary = Display.parse_cli(PackedStringArray(["--resolution=9999x9999"]))
    _check(bad_res["resolution"] == null and (bad_res["errors"] as Array).size() == 1, "неверное --resolution даёт ошибку и не задаёт значение")
    var gap_cli: Dictionary = Display.parse_cli(PackedStringArray(["--resolution", "--fullscreen"]))
    _check(gap_cli["resolution"] == null and gap_cli["fullscreen"] == true and (gap_cli["errors"] as Array).is_empty(), "голый --resolution не поглощает следующий ключ")

    var path: String = TestSupport.TEST_DIR.path_join("display_settings.cfg")
    var defaults: Dictionary = Display.load_settings(path)
    _check(defaults["fullscreen"] == false and defaults["resolution"] == Vector2i(1280, 720), "отсутствующий файл → оконный 1280×720")
    _check(Display.save_settings(path, true, Vector2i(1920, 1080)), "save_settings(true, 1920×1080)")
    var loaded: Dictionary = Display.load_settings(path)
    _check(loaded["fullscreen"] == true and loaded["resolution"] == Vector2i(1920, 1080), "round-trip режима и разрешения")
    _check(Quality.save_settings(path, "high"), "quality.save_settings в тот же файл")
    var after_quality: Dictionary = Display.load_settings(path)
    _check(after_quality["fullscreen"] == true and after_quality["resolution"] == Vector2i(1920, 1080), "качество не стёрло режим и разрешение")
    _check(Display.save_settings(path, false, Vector2i(1600, 900)), "display.save_settings после качества")
    _check(Quality.load_settings(path) == "high", "режим не стёр профиль качества")

    TestSupport.write_text(path, "[audio]\nmaster=0.5\n[video]\nquality=\"low\"\n")
    _check(Display.save_settings(path, true, Vector2i(1920, 1080)), "запись в файл с чужой секцией")
    var cfg: ConfigFile = ConfigFile.new()
    _check(cfg.load(path) == OK and is_equal_approx(float(cfg.get_value("audio", "master", 0.0)), 0.5), "чужая секция audio не потеряна")
    TestSupport.write_text(path, "[video]\nfullscreen=\"да\"\nresolution=\"не число\"\n")
    var broken: Dictionary = Display.load_settings(path)
    _check(broken["fullscreen"] == false and broken["resolution"] == Vector2i(1280, 720), "повреждённые значения → значения по умолчанию")
    TestSupport.write_text(path, "это не INI {{{")
    _check(Display.load_settings(path)["resolution"] == Vector2i(1280, 720), "повреждённый файл → 1280×720, без падения")
    DirAccess.remove_absolute(ProjectSettings.globalize_path(path))


func _test_game_options_data() -> void:
    print("--- игровые опции: автосохранение и общий файл ---")
    _check(GameOptions.DEFAULT_AUTOSAVE == true, "по умолчанию автосохранение включено")

    var path: String = TestSupport.TEST_DIR.path_join("options_settings.cfg")
    _check(GameOptions.load_settings(path)["autosave"] == true, "отсутствующий файл → автосохранение включено")
    _check(GameOptions.save_settings(path, false), "save_settings(false) успешен")
    _check(GameOptions.load_settings(path)["autosave"] == false, "round-trip выключенного автосохранения")
    _check(GameOptions.save_settings(path, true), "save_settings(true) успешен")
    _check(GameOptions.load_settings(path)["autosave"] == true, "round-trip включённого автосохранения")

    # Общий settings.cfg: настройки не затирают друг друга.
    _check(Quality.save_settings(path, "high"), "quality.save_settings в тот же файл")
    _check(Display.save_settings(path, true, Vector2i(2560, 1440)), "display.save_settings в тот же файл")
    _check(GameOptions.load_settings(path)["autosave"] == true, "автосохранение не стёрто качеством и отображением")
    _check(GameOptions.save_settings(path, false), "game_options.save_settings поверх остальных")
    _check(Quality.load_settings(path) == "high", "профиль качества сохранился")
    var display_after: Dictionary = Display.load_settings(path)
    _check(display_after["fullscreen"] == true and display_after["resolution"] == Vector2i(2560, 1440), "режим и разрешение сохранились")

    TestSupport.write_text(path, "[game]\nautosave=\"да\"\n")
    _check(GameOptions.load_settings(path)["autosave"] == true, "не-boolean значение → автосохранение включено")
    TestSupport.write_text(path, "[audio]\nmaster=0.5\n")
    _check(GameOptions.save_settings(path, false), "запись в файл с чужой секцией")
    var cfg: ConfigFile = ConfigFile.new()
    _check(cfg.load(path) == OK and is_equal_approx(float(cfg.get_value("audio", "master", 0.0)), 0.5), "чужая секция audio не потеряна")
    TestSupport.write_text(path, "это не INI {{{")
    _check(GameOptions.load_settings(path)["autosave"] == true, "повреждённый файл → автосохранение включено, без падения")
    DirAccess.remove_absolute(ProjectSettings.globalize_path(path))


func _run() -> void:
    TestSupport.clean_test_dir()
    TestSupport.ensure_test_dir()
    print("=== test_quality: профили качества и режим отображения ===")
    _test_presets()
    _test_cli_and_settings()
    _test_display_data()
    _test_game_options_data()

    print("--- применение к настоящей сцене и HUD ---")
    var packed: PackedScene = load("res://scenes/main.tscn")
    _check(packed != null, "main.tscn загружается")
    if packed == null:
        _finish()
        return
    _game = packed.instantiate()
    _game.save_path = TestSupport.TEST_DIR.path_join("quality_slot.json")
    _game.autosave_path = TestSupport.TEST_DIR.path_join("quality_auto.json")
    _game.settings_path = TestSupport.TEST_DIR.path_join("quality_settings.cfg")
    root.add_child(_game)
    await process_frame
    await process_frame

    var world = _game.world
    var cam = _game.camera_rig
    var vp: Viewport = _game.get_viewport()
    var hud = _game.hud
    _check(_game.get_quality_id() == "medium", "новый поход без settings.cfg — medium")
    _check(hud.quality_option != null and hud.quality_option.item_count == 3, "в паузе есть выбор из трёх профилей")
    _check(hud.quality_option.get_item_text(hud.quality_option.selected) == "Средняя", "HUD показывает Среднюю по умолчанию")
    _check(hud.quality_note_label != null and hud.quality_note_label.text.length() > 10, "HUD показывает пояснение профиля")
    _check(is_equal_approx(world.environment.fog_density, 0.011), "medium: туман 0.011")
    _check(world.sun.directional_shadow_mode == DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS, "medium: 2 каскада теней")
    _check(is_equal_approx(world.sun.directional_shadow_max_distance, 58.0), "medium: дальность теней 58")
    _check(is_equal_approx(float(cam.camera.far), 180.0), "medium: дальность камеры 180")
    _check(is_equal_approx(vp.scaling_3d_scale, 1.0) and vp.msaa_3d == Viewport.MSAA_DISABLED, "medium: 1.0× без MSAA")

    var hp_before: int = int(_game.player.hp)
    var wolf_before: int = int(_game.wolf.hp)
    var kills_before: int = int(_game.kills)
    var initial_obstacles: Array = world.obstacles.duplicate()
    var initial_position: Vector3 = _game.player.position

    _check(_game.set_quality("low") and _game.get_quality_id() == "low", "set_quality(low) принят")
    _check(is_equal_approx(world.environment.fog_density, 0.013) and is_equal_approx(world.sun.directional_shadow_max_distance, 42.0), "low: туман 0.013 и тени 42")
    _check(is_equal_approx(float(cam.camera.far), 140.0), "low: дальность камеры 140")
    _check(is_equal_approx(vp.scaling_3d_scale, 0.8) and vp.msaa_3d == Viewport.MSAA_DISABLED, "low: масштаб 3D 0.8× без MSAA")
    _check(Quality.load_settings(_game.settings_path) == "low", "low сохранён в отдельный settings.cfg")
    _check(not FileAccess.file_exists(_game.save_path), "смена качества не создаёт слот сохранения")
    _check(int(_game.player.hp) == hp_before and int(_game.wolf.hp) == wolf_before and int(_game.kills) == kills_before, "качество не меняет HP/врага/kills")

    _check(_game.set_quality("high") and _game.get_quality_id() == "high", "set_quality(high) принят")
    _check(world.terrain_vertex_count == 193 * 193, "high: двойная плотность сетки по обеим осям")
    var ground: ShaderMaterial = world.get_node("Terrain").material_override
    _check(ground.shader != null and ground.get_shader_parameter("gravel") is Texture2D and ground.get_shader_parameter("moss") is Texture2D, "high: слои грунта загружены")
    _check(world.obstacles == initial_obstacles and _game.player.position == initial_position, "high: сохранены коллизии и позиция")
    _check(world.foliage_instances.size() == 2, "high: два MultiMesh слоя растительности")
    _check(world.foliage_instances[0].multimesh.instance_count >= 600 and world.foliage_instances[1].multimesh.instance_count >= 130, "high: MultiMesh содержит траву и папоротники")
    _check(world.detail_model_sources.pine.size() == world.HIGH_TREE_COUNT and world.detail_model_sources.rock.size() == world.HIGH_ROCK_COUNT, "high: варианты елей и камней расставлены")
    var pine_variants := {}
    var rock_variants := {}
    for variant in world.detail_model_sources.pine: pine_variants[variant] = true
    for variant in world.detail_model_sources.rock: rock_variants[variant] = true
    _check(pine_variants.size() == 3 and rock_variants.size() == 3, "high: видны все варианты моделей")
    var left_trees := 0
    var right_trees := 0
    for tree in world.get_node("HighPines").get_children():
        if tree.position.x < world.path_x(tree.position.z): left_trees += 1
        else: right_trees += 1
    _check(left_trees > 0 and right_trees > 0, "high: варианты елей распределены по обеим сторонам тракта")
    world.set_seed(_game.world_seed + 1)
    _check(world.terrain_vertex_count == 193 * 193 and world.sun.directional_shadow_max_distance == 96, "high сохраняется при смене seed")
    world.set_seed(_game.world_seed)
    _check(is_equal_approx(world.environment.fog_density, 0.009) and is_equal_approx(world.sun.directional_shadow_max_distance, 96.0), "high: туман 0.009 и тени 96")
    _check(world.sun.directional_shadow_mode == DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS, "high: 4 каскада теней")
    _check(is_equal_approx(world.sun.directional_shadow_split_1, 0.12) and is_equal_approx(world.sun.directional_shadow_split_3, 0.62), "high: каскады 0.12/0.62")
    _check(is_equal_approx(float(cam.camera.far), 230.0), "high: дальность камеры 230")
    _check(is_equal_approx(vp.scaling_3d_scale, 1.0) and vp.msaa_3d == Viewport.MSAA_2X, "high: 1.0× и MSAA 2×")
    _check(Quality.load_settings(_game.settings_path) == "high", "high сохранён в settings.cfg")
    _check(hud.quality_option.selected == 2 and hud.quality_option.get_item_text(2) == "Высокая", "HUD синхронизирован с high")
    _check(hud.quality_note_label.text.contains("4096") and hud.quality_note_label.text.contains("MSAA"), "пояснение high описывает 4096 и MSAA")

    _check(not _game.set_quality("bogus"), "неизвестный профиль через set_quality отвергнут")
    _check(_game.get_quality_id() == "high" and Quality.load_settings(_game.settings_path) == "high", "после отказа профиль и файл не изменились")

    # Выбор через OptionButton (тот же путь, что у игрока в меню паузы).
    hud.quality_option.select(1)
    hud.quality_option.item_selected.emit(1)
    await process_frame
    _check(_game.get_quality_id() == "medium" and is_equal_approx(world.sun.directional_shadow_max_distance, 58.0), "выбор «Средняя» в OptionButton применяет medium")
    _check(Quality.load_settings(_game.settings_path) == "medium", "выбор в OptionButton сохранён")
    _check(world.terrain_vertex_count == 97 * 97 and world.get_node("Terrain").material_override is StandardMaterial3D and world.obstacles == initial_obstacles, "medium возвращает исходный чанк")
    _check(world.get_node_or_null("HighPines") == null and world.get_node_or_null("HighRocks") == null, "medium использует исходные ели и камни")
    _check(world.foliage_instances.is_empty() and world.get_node_or_null("HighFoliage") == null, "medium отключает High MultiMesh")

    _game.toggle_pause()
    await process_frame
    _check(_game.is_paused() and hud.is_pause_menu_open(), "пауза открывается")
    hud.quality_option.select(0)
    hud.quality_option.item_selected.emit(0)
    await process_frame
    _check(_game.get_quality_id() == "low" and _game.is_paused(), "в паузе можно сменить качество, пауза остаётся")
    _game.toggle_pause()
    await process_frame
    _check(not _game.is_paused() and _game.get_quality_id() == "low", "после снятия паузы выбран low")

    print("--- режим отображения в сцене и меню ---")
    var window: Window = _game.get_window()
    _check(not _game.is_fullscreen(), "по умолчанию оконный режим")
    _check(_game.get_resolution() == Vector2i(1280, 720), "по умолчанию разрешение 1280×720")
    _check(window.size == Vector2i(1280, 720) and Vector2i(window.get_visible_rect().size) == Vector2i(1280, 720), "окно и viewport равны разрешению")
    _check(hud.fullscreen_check != null and hud.resolution_option != null, "в паузе есть галочка полного экрана и список разрешений")
    _check(hud.resolution_option.item_count >= 5, "в списке разрешений не меньше пяти пунктов")

    var hp_before_display: int = int(_game.player.hp)
    var wolf_before_display: int = int(_game.wolf.hp)
    var kills_before_display: int = int(_game.kills)

    _check(_game.set_resolution(Vector2i(1920, 1080)), "set_resolution(1920×1080) принят")
    await process_frame
    _check(_game.get_resolution() == Vector2i(1920, 1080), "разрешение обновлено")
    _check(window.size == Vector2i(1920, 1080) and Vector2i(window.get_visible_rect().size) == Vector2i(1920, 1080), "окно и viewport 1920×1080 без масштабирования")
    _check(Display.load_settings(_game.settings_path)["resolution"] == Vector2i(1920, 1080), "разрешение сохранено в settings.cfg")
    _check(Quality.load_settings(_game.settings_path) == _game.get_quality_id(), "разрешение не стёрло профиль качества")
    _check(not FileAccess.file_exists(_game.save_path), "смена разрешения не создаёт слот сохранения")

    _check(not _game.set_resolution(Vector2i(100, 100)), "недопустимое разрешение отвергнуто")
    _check(_game.get_resolution() == Vector2i(1920, 1080), "после отказа разрешение не изменилось")

    _game.set_fullscreen(true, true)
    await process_frame
    _check(_game.is_fullscreen(), "set_fullscreen(true) включил режим")
    _check(Vector2i(window.get_visible_rect().size) == Vector2i(1920, 1080), "в полном экране viewport остаётся разрешением отрисовки")
    var saved_display: Dictionary = Display.load_settings(_game.settings_path)
    _check(saved_display["fullscreen"] == true and saved_display["resolution"] == Vector2i(1920, 1080), "полный экран сохранён без потери разрешения")

    _game.set_fullscreen(false, true)
    await process_frame
    _check(not _game.is_fullscreen(), "set_fullscreen(false) выключил режим")
    _check(window.size == Vector2i(1920, 1080), "возврат в окно восстанавливает размер")

    _check(int(_game.player.hp) == hp_before_display and int(_game.wolf.hp) == wolf_before_display and int(_game.kills) == kills_before_display, "смена режима не меняет HP/врагов/kills")

    # Выбор в меню — тот же путь, что у игрока.
    hud.sync_display_ui()
    _check(hud.fullscreen_check.button_pressed == false, "галочка отражает оконный режим")
    var index_1080: int = -1
    for i in range(hud.resolution_option.item_count):
        if hud.resolution_option.get_item_metadata(i) == Vector2i(1920, 1080):
            index_1080 = i
    _check(index_1080 >= 0, "в меню есть пункт 1920×1080")
    hud.resolution_option.select(index_1080)
    hud.resolution_option.item_selected.emit(index_1080)
    _check(_game.get_resolution() == Vector2i(1920, 1080), "выбор разрешения в меню применяется")
    hud.fullscreen_check.set_pressed_no_signal(false)
    hud.fullscreen_check.toggled.emit(true)
    _check(_game.is_fullscreen(), "галочка полного экрана включает режим")
    hud.fullscreen_check.toggled.emit(false)
    _check(not _game.is_fullscreen(), "снятие галочки возвращает оконный режим")

    print("--- автосохранение и выход из игры в сцене и меню ---")
    _check(_game.is_autosave_enabled(), "по умолчанию автосохранение включено")
    _check(hud.autosave_check != null and hud.quit_button != null, "в паузе есть галочка автосохранения и кнопка выхода")
    _check(hud.quit_button.pressed.get_connections().size() > 0, "кнопка выхода подключена к обработчику")
    _check(hud.autosave_check.button_pressed == true, "галочка отражает включённое автосохранение")
    _check(hud.autosave_note_label != null and hud.autosave_note_label.text.length() > 10, "есть пояснение автосохранения")

    var autosave_file: String = _game.autosave_path
    DirAccess.remove_absolute(ProjectSettings.globalize_path(autosave_file))
    _game.player.hp = 42
    _game.prepare_quit()
    _check(FileAccess.file_exists(autosave_file), "выход при включённом автосохранении пишет отдельный слот")
    var auto_snapshot: Dictionary = SaveSystem.load_file(autosave_file)
    _check(auto_snapshot["ok"] and int(auto_snapshot["data"]["player"]["hp"]) == 42, "автосейв выхода содержит текущее состояние")
    _check(not FileAccess.file_exists(_game.save_path), "автосейв выхода не трогает ручной слот")

    # Выключение через меню — тот же путь, что у игрока.
    hud.autosave_check.set_pressed_no_signal(false)
    hud.autosave_check.toggled.emit(false)
    _check(not _game.is_autosave_enabled(), "галочка выключает автосохранение")
    _check(GameOptions.load_settings(_game.settings_path)["autosave"] == false, "выключение сохранено в settings.cfg")
    _check(Quality.load_settings(_game.settings_path) == _game.get_quality_id() and Display.load_settings(_game.settings_path)["resolution"] == Vector2i(1920, 1080), "автосохранение не стёрло качество и разрешение")
    DirAccess.remove_absolute(ProjectSettings.globalize_path(autosave_file))
    _game.player.hp = 7
    _game.prepare_quit()
    _check(not FileAccess.file_exists(autosave_file), "при выключенном автосохранении выход слот не пишет")

    hud.autosave_check.set_pressed_no_signal(true)
    hud.autosave_check.toggled.emit(true)
    _check(_game.is_autosave_enabled() and GameOptions.load_settings(_game.settings_path)["autosave"] == true, "галочка включает автосохранение обратно")

    # После победы автосейв уже записан — выход не пишет повторно.
    _game.player.hp = 30
    _game.wolf.take_damage(999)
    _check(FileAccess.file_exists(autosave_file) and _game.hud.banner_subtitle.text.contains("Автосейв"), "победа при включённом автосохранении пишет автосейв")
    DirAccess.remove_absolute(ProjectSettings.globalize_path(autosave_file))
    _game.prepare_quit()
    _check(not FileAccess.file_exists(autosave_file), "после победы выход не пишет автосейв повторно")

    _game.queue_free()
    _game = null
    await process_frame
    await process_frame

    # Повторный запуск с тем же settings.cfg должен поднять сохранённый low.
    _game = packed.instantiate()
    _game.save_path = TestSupport.TEST_DIR.path_join("quality_slot.json")
    _game.autosave_path = TestSupport.TEST_DIR.path_join("quality_auto.json")
    _game.settings_path = TestSupport.TEST_DIR.path_join("quality_settings.cfg")
    root.add_child(_game)
    await process_frame
    await process_frame
    _check(_game.get_quality_id() == "low", "после перезапуска подхвачен сохранённый профиль low")
    _check(is_equal_approx(_game.get_viewport().scaling_3d_scale, 0.8), "после перезапуска применён масштаб 3D 0.8×")
    _check(is_equal_approx(float(_game.camera_rig.camera.far), 140.0), "после перезапуска применена дальность камеры 140")
    _check(_game.hud.quality_option.selected == 0, "HUD после перезапуска показывает низкий профиль")
    _check(_game.get_resolution() == Vector2i(1920, 1080) and not _game.is_fullscreen(), "после перезапуска подхвачено сохранённое разрешение и окно")
    _check(_game.get_window().size == Vector2i(1920, 1080), "после перезапуска окно 1920×1080")
    _check(_game.hud.resolution_option.item_count >= 5 and _game.hud.fullscreen_check.button_pressed == false, "HUD отображения после перезапуска синхронизирован")
    _game.queue_free()
    _game = null
    await process_frame
    await process_frame
    _finish()
