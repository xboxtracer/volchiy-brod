extends Node3D
## Главная сцена вертикального среза «Волчий брод — Северный тракт».
## Связывает чанк, героя, волка, камеру, HUD, звук, сохранения и benchmark.
##
## Управление: WASD — движение относительно камеры, Shift — бег, мышь — обзор,
## колесо — дистанция, ЛКМ/J — один удар, F5 — сохранить, F9 — загрузить самый
## свежий валидный слот, R — новый поход после победы/гибели, F3 — FPS,
## Esc — пауза/настройки/освобождение мыши, клик по сцене — вернуть захват.
## XP, уровни, лут, экипировка и квесты в срез не входят.

const Balance = preload("res://scripts/balance.gd")
const WorldChunkScript = preload("res://scripts/world_chunk.gd")
const PlayerScript = preload("res://scripts/player.gd")
const WolfScript = preload("res://scripts/wolf.gd")
const CameraRigScript = preload("res://scripts/camera_rig.gd")
const AudioDirectorScript = preload("res://scripts/audio_director.gd")
const CharacterAnimScript = preload("res://scripts/character_anim.gd")
const HudScript = preload("res://scripts/hud.gd")
const SaveSystem = preload("res://scripts/save_system.gd")
const BenchmarkRunnerScript = preload("res://scripts/benchmark_runner.gd")
const InputActions = preload("res://scripts/input_actions.gd")
const Quality = preload("res://scripts/quality.gd")
const Display = preload("res://scripts/display.gd")
const GameOptions = preload("res://scripts/game_options.gd")
const WC = preload("res://scripts/world_constants.gd")

const DEFAULT_SEED: int = 1337

## Пути слотов настраиваются (например, тестами через user://test_saves/...).
@export var save_path: String = "user://saves/slot_1.json"
@export var autosave_path: String = "user://saves/autosave.json"
@export var settings_path: String = "user://settings.cfg"
@export var world_seed: int = DEFAULT_SEED
## Автоприменение сохранённого режима/разрешения при старте. Тесты, которые сами
## задают размер окна (парные кадры, визуальный плейтест), выключают это.
@export var apply_display_settings: bool = true
## Тестовый полигон с рыцарями: волк не создаётся, вместо него вдоль тропы
## выставляются модели-кандидаты на обход. По умолчанию выключено, чтобы штатный
## срез и тесты (они грузят main.tscn) не менялись; включает сцена
## scenes/showcase.tscn. Волчьи ветки не удалены — только спрятаны за проверкой.
@export var showcase_knights: bool = false
## Свободная поляна: волк не создаётся, а мир (ель, лагерь, тропа, рельеф) остаётся —
## можно спокойно ходить без противника. По умолчанию включён, чтобы штатный срез и
## тесты (они грузят main.tscn) не менялись; выключает сцена scenes/clearing.tscn,
## которую открывает сборка. Волчьи ветки спрятаны за проверкой, не удалены.
@export var spawn_wolf: bool = true
## Полигон показывает только модели, собранные по пайплайну TRELLIS.2 (см. AGENTS.md):
## рыцарь-кандидат, приведённый к 2 м для сравнения формы, и волк в игровом размере
## (до кончиков ушей). Обе фигуры со скелетной анимацией (Idle в цикле): у рыцаря
## 21 кость и те же шесть клипов, что у героя (см. character_anim.gd).
const SHOWCASE_MODELS: Array[String] = [
    "res://assets/models/knight_trellis2_anim.glb",
    "res://assets/models/wolf_trellis2_anim.glb",
]
## Подписи над фигурами (совпадают по порядку с SHOWCASE_MODELS).
const SHOWCASE_LABELS: Array[String] = ["Knight TRELLIS.2", "Wolf TRELLIS.2"]
## Ожидаемая высота каждой фигуры, м: рыцарь приведён к 2 м, волк — в игровом размере.
const SHOWCASE_HEIGHTS: Array[float] = [2.0, 0.935]
## Зазор подписи над макушкой фигуры: текст парит над головой/шлемом.
const SHOWCASE_LABEL_GAP: float = 0.35
const SHOWCASE_START_Z: float = 12.0
const SHOWCASE_SPACING_Z: float = 3.2

