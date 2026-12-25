extends Node
## Автономный benchmark вертикального среза.
##
## Запуск (после --):
##   --benchmark --benchmark-seconds=15
##   --benchmark-output=C:\abs\bench.json --benchmark-screenshot=C:\abs\bench.png
##
## Окно 1280×720 по умолчанию, Compatibility, vsync выключен, 2 с прогрева,
## затем сценарий без GUI-ввода: сближение с волком, движение камеры, удары,
## после победы/гибели — новый поход. Замеряет frame times, пишет JSON и PNG
## через viewport и выходит с кодом 0 только при успехе всех записей.
## Реальные сохранения не читаются и не пишутся.

const Balance = preload("res://scripts/balance.gd")
const Quality = preload("res://scripts/quality.gd")

const WINDOW_SIZE: Vector2i = Vector2i(1280, 720)
const WARMUP_SECONDS: float = 2.0
const MIN_WARMUP_FRAMES: int = 60
const DEFAULT_SECONDS: float = 15.0
const MIN_SECONDS: float = 1.0
const MAX_SECONDS: float = 600.0
const RESTART_DELAY: float = 0.4

var game = null
var config: Dictionary = {}

var _phase: String = "idle"
var _phase_start_usec: int = 0
var _last_usec: int = 0
var _frame_times: PackedFloat64Array = PackedFloat64Array()
var _warmup_frames: int = 0
var _run_frames: int = 0
var _scenario_time: float = 0.0
var _restart_delay: float = 0.0
var _errors: Array = []


# ---------------------------------------------------------------------------
# Разбор аргументов и настройка окна (вызывается из game.gd)
# ---------------------------------------------------------------------------

static func parse_args(raw: PackedStringArray) -> Dictionary:
    var parsed: Dictionary = {
        "benchmark": false,
        "seconds": DEFAULT_SECONDS,
        "size": WINDOW_SIZE,
        "output": "",
        "screenshot": "",
        "errors": [],
    }
    var i: int = 0
    while i < raw.size():
        var arg: String = raw[i]
        if arg == "--benchmark":
            parsed["benchmark"] = true
        elif arg.get_slice("=", 0) in ["--benchmark-width", "--benchmark-height"]:
            var option := arg.get_slice("=", 0)
            var text := _value_after_equals(arg)
            if arg == option and i + 1 < raw.size() and not raw[i + 1].begins_with("--"):
                i += 1
                text = raw[i]
            var axis := 0 if option == "--benchmark-width" else 1
            var minimum := 320 if axis == 0 else 180
            var maximum := 7680 if axis == 0 else 4320
            if text.length() > 4 or not text.is_valid_int() or text.to_int() < minimum or text.to_int() > maximum:
                parsed.errors.append("%s: нужно целое число от %d до %d" % [option, minimum, maximum])
            else:
                parsed.size[axis] = text.to_int()
        elif arg.begins_with("--benchmark-seconds="):
            parsed["seconds"] = _parse_seconds(_value_after_equals(arg), parsed)
        elif arg == "--benchmark-seconds" and i + 1 < raw.size():
            i += 1
            parsed["seconds"] = _parse_seconds(raw[i], parsed)
        elif arg.begins_with("--benchmark-output="):
            parsed["output"] = _value_after_equals(arg)
        elif arg == "--benchmark-output" and i + 1 < raw.size():
            i += 1
            parsed["output"] = raw[i]
        elif arg.begins_with("--benchmark-screenshot="):
            parsed["screenshot"] = _value_after_equals(arg)
        elif arg == "--benchmark-screenshot" and i + 1 < raw.size():
            i += 1
            parsed["screenshot"] = raw[i]
        i += 1

    if bool(parsed["benchmark"]):
        if String(parsed["output"]).strip_edges().is_empty():
            parsed["errors"].append("нужен аргумент --benchmark-output=<абсолютный .json>")
        if String(parsed["screenshot"]).strip_edges().is_empty():
            var output_text: String = String(parsed["output"])
            if output_text != "":
                parsed["screenshot"] = output_text.get_basename() + ".png"
            else:
                parsed["errors"].append("нужен аргумент --benchmark-screenshot=<абсолютный .png>")
    return parsed


