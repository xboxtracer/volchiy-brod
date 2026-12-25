extends RefCounted
## Профили качества графики вертикального среза.
##
## Профиль меняет только визуальные параметры (3D-масштаб, MSAA, тени, туман,
## дальность камеры) и не меняет сохранения, коллизии, баланс или логику боя.
## «Средняя» воспроизводит настройки исходного среза; «Высокая» рассчитана на
## дискретную видеокарту (RTX 3080 и подобные) и должна замеряться отдельно.

const DEFAULT_PRESET: String = "medium"
const ORDER: Array = ["low", "medium", "high"]
const SETTINGS_SECTION: String = "video"
const SETTINGS_KEY: String = "quality"
## Совпадает с project setting directional_shadow/16_bits=true: 32-битный атлас
## заметно снижал FPS на HD 620 даже без включения «Высокой».
const SHADOW_ATLAS_16_BITS: bool = true

const PRESETS: Dictionary = {
    "low": {
        "title": "Низкая",
        "note": "Облегчённый режим: масштаб 3D 0.8×, тени 1024, 2 каскада, дальность 140 м.",
        "render_scale": 0.8,
        "msaa": "off",
        "shadow_atlas": 1024,
        "shadow_splits": 2,
        "shadow_max_distance": 42.0,
        "shadow_split_1": 0.32,
        "shadow_split_2": 0.3,
        "shadow_split_3": 0.55,
        "fog_density": 0.013,
        "camera_far": 140.0,
    },
    "medium": {
        "title": "Средняя",
        "note": "Исходные настройки среза: тени 2048, 2 каскада, 58 м, туман 0.011. 60 FPS на HD 620.",
        "render_scale": 1.0,
        "msaa": "off",
        "shadow_atlas": 2048,
        "shadow_splits": 2,
        "shadow_max_distance": 58.0,
        "shadow_split_1": 0.28,
        "shadow_split_2": 0.3,
        "shadow_split_3": 0.55,
        "fog_density": 0.011,
        "camera_far": 180.0,
    },
    "high": {
        "title": "Высокая",
        "note": "MSAA 2×, тени 4096, 4 каскада, 96 м, дальность 230 м. Для дискретной видеокарты; на HD 620 не включать.",
        "render_scale": 1.0,
        "msaa": "2x",
        "shadow_atlas": 4096,
        "shadow_splits": 4,
        "shadow_max_distance": 96.0,
        "shadow_split_1": 0.12,
        "shadow_split_2": 0.32,
        "shadow_split_3": 0.62,
        "fog_density": 0.009,
        "camera_far": 230.0,
    },
}


static func is_valid(preset_id: String) -> bool:
    return PRESETS.has(preset_id)


static func normalize(preset_id: String) -> String:
    if PRESETS.has(preset_id):
        return preset_id
    return DEFAULT_PRESET


static func get_preset(preset_id: String) -> Dictionary:
    return (PRESETS[normalize(preset_id)] as Dictionary).duplicate(true)


static func title_of(preset_id: String) -> String:
    return String(get_preset(preset_id).get("title", preset_id))


## Разбор `--quality=low|medium|high` и `--quality <id>` из аргументов после `--`.
## Пустая строка — аргумента нет; неизвестное значение даёт предупреждение и medium.
static func parse_cli_quality(args: PackedStringArray) -> String:
    for i in range(args.size()):
        var arg: String = String(args[i])
        var raw: String = ""
        if arg.begins_with("--quality="):
            raw = arg.substr("--quality=".length())
        elif arg == "--quality" and i + 1 < args.size():
            raw = String(args[i + 1])
        else:
            continue
        if is_valid(raw):
            return raw
        push_warning("Quality: неизвестный профиль '%s' — используется %s" % [raw, DEFAULT_PRESET])
        return DEFAULT_PRESET
    return ""


## Применить профиль к уже созданной сцене. Возвращает true при известном профиле.
static func apply(preset_id: String, world, camera_rig, viewport: Viewport = null) -> bool:
    if not is_valid(preset_id):
        return false
    var preset: Dictionary = PRESETS[preset_id] as Dictionary

    if world != null:
        world.set_quality(preset_id)
        # Godot по умолчанию держит directional shadow atlas в 16-битном режиме
        # (rendering/lights_and_shadows/directional_shadow/16_bits=true).
        # true сохраняет исходную точность и скорость; false включал 32-бит и
        # заметно снижал FPS даже на «Средней».
        RenderingServer.directional_shadow_atlas_set_size(int(preset["shadow_atlas"]), SHADOW_ATLAS_16_BITS)

    if camera_rig != null and camera_rig.camera != null:
        camera_rig.camera.far = float(preset["camera_far"])

    if viewport != null:
        viewport.scaling_3d_scale = float(preset["render_scale"])
        viewport.msaa_3d = Viewport.MSAA_2X if String(preset["msaa"]) == "2x" else Viewport.MSAA_DISABLED

    return true


## Переустанавливается и после загрузки слота с другим seed.
static func apply_world(preset_id: String, world) -> void:
    var preset: Dictionary = PRESETS[preset_id]
    world.environment.fog_density = preset.fog_density
    var sun: DirectionalLight3D = world.sun
    sun.directional_shadow_max_distance = preset.shadow_max_distance
    sun.directional_shadow_split_1 = preset.shadow_split_1
    sun.directional_shadow_split_2 = preset.shadow_split_2
    sun.directional_shadow_split_3 = preset.shadow_split_3
    sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS if preset.shadow_splits == 4 else DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS


## Прочитать выбор игрока из отдельного файла настроек (не из слотов сохранения).
static func load_settings(path_text: String) -> String:
    var config: ConfigFile = ConfigFile.new()
    var err: int = config.load(path_text)
    if err != OK:
        return DEFAULT_PRESET
    var raw: String = String(config.get_value(SETTINGS_SECTION, SETTINGS_KEY, DEFAULT_PRESET))
    return normalize(raw)


## Сохранить выбор игрока. Ошибка каталога/записи возвращает false, не бросая.
## Файл настроек общий с режимом отображения: чужие ключи (например, разрешение)
## сохраняются, запись не затирает их.
static func save_settings(path_text: String, preset_id: String) -> bool:
    var config: ConfigFile = ConfigFile.new()
    config.load(path_text)
    config.set_value(SETTINGS_SECTION, SETTINGS_KEY, normalize(preset_id))
    var native_path: String = path_text
    if path_text.begins_with("user://") or path_text.begins_with("res://"):
        native_path = ProjectSettings.globalize_path(path_text)
    elif path_text.is_relative_path():
        native_path = ProjectSettings.globalize_path("user://").path_join(path_text)
    var dir_path: String = native_path.get_base_dir()
    if dir_path != "" and not DirAccess.dir_exists_absolute(dir_path):
        var dir_err: int = DirAccess.make_dir_recursive_absolute(dir_path)
        if dir_err != OK:
            return false
    return config.save(native_path) == OK