var world: Node3D = null
var player: Node3D = null
var wolf: Node3D = null
var camera_rig: Node3D = null
var audio_director: Node = null
var hud: CanvasLayer = null

var kills: int = 0

var _paused: bool = false
var _victory: bool = false
var _game_over: bool = false
var _last_saved_at: float = 0.0
var _benchmark_config: Dictionary = {}
var _benchmark: Node = null
var _quality_id: String = Quality.DEFAULT_PRESET
var _fullscreen: bool = false
var _resolution: Vector2i = Display.DEFAULT_RESOLUTION
var _autosave_enabled: bool = GameOptions.DEFAULT_AUTOSAVE


func _enter_tree() -> void:
    InputActions.ensure()
    _benchmark_config = BenchmarkRunnerScript.parse_args(OS.get_cmdline_user_args())
    var cli_quality: String = Quality.parse_cli_quality(OS.get_cmdline_user_args())
    _quality_id = cli_quality if cli_quality != "" else Quality.load_settings(settings_path)
    _load_display_config()
    _autosave_enabled = bool(GameOptions.load_settings(settings_path)["autosave"])
    if _benchmark_active():
        if _benchmark_config.errors.is_empty():
            BenchmarkRunnerScript.apply_display_config(get_window(), _benchmark_config.size)
    elif apply_display_settings:
        _apply_display(false)


func _ready() -> void:
    _setup_scene()
    Quality.apply(_quality_id, world, camera_rig, get_viewport())
    _wire_signals()
    _start_new_campaign(false)
    if _benchmark_active():
        _start_benchmark()
    else:
        _capture_mouse()
        hud.show_status(_start_status_text(), 5.0)


func _start_status_text() -> String:
    if showcase_knights:
        return "Полигон: обойдите модели — рыцарь Knight TRELLIS.2 и волк Wolf TRELLIS.2."
    return "Северный тракт. Волк ждёт впереди — ЛКМ или J для удара."


## Ставит модели-кандидаты вдоль тропы перед героем: по одной на шаг вглубь.
func _spawn_showcase_knights() -> void:
    var showcase: Node3D = Node3D.new()
    showcase.name = "KnightShowcase"
    add_child(showcase)
    for i in SHOWCASE_MODELS.size():
        var path: String = SHOWCASE_MODELS[i]
        if not ResourceLoader.exists(path):
            push_warning("Showcase model missing: " + path)
            continue
        var packed: PackedScene = load(path)
        if packed == null:
            push_warning("Showcase model failed to load: " + path)
            continue
        var knight: Node3D = packed.instantiate()
        var z: float = SHOWCASE_START_Z - float(i) * SHOWCASE_SPACING_Z
        var x: float = world.path_x(z)
        knight.position = Vector3(x, world.height_at(x, z), z)
        knight.name = "Figure%d" % (i + 1)
        showcase.add_child(knight)
        _add_showcase_label(knight, _showcase_label_text(i, path), _model_height(knight))
        _play_showcase_idle(knight)


## Оживляет фигуру, если в GLB есть скелетная анимация: включает Idle в цикле.
## У статичных моделей AnimationPlayer нет — вызов ничего не делает.
func _play_showcase_idle(knight: Node3D) -> void:
    var anim = CharacterAnimScript.new()
    if anim.attach(knight):
        anim.play(CharacterAnimScript.IDLE, 0.0)


## Имя модели-кандидата для подписи: из SHOWCASE_LABELS, иначе из имени файла.
func _showcase_label_text(index: int, path: String) -> String:
    if index < SHOWCASE_LABELS.size():
        return SHOWCASE_LABELS[index]
    return path.get_file().get_basename()