static func _value_after_equals(arg: String) -> String:
    var equals_index: int = arg.find("=")
    if equals_index < 0:
        return ""
    return arg.substr(equals_index + 1)


static func _parse_seconds(text: String, parsed: Dictionary) -> float:
    if not text.is_valid_float():
        parsed["errors"].append("--benchmark-seconds: ожидается число, получено '%s'" % text)
        return float(parsed["seconds"])
    var value: float = text.to_float()
    if not is_finite(value) or value < MIN_SECONDS or value > MAX_SECONDS:
        parsed["errors"].append("--benchmark-seconds: допустимо от %s до %s секунд" % [str(MIN_SECONDS), str(MAX_SECONDS)])
        return float(parsed["seconds"])
    return value


static func apply_display_config(window: Window, requested: Vector2i) -> void:
    Engine.max_fps = 0
    window.mode = Window.MODE_WINDOWED
    var screen := DisplayServer.screen_get_size(window.current_screen)
    if requested.x >= screen.x or requested.y >= screen.y:
        window.borderless = true
    # canvas_items иначе оставляет логический viewport 1280×720.
    window.content_scale_size = requested
    window.size = requested
    window.position = DisplayServer.screen_get_position(window.current_screen) + (screen - requested) / 2
    DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)


# ---------------------------------------------------------------------------
# Жизненный цикл
# ---------------------------------------------------------------------------

func setup(p_game, p_config: Dictionary) -> void:
    game = p_game
    config = p_config
    process_mode = Node.PROCESS_MODE_ALWAYS
    _errors = []
    for item in config.get("errors", []):
        _errors.append(String(item))
    _begin.call_deferred()


func _begin() -> void:
    if game == null:
        return
    if not _errors.is_empty():
        _fail_early()
        return
    get_window().size_changed.connect(_on_resize)
    _phase = "warmup"
    _phase_start_usec = Time.get_ticks_usec()
    _last_usec = _phase_start_usec
    _frame_times = PackedFloat64Array()
    _warmup_frames = 0
    _run_frames = 0
    _scenario_time = 0.0
    _restart_delay = 0.0
    _phase = "warmup"


func _on_resize() -> void:
    if _phase == "measure" and _errors.is_empty():
        _errors.append("размер окна изменился во время замера")


func _measure_seconds() -> float:
    return float(config.get("seconds", DEFAULT_SECONDS))


func _process(delta: float) -> void:
    if _phase == "warmup":
        _drive_scenario(delta)
        _run_frames += 1
        var elapsed: float = float(Time.get_ticks_usec() - _phase_start_usec) / 1000000.0
        # После старта окна первые кадры могут занять секунды (компиляция
        # шейдеров/инициализация). Ждём и время, и минимальное число кадров,
        # чтобы этот всплеск не попал в измеряемый участок.
        if elapsed >= WARMUP_SECONDS and _run_frames >= MIN_WARMUP_FRAMES:
            if get_window().size != config.size:
                _errors.append("запрошено %s, размер окна %s" % [config.size, get_window().size])
                _fail_early()
                return
            _warmup_frames = _run_frames
            _phase = "measure"
            _phase_start_usec = Time.get_ticks_usec()
            _last_usec = _phase_start_usec
            _frame_times = PackedFloat64Array()
    elif _phase == "measure":
        _drive_scenario(delta)
        _run_frames += 1
        var now: int = Time.get_ticks_usec()
        var dt_ms: float = float(now - _last_usec) / 1000.0
        _last_usec = now
        _frame_times.append(dt_ms)
        var elapsed: float = float(now - _phase_start_usec) / 1000000.0
        if elapsed >= _measure_seconds():
            _phase = "finish"
            _finish.call_deferred()


# ---------------------------------------------------------------------------
# Сценарий без GUI-ввода
# ---------------------------------------------------------------------------

