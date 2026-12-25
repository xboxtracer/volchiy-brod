extends SceneTree
## Проверка метрик и разбора аргументов benchmark без запуска окна.
## Запуск: godot --headless --path godot --script res://tests/test_benchmark.gd

const BenchmarkRunner = preload("res://scripts/benchmark_runner.gd")

var _checks: int = 0
var _failures: Array = []


func _initialize() -> void:
    _run.call_deferred()


func _check(condition: bool, label: String) -> void:
    _checks += 1
    if condition:
        print("  ok  " + label)
    else:
        _failures.append(label)
        printerr("  FAIL " + label)


func _run() -> void:
    print("=== test_benchmark: метрики и аргументы ===")
    var runner = BenchmarkRunner.new()

    # Один медленный кадр из десяти — это и есть самые медленные 1%.
    var one_spike: PackedFloat64Array = PackedFloat64Array([16.0, 16.0, 16.0, 100.0, 16.0, 16.0, 16.0, 16.0, 16.0, 16.0])
    var m: Dictionary = runner._compute_metrics(one_spike)
    _check(int(m["frames"]) == 10, "frames = 10")
    _check(int(m["low_1pct_frames"]) == 1, "1% — один самый медленный кадр")
    _check(absf(float(m["low_1pct_fps"]) - 10.0) < 0.001, "1% low = 10 FPS для кадра 100 мс")
    _check(absf(float(m["avg_fps"]) - 1000.0 / 24.4) < 0.001, "avg FPS = 1000 / сумма мс")
    _check(absf(float(m["max_frame_ms"]) - 100.0) < 0.001, "max_frame_ms = 100")
    _check(absf(float(m["p95_frame_ms"]) - 100.0) < 0.001, "p95 по ближайшему рангу для 10 кадров = 100 мс")
    _check(float(m["low_1pct_fps"]) < float(m["avg_fps"]), "1% low ниже среднего при медленном кадре")

    # Два самых медленных кадра из 200: 50 и 25 мс (1% = ровно 2 кадра).
    var two_slow: PackedFloat64Array = PackedFloat64Array()
    for i in range(198):
        two_slow.append(10.0)
    two_slow.append(25.0)
    two_slow.append(50.0)
    var m2: Dictionary = runner._compute_metrics(two_slow)
    _check(int(m2["low_1pct_frames"]) == 2, "для 200 кадров 1% = 2 кадра")
    _check(absf(float(m2["low_1pct_fps"]) - 1000.0 * 2.0 / 75.0) < 0.001, "1% low = 1000·n/Σ самых медленных мс")
    _check(absf(float(m2["p95_frame_ms"]) - 10.0) < 0.001, "p95 для двух выбросов из 200 = 10 мс")
    _check(absf(float(m2["p99_frame_ms"]) - 10.0) < 0.001, "p99 для двух выбросов из 200 = 10 мс")
    _check(float(m2["low_1pct_fps"]) < float(m2["avg_fps"]), "1% low ниже avg и для двух медленных кадров")

    var one_slow_of_99: PackedFloat64Array = PackedFloat64Array()
    for i in range(98):
        one_slow_of_99.append(10.0)
    one_slow_of_99.append(50.0)
    var m4: Dictionary = runner._compute_metrics(one_slow_of_99)
    _check(absf(float(m4["p99_frame_ms"]) - 50.0) < 0.001, "p99 для одного выброса из 99 = 50 мс (ранг 99)")

    # Ровные кадры: все метрики сходятся к 100 FPS.
    var flat: PackedFloat64Array = PackedFloat64Array()
    for i in range(30):
        flat.append(10.0)
    var m3: Dictionary = runner._compute_metrics(flat)
    _check(absf(float(m3["avg_fps"]) - 100.0) < 0.001 and absf(float(m3["low_1pct_fps"]) - 100.0) < 0.001, "ровные 10 мс → avg и 1% low = 100 FPS")
    _check(absf(float(m3["median_frame_ms"]) - 10.0) < 0.001, "медиана = 10 мс")

    var empty: Dictionary = runner._compute_metrics(PackedFloat64Array())
    _check(int(empty["frames"]) == 0 and float(empty["avg_fps"]) == 0.0, "пустой набор не делит на ноль")

    var parsed: Dictionary = BenchmarkRunner.parse_args(PackedStringArray([
        "--benchmark", "--benchmark-seconds=3", "--benchmark-output=C:/tmp/out.json",
    ]))
    _check(bool(parsed["benchmark"]), "parse_args: --benchmark")
    _check(absf(float(parsed["seconds"]) - 3.0) < 0.001, "parse_args: секунды")
    _check(String(parsed["output"]) == "C:/tmp/out.json", "parse_args: output")
    _check(String(parsed["screenshot"]) == "C:/tmp/out.png", "parse_args: screenshot по умолчанию рядом с JSON")
    _check((parsed["errors"] as Array).is_empty(), "parse_args: валидные аргументы без ошибок")
    _check(parsed.size == Vector2i(1280, 720), "исходный размер")
    var base := PackedStringArray(["--benchmark", "--benchmark-output=out.json"])
    for spec in [
        [["--benchmark-width=1920", "--benchmark-height=1080"], Vector2i(1920, 1080)],
        [["--benchmark-height", "1440", "--benchmark-width", "2560"], Vector2i(2560, 1440)],
        [["--benchmark-width=320"], Vector2i(320, 720)],
        [["--benchmark-height=4320"], Vector2i(1280, 4320)],
    ]:
        var sized := BenchmarkRunner.parse_args(base + PackedStringArray(spec[0]))
        _check(sized.errors.is_empty() and sized.size == spec[1], "размер %s" % spec[1])
    for invalid in ["width", "height=", "width=0", "height=-1", "height=179", "width=7681", "height=4321", "height=7.2", "width=abc", "width=99999999999999999999999"]:
        var rejected := BenchmarkRunner.parse_args(base + PackedStringArray(["--benchmark-" + invalid]))
        _check(rejected.errors.size() == 1, "отказ: " + invalid)
    var gap := BenchmarkRunner.parse_args(PackedStringArray(["--benchmark-width", "--benchmark-height=1080"]) + base)
    _check(gap.errors.size() == 1 and gap.size.y == 1080 and gap.benchmark, "пропуск не поглощает следующий ключ")
    _check(not BenchmarkRunner.parse_args(PackedStringArray(["--benchmark-width=1920"])).benchmark, "размер сам не включает замер")

    var bad: Dictionary = BenchmarkRunner.parse_args(PackedStringArray(["--benchmark", "--benchmark-seconds=0"]))
    _check((bad["errors"] as Array).size() >= 1, "parse_args: секунды вне диапазона — ошибка")
    var missing: Dictionary = BenchmarkRunner.parse_args(PackedStringArray(["--benchmark"]))
    _check((missing["errors"] as Array).size() >= 1, "parse_args: без output — ошибка")

    runner.free()
    if _failures.is_empty():
        print("Проверок: %d, провалов: 0" % _checks)
        print("TEST_BENCHMARK ok")
        quit(0)
    else:
        print("Проверок: %d, провалов: %d" % [_checks, _failures.size()])
        print("TEST_BENCHMARK FAIL")
        quit(1)