## Подпись над фигурой: всегда развёрнутый к камере текст с обводкой.
func _add_showcase_label(knight: Node3D, text: String, model_height: float) -> void:
    var label: Label3D = Label3D.new()
    label.name = "NameLabel"
    label.text = text
    label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
    label.font_size = 64
    label.pixel_size = 0.006
    label.outline_size = 14
    label.modulate = Color(1.0, 0.95, 0.74, 1.0)
    label.outline_modulate = Color(0.05, 0.06, 0.08, 0.92)
    label.position = Vector3(0.0, model_height + SHOWCASE_LABEL_GAP, 0.0)
    knight.add_child(label)


## Высота фигуры в её собственных координатах: по объединяющим AABB всех мешей.
func _model_height(node: Node3D) -> float:
    var top: float = 0.0
    for mi in _find_meshes(node):
        if mi.mesh == null:
            continue
        top = maxf(top, (mi.transform * mi.mesh.get_aabb()).end.y)
    return top


func _find_meshes(node: Node) -> Array[MeshInstance3D]:
    var out: Array[MeshInstance3D] = []
    if node is MeshInstance3D:
        out.append(node)
    for child in node.get_children():
        out.append_array(_find_meshes(child))
    return out


func _setup_scene() -> void:
    world = WorldChunkScript.new(world_seed)
    world.quality_id = _quality_id
    world.name = "World"
    add_child(world)

    player = PlayerScript.new()
    player.name = "Player"
    player.world = world
    add_child(player)

    wolf = null
    if spawn_wolf and not showcase_knights:
        wolf = WolfScript.new()
        wolf.name = "Wolf"
        wolf.world = world
        add_child(wolf)

    camera_rig = CameraRigScript.new()
    camera_rig.name = "CameraRig"
    camera_rig.player = player
    camera_rig.world = world
    add_child(camera_rig)
    camera_rig.process_priority = 10

    player.camera_rig = camera_rig
    if wolf != null:
        player.enemy = wolf
        wolf.target = player
    if showcase_knights:
        _spawn_showcase_knights()

    audio_director = AudioDirectorScript.new()
    audio_director.name = "AudioDirector"
    add_child(audio_director)

    hud = HudScript.new()
    hud.name = "HUD"
    add_child(hud)
    hud.setup(self)


func get_quality_id() -> String:
    return _quality_id


## Сменить профиль качества. Настройка хранится отдельно от слотов сохранения.
func set_quality(preset_id: String, persist: bool = true) -> bool:
    if not Quality.is_valid(preset_id):
        return false
    _quality_id = preset_id
    Quality.apply(_quality_id, world, camera_rig, get_viewport())
    if persist and not Quality.save_settings(settings_path, _quality_id):
        if hud != null:
            hud.show_status("Не удалось сохранить выбор качества графики.", 5.0)
    if hud != null:
        hud.sync_quality_ui(_quality_id)
    return true


# ---------------------------------------------------------------------------
# Настройки отображения: полноэкранный режим и разрешение
# ---------------------------------------------------------------------------

func _load_display_config() -> void:
    var saved: Dictionary = Display.load_settings(settings_path)
    _fullscreen = bool(saved["fullscreen"])
    _resolution = saved["resolution"]

    var cli: Dictionary = Display.parse_cli(OS.get_cmdline_user_args())
    for message in cli.get("errors", []):
        push_warning("Display: " + String(message))
    if cli["fullscreen"] != null:
        _fullscreen = bool(cli["fullscreen"])
    if cli["resolution"] != null:
        _resolution = cli["resolution"]
    _resolution = Display.normalize_resolution(_resolution)