func _drive_scenario(delta: float) -> void:
    if game == null or not is_instance_valid(game):
        return
    var player = game.player
    var wolf = game.wolf
    var camera_rig = game.camera_rig
    if player == null or wolf == null or camera_rig == null:
        return
    _scenario_time += delta

    if game.is_game_over():
        _release_move_actions()
        _restart_delay -= delta
        if _restart_delay <= 0.0:
            game.new_campaign()
            _restart_delay = RESTART_DELAY
        return
    _restart_delay = RESTART_DELAY

    var dx: float = wolf.global_position.x - player.global_position.x
    var dz: float = wolf.global_position.z - player.global_position.z
    var dist: float = sqrt(dx * dx + dz * dz)

    if dist > 0.001:
        # Камера плавно смотрит на волка и всё время «дышит»: yaw, наклон, дистанция.
        var wanted_yaw: float = atan2(-dx, -dz) + 0.12 * sin(_scenario_time * 1.7)
        camera_rig.yaw = lerp_angle(float(camera_rig.yaw), wanted_yaw, clampf(6.0 * delta, 0.0, 1.0))
        camera_rig.pitch_deg = clampf(16.0 + 6.0 * sin(_scenario_time * 0.9), 8.0, 28.0)
        camera_rig.distance = clampf(7.4 + 1.2 * sin(_scenario_time * 0.6), 5.0, 9.5)

    if dist > Balance.ATTACK_RANGE * 0.82:
        Input.action_press("move_forward")
    else:
        Input.action_release("move_forward")
    if dist > 5.5:
        Input.action_press("sprint")
    else:
        Input.action_release("sprint")

    var sway: float = sin(_scenario_time * 1.1)
    if sway > 0.55:
        Input.action_press("move_right")
        Input.action_release("move_left")
    elif sway < -0.55:
        Input.action_press("move_left")
        Input.action_release("move_right")
    else:
        Input.action_release("move_right")
        Input.action_release("move_left")

    if dist <= Balance.ATTACK_RANGE + 0.3:
        player.try_attack()


func _release_move_actions() -> void:
    for action in ["move_forward", "move_back", "move_left", "move_right", "sprint"]:
        Input.action_release(action)


# ---------------------------------------------------------------------------
# Завершение: метрики, PNG через viewport, JSON, код возврата
# ---------------------------------------------------------------------------

