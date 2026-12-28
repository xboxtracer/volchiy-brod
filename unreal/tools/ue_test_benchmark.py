"""Проверка разбора аргументов и метрик замера без запуска окна.

Порт godot/tests/test_benchmark.gd: те же случаи, но на C++-помощниках
`AVolchiyBenchmarkRunner.ParseArgsJson` / `MetricsJson`, которые использует и сам
раннер. Запуск:
    UnrealEditor-Cmd.exe <проект> -run=PythonScript -script=<этот файл> \
        -unattended -nopause -nosplash -nullrhi -stdout
Отчёт — JSON в VB_REPORT (по умолчанию %TEMP%/ue_benchmark_test.json).
"""

import json
import os

import unreal

OUT = os.environ.get("VB_REPORT", os.path.join(os.environ.get("TEMP", "."), "ue_benchmark_test.json"))

checks = []


def check(name, ok, detail=""):
    checks.append({"name": name, "ok": bool(ok), "detail": str(detail)})


def parse(raw):
    return json.loads(unreal.VolchiyBenchmarkRunner.parse_args_json(raw))


def metrics(values):
    return json.loads(unreal.VolchiyBenchmarkRunner.metrics_json([float(v) for v in values]))


def approx(a, b, tol=1e-3):
    return abs(float(a) - float(b)) <= tol