## Применить текущие режим и разрешение к окну. persist — записать в settings.cfg.
func _apply_display(persist: bool) -> void:
    Display.apply(get_window(), _fullscreen, _resolution)
    var problems: Array = Display.verify(get_window(), _fullscreen, _resolution)
    if not problems.is_empty():
        push_warning("Display: " + " | ".join(problems))
        if hud != null:
            hud.show_status("Не удалось применить разрешение (%s). Запрошено %s." % [
                " · ".join(problems), Display.label_of(_resolution),
            ], 6.0)
    if persist and not Display.save_settings(settings_path, _fullscreen, _resolution):
        if hud != null:
            hud.show_status("Не удалось сохранить настройки отображения.", 5.0)
    if hud != null:
        hud.sync_display_ui()


func is_fullscreen() -> bool:
    return _fullscreen


func get_resolution() -> Vector2i:
    return _resolution


## Список разрешений для меню: типовые (не больше текущего экрана, если он
## известен) плюс текущее, если оно нестандартное. Список никогда не пуст.
func get_resolution_options() -> Array:
    var screen: Vector2i = DisplayServer.screen_get_size()
    var has_screen: bool = screen.x > 0 and screen.y > 0
    var options: Array = []
    for resolution in Display.RESOLUTIONS:
        var size: Vector2i = resolution
        if not has_screen or (size.x <= screen.x and size.y <= screen.y):
            options.append(size)
    if not options.has(_resolution):
        options.append(_resolution)
    if options.is_empty():
        options.append(Display.DEFAULT_RESOLUTION)
    options.sort_custom(func(a, b): return a.x * a.y < b.x * b.y)
    return options


## Переключить полноэкранный режим. Настройка хранится отдельно от слотов.
func set_fullscreen(value: bool, persist: bool = true) -> void:
    _fullscreen = value
    _apply_display(persist)


## Сменить разрешение. Настройка хранится отдельно от слотов сохранения.
func set_resolution(size: Vector2i, persist: bool = true) -> bool:
    if not Display.is_allowed(size):
        return false
    _resolution = Display.normalize_resolution(size)
    _apply_display(persist)
    return true


# ---------------------------------------------------------------------------
# Игровые опции: автосохранение и выход из игры
# ---------------------------------------------------------------------------

func is_autosave_enabled() -> bool:
    return _autosave_enabled


## Включить/выключить автосохранение. Настройка хранится отдельно от слотов и не
## меняет уже записанные файлы; при следующем событии автосейва запись либо есть,
## либо её нет.
func set_autosave(value: bool, persist: bool = true) -> void:
    _autosave_enabled = value
    if persist and not GameOptions.save_settings(settings_path, _autosave_enabled):
        if hud != null:
            hud.show_status("Не удалось сохранить настройку автосохранения.", 5.0)
    if hud != null:
        hud.sync_autosave_ui()
        hud.show_status("Автосохранение включено." if _autosave_enabled else "Автосохранение выключено.", 3.0)


## Записать отдельный слот автосейва (никогда не трогает ручной слот).
func _write_autosave() -> Dictionary:
    return SaveSystem.save_atomic(autosave_path, capture_snapshot())


## Подготовить выход: сохранить текущий поход в автосейв, если он включён и поход
## идёт. После победы (автосейв уже записан) и после гибели повторно не пишем.
func prepare_quit() -> void:
    if _benchmark_active() or _game_over or not _autosave_enabled:
        return
    _write_autosave()


## Кнопка «Выйти из игры» в паузе: по возможности сохранить и завершить процесс.
func quit_game() -> void:
    if _benchmark_active():
        return
    prepare_quit()
    if audio_director != null:
        audio_director.play_cue("ui_confirm")
    get_tree().quit()


func _wire_signals() -> void:
    player.attack_started.connect(_on_player_attack_started)
    player.attack_hit.connect(_on_player_attack_hit)
    player.damaged.connect(_on_player_damaged)
    player.died.connect(_on_player_died)

    if wolf != null:
        wolf.aggro.connect(_on_wolf_aggro)
        wolf.attack_started.connect(_on_wolf_attack_started)
        wolf.damaged.connect(_on_wolf_damaged)
        wolf.died.connect(_on_wolf_died)


# ---------------------------------------------------------------------------
# Состояние игры и новый поход
# ---------------------------------------------------------------------------