func _finish() -> void:
    _release_move_actions()
    var errors: Array = _errors.duplicate()
    var window: Window = get_window()
    var viewport: Viewport = get_viewport()
    var tree: SceneTree = get_tree()

    if DisplayServer.get_name() != "headless":
        await RenderingServer.frame_post_draw
    else:
        errors.append("headless: изображение viewport для скриншота недоступно")

    var image: Image = null
    var viewport_texture: ViewportTexture = viewport.get_texture()
    if viewport_texture != null:
        image = viewport_texture.get_image()
    if image == null:
        errors.append("viewport.get_texture().get_image() вернул null")
    var screenshot_path: String = _native_path(String(config.get("screenshot", "")))
    var screenshot_actual: Vector2i = Vector2i.ZERO
    var requested: Vector2i = config.size
    if image != null:
        screenshot_actual = image.get_size()
        var png_dir_error: String = _ensure_dir_for(screenshot_path)
        if png_dir_error != "":
            errors.append("скриншот: " + png_dir_error)
        else:
            var png_error: int = image.save_png(screenshot_path)
            if png_error != OK:
                errors.append("не удалось сохранить PNG %s: %s" % [screenshot_path, error_string(png_error)])

    var frames: int = _frame_times.size()
    if frames < 10:
        errors.append("слишком мало измеренных кадров: %d" % frames)
    var metrics: Dictionary = _compute_metrics(_frame_times)
    var measured_duration: float = float(_last_usec - _phase_start_usec) / 1000000.0

    var window_size: Vector2i = window.size
    var visible_size: Vector2 = viewport.get_visible_rect().size
    if window_size != requested or Vector2i(visible_size) != requested or screenshot_actual != requested:
        errors.append("запрошено %s, окно %s, viewport %s, PNG %s" % [requested, window_size, visible_size, screenshot_actual])
    var version_info: Dictionary = Engine.get_version_info()
    var renderer_method: String = RenderingServer.get_current_rendering_method()
    var quality_id: String = "medium"
    if game != null and is_instance_valid(game) and game.has_method("get_quality_id"):
        quality_id = String(game.get_quality_id())

    var doc: Dictionary = {
        "ok": false,
        "errors": errors,
        "timestamp": Time.get_datetime_string_from_system(true) + "Z",
        "engine_version": String(version_info.get("string", "")),
        "os": OS.get_name(),
        "renderer": renderer_method,
        "current_method": renderer_method,
        "rendering_driver": RenderingServer.get_current_rendering_driver_name(),
        "adapter_name": RenderingServer.get_video_adapter_name(),
        "adapter_vendor": RenderingServer.get_video_adapter_vendor(),
        "window": {"width": window_size.x, "height": window_size.y},
        "window_requested": {"width": requested.x, "height": requested.y},
        "viewport": {"width": int(visible_size.x), "height": int(visible_size.y)},
        "quality": quality_id,
        "quality_preset": Quality.get_preset(quality_id),
        "viewport_scaling_3d": viewport.scaling_3d_scale,
        "viewport_msaa_3d": viewport.msaa_3d,
        "screenshot": {
            "path": screenshot_path,
            "width": screenshot_actual.x,
            "height": screenshot_actual.y,
            "actual_viewport_size": [screenshot_actual.x, screenshot_actual.y],
            "resized": false,
        },
        "vsync_disabled": true,
        "warmup_seconds": WARMUP_SECONDS,
        "warmup_frames": _warmup_frames,
        "requested_seconds": _measure_seconds(),
        "scenario": "автономный: сближение с волком, орбита камеры, удары; после победы/гибели — новый поход",
        "low_1pct_definition": "средний FPS по самым медленным 1% кадров: 1000 * n / сумма их мс",
        "p95_definition": "95-й процентиль времени кадра (ближайший ранг)",
    }
    doc.merge(metrics, true)
    doc["measured_duration_seconds"] = measured_duration
    doc["ok"] = errors.is_empty()

    var json_path: String = _native_path(String(config.get("output", "")))
    var json_error: String = _write_json_file(json_path, doc)
    if json_error != "":
        errors.append("JSON: " + json_error)
        doc["errors"] = errors
        doc["ok"] = false
        # Повторная попытка записать хотя бы отчёт об ошибке (если каталог/файл доступен).
        _write_json_file(json_path, doc)

    var exit_code: int = 0 if (errors.is_empty() and json_error == "") else 1
    _phase = "done"
    if exit_code == 0:
        print("BENCHMARK_OK avg_fps=%.2f low_1pct_fps=%.2f p95_frame_ms=%.3f frames=%d duration=%.2f" % [
            float(metrics.get("avg_fps", 0.0)), float(metrics.get("low_1pct_fps", 0.0)),
            float(metrics.get("p95_frame_ms", 0.0)), int(metrics.get("frames", 0)),
            float(metrics.get("duration_seconds", 0.0)),
        ])
        print("BENCHMARK_JSON " + json_path)
        print("BENCHMARK_PNG " + screenshot_path)
    else:
        printerr("BENCHMARK_FAIL " + _errors_text(errors))
        printerr("BENCHMARK_JSON_ATTEMPT " + json_path)
    tree.quit(exit_code)


func _fail_early() -> void:
    _phase = "done"
    printerr("BENCHMARK_FAIL " + _errors_text(_errors))
    var json_path: String = _native_path(String(config.get("output", "")))
    if json_path != "":
        var doc: Dictionary = {
            "ok": false,
            "errors": _errors,
            "engine_version": String(Engine.get_version_info().get("string", "")),
            "timestamp": Time.get_datetime_string_from_system(true) + "Z",
        }
        _write_json_file(json_path, doc)
    get_tree().quit(1)