def run():
    # Один медленный кадр из десяти — это и есть самые медленные 1%.
    one_spike = [16.0, 16.0, 16.0, 100.0, 16.0, 16.0, 16.0, 16.0, 16.0, 16.0]
    m = metrics(one_spike)
    check("frames = 10", int(m["frames"]) == 10, m["frames"])
    check("1% — один самый медленный кадр", int(m["low_1pct_frames"]) == 1, m["low_1pct_frames"])
    check("1% low = 10 FPS для кадра 100 мс", approx(m["low_1pct_fps"], 10.0), m["low_1pct_fps"])
    check("avg FPS = 1000 / сумма мс", approx(m["avg_fps"], 1000.0 / 24.4), m["avg_fps"])
    check("max_frame_ms = 100", approx(m["max_frame_ms"], 100.0), m["max_frame_ms"])
    check("p95 по ближайшему рангу для 10 кадров = 100 мс",
          approx(m["p95_frame_ms"], 100.0), m["p95_frame_ms"])
    check("1% low ниже среднего при медленном кадре",
          float(m["low_1pct_fps"]) < float(m["avg_fps"]))

    # Два самых медленных кадра из 200: 50 и 25 мс (1% = ровно 2 кадра).
    two_slow = [10.0] * 198 + [25.0, 50.0]
    m2 = metrics(two_slow)
    check("для 200 кадров 1% = 2 кадра", int(m2["low_1pct_frames"]) == 2, m2["low_1pct_frames"])
    check("1% low = 1000·n/Σ самых медленных мс",
          approx(m2["low_1pct_fps"], 1000.0 * 2.0 / 75.0), m2["low_1pct_fps"])
    check("p95 для двух выбросов из 200 = 10 мс", approx(m2["p95_frame_ms"], 10.0), m2["p95_frame_ms"])
    check("p99 для двух выбросов из 200 = 10 мс", approx(m2["p99_frame_ms"], 10.0), m2["p99_frame_ms"])
    check("1% low ниже avg и для двух медленных кадров",
          float(m2["low_1pct_fps"]) < float(m2["avg_fps"]))

    one_slow_of_99 = [10.0] * 98 + [50.0]
    m4 = metrics(one_slow_of_99)
    check("p99 для одного выброса из 99 = 50 мс (ранг 99)",
          approx(m4["p99_frame_ms"], 50.0), m4["p99_frame_ms"])

    flat = [10.0] * 30
    m3 = metrics(flat)
    check("ровные 10 мс → avg и 1% low = 100 FPS",
          approx(m3["avg_fps"], 100.0) and approx(m3["low_1pct_fps"], 100.0),
          (m3["avg_fps"], m3["low_1pct_fps"]))
    check("медиана = 10 мс", approx(m3["median_frame_ms"], 10.0), m3["median_frame_ms"])

    empty = metrics([])
    check("пустой набор не делит на ноль",
          int(empty["frames"]) == 0 and float(empty["avg_fps"]) == 0.0, empty["frames"])

    parsed = parse("-vbbench -vbbench-seconds=3 -vbbench-output=C:/tmp/out.json")
    check("parse: -vbbench", parsed["benchmark"] is True, parsed["benchmark"])
    check("parse: секунды", approx(parsed["seconds"], 3.0), parsed["seconds"])
    check("parse: output", parsed["output"] == "C:/tmp/out.json", parsed["output"])
    check("parse: screenshot по умолчанию рядом с JSON",
          parsed["screenshot"] == "C:/tmp/out.png", parsed["screenshot"])
    check("parse: валидные аргументы без ошибок", parsed["errors"] == [], parsed["errors"])
    check("parse: исходный размер 1280×720",
          (parsed["width"], parsed["height"]) == (1280, 720), (parsed["width"], parsed["height"]))
    check("parse: HUD включён по умолчанию", int(parsed["hud"]) == 1, parsed["hud"])

    base = "-vbbench -vbbench-output=out.json"
    for raw, expect in [
        ("-vbbench-width=1920 -vbbench-height=1080", (1920, 1080)),
        ("-vbbench-height 1440 -vbbench-width 2560", (2560, 1440)),
        ("-vbbench-width=320", (320, 720)),
        ("-vbbench-height=4320", (1280, 4320)),
    ]:
        sized = parse(base + " " + raw)
        check("размер %s" % (expect,),
              sized["errors"] == [] and (sized["width"], sized["height"]) == expect,
              (sized["width"], sized["height"], sized["errors"]))

    for invalid in ["width", "height=", "width=0", "height=-1", "height=179", "width=7681",
                    "height=4321", "height=7.2", "width=abc", "width=99999999999999999999999"]:
        rejected = parse(base + " -vbbench-" + invalid)
        check("отказ: " + invalid, len(rejected["errors"]) == 1, rejected["errors"])

    gap = parse("-vbbench-width -vbbench-height=1080 " + base)
    check("пропуск значения не поглощает следующий ключ",
          len(gap["errors"]) == 1 and gap["height"] == 1080 and gap["benchmark"] is True,
          (gap["errors"], gap["height"]))

    check("размер сам не включает замер",
          parse("-vbbench-width=1920")["benchmark"] is False)

    bad = parse("-vbbench -vbbench-seconds=0")
    check("секунды вне диапазона — ошибка", len(bad["errors"]) >= 1, bad["errors"])
    missing = parse("-vbbench")
    check("без output — ошибка", len(missing["errors"]) >= 1, missing["errors"])

    hud_off = parse(base + " -vbbench-hud=0")
    check("HUD можно выключить", int(hud_off["hud"]) == 0 and hud_off["errors"] == [], hud_off["hud"])
    hud_bad = parse(base + " -vbbench-hud=2")
    check("HUD: значение вне 0/1 — ошибка", len(hud_bad["errors"]) == 1, hud_bad["errors"])

    for profile in ("low", "medium", "high"):
        prof = parse(base + " -vbbench-quality=" + profile)
        check("профиль качества " + profile,
              prof["errors"] == [] and prof["quality"] == profile, (prof["quality"], prof["errors"]))
    check("профиль качества необязателен",
          parse(base)["quality"] == "", parse(base)["quality"])
    bad_quality = parse(base + " -vbbench-quality=ultra")
    check("неизвестный профиль — ошибка", len(bad_quality["errors"]) == 1, bad_quality["errors"])

    # Значения по умолчанию соответствуют Godot-эталону.
    default_cfg = parse("-vbbench -vbbench-output=out.json")
    check("секунды по умолчанию 15", approx(default_cfg["seconds"], 15.0), default_cfg["seconds"])

    # Суперсэмплинг: окно урезано разрешением монитора — сохраняем пиксельную нагрузку.
    def ss(req_w, req_h, act_w, act_h):
        return float(unreal.VolchiyBenchmarkRunner.supersample_screen_percentage(
            req_w, req_h, act_w, act_h))

    check("суперсэмплинг 1080p←1440p = 133.33%", approx(ss(2560, 1440, 1920, 1080), 133.3333, 0.01),
          ss(2560, 1440, 1920, 1080))
    check("суперсэмплинг 720p←1080p = 150%", approx(ss(1920, 1080, 1280, 720), 150.0, 0.01),
          ss(1920, 1080, 1280, 720))
    check("окно больше запроса — 100%", approx(ss(1280, 720, 1920, 1080), 100.0),
          ss(1280, 720, 1920, 1080))
    check("размеры совпали — 100%", approx(ss(1920, 1080, 1920, 1080), 100.0),
          ss(1920, 1080, 1920, 1080))
    check("битые размеры — 100%",
          approx(ss(0, 0, 1920, 1080), 100.0) and approx(ss(1920, 1080, 0, 0), 100.0),
          (ss(0, 0, 1920, 1080), ss(1920, 1080, 0, 0)))
    check("огромный запрос ограничен 400%", approx(ss(7680, 4320, 320, 180), 400.0),
          ss(7680, 4320, 320, 180))

    # Упаковка: контент, который грузится в рантайме по строковому пути, cooker по ссылкам от
    # карты не видит, и без DirectoriesToAlwaysCook его нет в упакованной сборке — так пропадали
    # меши героя/волка и звук. Держим это под проверкой.
    game_ini = os.path.join(unreal.Paths.project_config_dir(), "DefaultGame.ini")
    try:
        with open(game_ini, "r", encoding="utf-8") as handle:
            ini_text = handle.read()
        check("упаковка: читается DefaultGame.ini", True)
    except OSError as exc:
        ini_text = ""
        check("упаковка: читается DefaultGame.ini", False, str(exc))
    for folder in ("/Game/Models/warrior", "/Game/Models/wolf", "/Game/Audio"):
        check("упаковка: DirectoriesToAlwaysCook %s" % folder,
              ('Path="%s"' % folder) in ini_text)


def main():
    run()
    failed = [c for c in checks if not c["ok"]]
    report = {
        "passed": len(checks) - len(failed),
        "failed": len(failed),
        "checks": checks,
    }
    with open(OUT, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, ensure_ascii=False)
    for item in checks:
        unreal.log("[bench] %s %s %s" % ("ok " if item["ok"] else "FAIL", item["name"], item["detail"]))
    unreal.log("[bench] passed=%d failed=%d" % (report["passed"], report["failed"]))


main()