func _start_new_campaign(announce: bool) -> void:
    if int(world.seed_value) != world_seed:
        world.set_seed(world_seed)
    kills = 0
    _victory = false
    _game_over = false

    var start: Vector2 = get_player_start_xz()
    player.reset_state(Balance.WARRIOR_MAX_HP)
    player.place_at(start.x, start.y)
    player.rotation.y = PI  # модель смотрит в +Z; лицом на север (-Z)

    if wolf != null:
        var wolf_start: Vector2 = get_wolf_start_xz()
        wolf.reset_state(wolf_start.x, wolf_start.y, Balance.WOLF_MAX_HP, true)

    camera_rig.reset_view()
    hud.hide_banner()
    if announce:
        hud.show_status("Новый поход. Волк ждёт впереди.", 3.0)


## Публичный новый поход (R после победы/гибели, кнопки, тесты).
func new_campaign() -> void:
    if _paused:
        _set_paused(false, false)
    _start_new_campaign(true)
    if not _benchmark_active():
        _capture_mouse()


func get_player_start_xz() -> Vector2:
    return Vector2(world.path_x(WC.PLAYER_START_Z), WC.PLAYER_START_Z)


func get_wolf_start_xz() -> Vector2:
    return Vector2(world.path_x(WC.WOLF_START_Z) + WC.WOLF_START_SIDE_OFFSET, WC.WOLF_START_Z)


func is_paused() -> bool:
    return _paused


func is_game_over() -> bool:
    return _game_over


func is_victory() -> bool:
    return _victory


# ---------------------------------------------------------------------------
# Пауза и захват мыши
# ---------------------------------------------------------------------------

func toggle_pause() -> void:
    if _benchmark_active():
        return
    _set_paused(not _paused)


func resume_game() -> void:
    if _paused:
        _set_paused(false)


func _set_paused(value: bool, with_sound: bool = true) -> void:
    if _paused == value:
        return
    _paused = value
    if _paused:
        get_tree().paused = true
        hud.show_pause(true)
        Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
    else:
        get_tree().paused = false
        hud.show_pause(false)
        if not _game_over:
            _capture_mouse()
    if with_sound and audio_director != null:
        audio_director.play_cue("ui_click")


func _capture_mouse() -> void:
    if _benchmark_active() or _paused:
        return
    Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


func _benchmark_active() -> bool:
    return bool(_benchmark_config.get("benchmark", false))


func toggle_fps_panel() -> bool:
    return hud.toggle_fps()


func set_bus_volume(bus_name: String, value: float) -> void:
    if audio_director != null:
        audio_director.set_bus_slider(bus_name, value)


func _unhandled_input(event: InputEvent) -> void:
    if _benchmark_active() or _paused:
        return

    if event is InputEventMouseButton:
        var mouse_event: InputEventMouseButton = event
        if mouse_event.pressed and mouse_event.button_index == MOUSE_BUTTON_LEFT and Input.mouse_mode != Input.MOUSE_MODE_CAPTURED:
            if not _game_over:
                _capture_mouse()
                get_viewport().set_input_as_handled()
            return

    if event.is_action_pressed("quick_save"):
        quick_save()
        get_viewport().set_input_as_handled()
    elif event.is_action_pressed("quick_load"):
        quick_load()
        get_viewport().set_input_as_handled()
    elif event.is_action_pressed("toggle_fps"):
        toggle_fps_panel()
        get_viewport().set_input_as_handled()
    elif event.is_action_pressed("restart"):
        if _game_over:
            new_campaign()
            get_viewport().set_input_as_handled()


# ---------------------------------------------------------------------------
# Сохранение и загрузка
# ---------------------------------------------------------------------------

func _next_timestamp() -> float:
    var now: float = Time.get_unix_time_from_system()
    var stamp: float = maxf(now, _last_saved_at + 0.001)
    _last_saved_at = stamp
    return stamp