func _compute_metrics(times: PackedFloat64Array) -> Dictionary:
    var count: int = times.size()
    if count == 0:
        return {
            "frames": 0, "duration_seconds": 0.0, "avg_fps": 0.0, "avg_frame_ms": 0.0,
            "low_1pct_fps": 0.0, "low_1pct_frames": 0, "p95_frame_ms": 0.0,
            "p99_frame_ms": 0.0, "median_frame_ms": 0.0, "max_frame_ms": 0.0, "min_frame_ms": 0.0,
        }
    var sorted: Array = []
    var total_ms: float = 0.0
    for value in times:
        sorted.append(float(value))
        total_ms += float(value)
    sorted.sort()
    var duration_s: float = total_ms / 1000.0
    var avg_fps: float = float(count) / duration_s if duration_s > 0.0 else 0.0
    var worst_count: int = maxi(1, int(floor(float(count) * 0.01)))
    var worst_sum: float = 0.0
    for i in range(worst_count):
        worst_sum += float(sorted[count - 1 - i])
    var low_1pct_fps: float = (1000.0 * float(worst_count) / worst_sum) if worst_sum > 0.0 else 0.0
    var p95_index: int = clampi(int(ceil(0.95 * float(count))) - 1, 0, count - 1)
    var p99_index: int = clampi(int(ceil(0.99 * float(count))) - 1, 0, count - 1)
    var half: int = int(floor(float(count) / 2.0))
    var median_ms: float = float(sorted[half]) if count % 2 == 1 else (float(sorted[half - 1]) + float(sorted[half])) * 0.5
    return {
        "frames": count,
        "duration_seconds": duration_s,
        "avg_fps": avg_fps,
        "avg_frame_ms": total_ms / float(count),
        "low_1pct_fps": low_1pct_fps,
        "low_1pct_frames": worst_count,
        "p95_frame_ms": float(sorted[p95_index]),
        "p99_frame_ms": float(sorted[p99_index]),
        "median_frame_ms": median_ms,
        "max_frame_ms": float(sorted[count - 1]),
        "min_frame_ms": float(sorted[0]),
    }


# ---------------------------------------------------------------------------
# Файловые операции с проверкой ошибок
# ---------------------------------------------------------------------------

func _native_path(path_text: String) -> String:
    if path_text == "":
        return ""
    if path_text.begins_with("user://") or path_text.begins_with("res://"):
        return ProjectSettings.globalize_path(path_text)
    if path_text.is_relative_path():
        return ProjectSettings.globalize_path("res://").path_join(path_text)
    return path_text


func _ensure_dir_for(path_text: String) -> String:
    if path_text == "":
        return "пустой путь"
    var dir_path: String = path_text.get_base_dir()
    if dir_path == "":
        return ""
    if DirAccess.dir_exists_absolute(dir_path):
        return ""
    var dir_error: int = DirAccess.make_dir_recursive_absolute(dir_path)
    if dir_error != OK:
        return "не удалось создать каталог %s: %s" % [dir_path, error_string(dir_error)]
    return ""


func _write_json_file(path_text: String, doc: Dictionary) -> String:
    if path_text == "":
        return "пустой путь вывода JSON"
    var dir_error: String = _ensure_dir_for(path_text)
    if dir_error != "":
        return dir_error
    var file: FileAccess = FileAccess.open(path_text, FileAccess.WRITE)
    if file == null:
        return "не удалось открыть %s: %s" % [path_text, error_string(FileAccess.get_open_error())]
    var stored: bool = file.store_string(JSON.stringify(doc, "  ", false) + "\n")
    file.flush()
    file.close()
    if not stored:
        return "не удалось записать " + path_text
    return ""


func _errors_text(errors: Array) -> String:
    var parts: PackedStringArray = PackedStringArray()
    for item in errors:
        parts.append(String(item))
    return " | ".join(parts)