## Снимок только из простых данных (без Node/Resource). Время монотонно растёт.
func capture_snapshot() -> Dictionary:
    var timestamp: float = _next_timestamp()
    return {
        "version": SaveSystem.SAVE_VERSION,
        "seed": int(world.seed_value),
        "saved_at": SaveSystem.iso_from_unix(timestamp),
        "saved_at_unix": timestamp,
        "kills": kills,
        "player": {
            "x": snappedf(player.global_position.x, 0.001),
            "z": snappedf(player.global_position.z, 0.001),
            "hp": int(player.hp),
        },
        "wolf": _capture_wolf_state(),
        "camera_yaw": snappedf(float(camera_rig.yaw), 0.0001),
    }


## Снимок волка. На полигоне волка нет, но ключ сохраняем ради совместимости
## схемы сохранений (загрузка тогда просто не трогает волка).
func _capture_wolf_state() -> Dictionary:
    if wolf == null:
        return {"state": "alive", "x": 0.0, "z": 0.0, "hp": Balance.WOLF_MAX_HP}
    return {
        "state": "dead" if bool(wolf.dead) else "alive",
        "x": snappedf(wolf.global_position.x, 0.001),
        "z": snappedf(wolf.global_position.z, 0.001),
        "hp": int(wolf.hp),
    }


## F5: слот 1 (user://saves/slot_1.json). При ошибке — статус и false.
func quick_save() -> bool:
    if _benchmark_active():
        return false
    if bool(player.dead):
        hud.show_status("Герой погиб — сохранение недоступно. R — новый поход.", 4.0)
        audio_director.play_cue("ui_deny")
        return false
    var snapshot: Dictionary = capture_snapshot()
    var result: Dictionary = SaveSystem.save_atomic(save_path, snapshot)
    if bool(result.get("ok", false)):
        hud.show_status("Сохранено: слот 1 · " + _time_from_iso(String(snapshot["saved_at"])), 4.0)
        audio_director.play_cue("ui_confirm")
        return true
    hud.show_status("Не удалось сохранить: " + String(result.get("message", "неизвестная ошибка")), 6.0)
    audio_director.play_cue("ui_deny")
    return false


## F9: самый свежий валидный слот среди slot_1 и autosave.
func quick_load() -> bool:
    if _benchmark_active():
        return false
    var result: Dictionary = SaveSystem.load_freshest([save_path, autosave_path])
    return _apply_load_result(result)


## Загрузка конкретного файла (кнопка/тест): primary, при повреждении — .bak.
func load_game_from(path: String) -> bool:
    if _benchmark_active():
        return false
    var result: Dictionary = SaveSystem.load_file(path, true)
    return _apply_load_result(result)


func _apply_load_result(result: Dictionary) -> bool:
    if not bool(result.get("ok", false)):
        var status: String = String(result.get("status", "invalid"))
        hud.show_status(_load_error_text(status), 6.0)
        audio_director.play_cue("ui_deny")
        return false
    if _paused:
        _set_paused(false, false)
    var data: Dictionary = result["data"]
    _apply_snapshot(data)
    _last_saved_at = maxf(_last_saved_at, float(data["saved_at_unix"]))
    var label: String = _slot_label_for_path(String(result.get("path", "")))
    var text: String = "Загружено: " + label
    if bool(result.get("used_backup", false)):
        text += " (резервная копия .bak)"
    if _victory:
        text += " · волк повержен, R — новый поход"
    hud.show_status(text, 5.0)
    audio_director.play_cue("ui_confirm")
    if not _paused:
        _capture_mouse()
    return true


func _apply_snapshot(data: Dictionary) -> void:
    var new_seed: int = int(data["seed"])
    if new_seed != int(world.seed_value):
        world.set_seed(new_seed)
    kills = int(data["kills"])

    var player_data: Dictionary = data["player"]
    player.reset_state(int(player_data["hp"]))
    player.place_at(float(player_data["x"]), float(player_data["z"]))

    var wolf_data: Dictionary = data["wolf"]
    if wolf != null:
        var wolf_alive: bool = String(wolf_data["state"]) == "alive"
        wolf.reset_state(float(wolf_data["x"]), float(wolf_data["z"]), int(wolf_data["hp"]), wolf_alive)

    camera_rig.reset_view()
    var loaded_yaw: float = float(data["camera_yaw"])
    camera_rig.set_yaw(loaded_yaw, true)
    player.rotation.y = loaded_yaw + PI

    _victory = wolf != null and bool(wolf.dead)
    _game_over = _victory
    if _victory:
        hud.show_banner("Волк повержен", "R — новый поход")
    else:
        hud.hide_banner()
    camera_rig.snap()


func _load_error_text(status: String) -> String:
    match status:
        "missing":
            return "Сохранение не найдено."
        "newer_version":
            return "Сохранение создано более новой версией игры — загрузка отменена, старый .bak не используется."
        "invalid":
            return "Сохранение повреждено или не прошло проверку; резервная копия не найдена или тоже повреждена."
        _:
            return "Не удалось загрузить сохранение."


func _slot_label_for_path(path_text: String) -> String:
    if path_text == save_path:
        return "слот 1"
    if path_text == autosave_path:
        return "автосейв"
    return path_text.get_file()


func _time_from_iso(saved_at: String) -> String:
    if saved_at.length() >= 16:
        return saved_at.substr(11, 5)
    return saved_at


# ---------------------------------------------------------------------------
# Сигналы боя и победы
# ---------------------------------------------------------------------------

func _on_player_attack_started() -> void:
    audio_director.play_cue("swing")


func _on_player_attack_hit(_target, _amount) -> void:
    audio_director.play_cue("hit")
    camera_rig.shake(0.09, 0.15)


func _on_player_damaged(_amount, _remaining) -> void:
    audio_director.play_cue("player_hurt")
    camera_rig.shake(0.24, 0.22)


func _on_player_died() -> void:
    _game_over = true
    _victory = false
    audio_director.play_cue("defeat")
    Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
    hud.show_banner("Вы пали", "R — новый поход · F9 — загрузить сохранение")
    hud.show_status("Герой погиб. R — новый поход, F9 — загрузить сохранение.", 7.0)


func _on_wolf_aggro() -> void:
    audio_director.play_cue("wolf_growl")


func _on_wolf_attack_started() -> void:
    audio_director.play_cue("wolf_growl")


func _on_wolf_damaged(_amount, remaining) -> void:
    if int(remaining) > 0:
        audio_director.play_cue("wolf_hurt")


func _on_wolf_died() -> void:
    if _victory:
        return
    _victory = true
    _game_over = true
    kills += 1
    audio_director.play_cue("victory")
    camera_rig.shake(0.16, 0.22)

    var subtitle: String = "R — новый поход"
    if _benchmark_active():
        hud.show_status("Победа в замере.", 2.0)
    elif not _autosave_enabled:
        subtitle = "Автосейв выключен · R — новый поход"
        hud.show_status("Победа! Автосохранение выключено — запись не сделана.", 5.0)
    else:
        var autosave_result: Dictionary = _write_autosave()
        if bool(autosave_result.get("ok", false)):
            subtitle = "Автосейв записан · R — новый поход"
            hud.show_status("Победа! Автосейв записан в отдельный слот.", 5.0)
        else:
            subtitle = "Автосейв не удался · R — новый поход"
            hud.show_status("Победа! Но автосохранение не удалось: " + String(autosave_result.get("message", "ошибка записи")), 7.0)
    hud.show_banner("Волк повержен", subtitle)


# ---------------------------------------------------------------------------
# Benchmark
# ---------------------------------------------------------------------------

func _start_benchmark() -> void:
    _benchmark = BenchmarkRunnerScript.new()
    _benchmark.name = "BenchmarkRunner"
    add_child(_benchmark)
    _benchmark.setup(self, _benchmark_config)
