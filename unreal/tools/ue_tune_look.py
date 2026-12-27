"""Подбор тона UE под Godot-эталон: снять несколько вариантов свет/экспозиция
в одном сеансе редактора (с RHI) и выбрать ближайший к эталону.

Запускается хостом `Content/Python/init_unreal.py` по переменной `VB_CAPTURE_SCRIPT`
(как `ue_capture.py`). Ракурс — фиксированный «вид от игрока вдоль тракта»
(тот же, что `ue_capture.py:trail_player`), он показывает сразу небо, лес, траву и
тропу, то есть все зоны, по которым сравнивается тон.

Варианты задаются в `VB_TUNE_CANDIDATES` — JSON-массив объектов:
  [{"name":"lock0","min":0,"max":0,"bias":0,"sat":1.0,"contrast":1.0,"gain":[1,1,1]}, ...]
Если переменная не задана, берётся встроенный набор.

Результат: `$VB_SHOT_DIR/ue_tune_<name>.png` и `ue_tune_look.json`.
"""

import json
import math
import os
import sys

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import ue_finalize_level  # noqa: E402

WORLD_JSON = os.environ.get(
    "VB_WORLD_JSON", os.path.join(os.path.dirname(HERE), "Data", "world.json")
)
SHOT_DIR = os.environ.get("VB_SHOT_DIR", os.path.join(os.environ.get("TEMP", "."), "ue_shots"))
RES_X = int(os.environ.get("VB_TUNE_RES_X", "1920"))
RES_Y = int(os.environ.get("VB_TUNE_RES_Y", "1080"))
os.makedirs(SHOT_DIR, exist_ok=True)

DEFAULT_CANDIDATES = [
    {"name": "base", "min": -10, "max": 20, "bias": 0.0},
    {"name": "lock-2", "min": -2, "max": -2, "bias": 0.0},
    {"name": "lock-1", "min": -1, "max": -1, "bias": 0.0},
    {"name": "lock0", "min": 0, "max": 0, "bias": 0.0},
    {"name": "lock1", "min": 1, "max": 1, "bias": 0.0},
    {"name": "lock2", "min": 2, "max": 2, "bias": 0.0},
    {"name": "lock3", "min": 3, "max": 3, "bias": 0.0},
    {"name": "lock1-sat13", "min": 1, "max": 1, "bias": 0.0, "sat": 1.3},
    {"name": "lock1-sat13-contrast", "min": 1, "max": 1, "bias": 0.0, "sat": 1.3, "contrast": 1.06},
    {"name": "lock1-cool-sat12", "min": 1, "max": 1, "bias": 0.0, "sat": 1.2, "gain": [0.96, 1.0, 1.06]},
]


def load_candidates():
    raw = os.environ.get("VB_TUNE_CANDIDATES")
    if not raw:
        return DEFAULT_CANDIDATES
    return json.loads(raw)


CANDIDATES = load_candidates()

REPORT = {"shots": [], "errors": [], "candidates": CANDIDATES}

with open(WORLD_JSON, "r", encoding="utf-8") as _fh:
    WORLD = json.load(_fh)


def ground_height(x, z):
    t = WORLD["terrain"]
    row, step, x0, z0 = t["row"], t["step"], t["x0"], t["z0"]
    heights = t["heights"]
    fx = (x - x0) / step
    fz = (z - z0) / step
    ix = max(0, min(row - 2, int(math.floor(fx))))
    iz = max(0, min(row - 2, int(math.floor(fz))))
    tx = max(0.0, min(1.0, fx - ix))
    tz = max(0.0, min(1.0, fz - iz))

    def h(i, j):
        return heights[j * row + i]

    top = h(ix, iz) * (1 - tx) + h(ix + 1, iz) * tx
    bot = h(ix, iz + 1) * (1 - tx) + h(ix + 1, iz + 1) * tx
    return (top * (1 - tz) + bot * tz) * 100.0


def trail_camera():
    starts = WORLD["starts"]
    px, pz = starts["player"]
    cf = next(p for p in WORLD["props"] if p.get("kind") == "campfire")
    cgx, _cgy, cgz = cf["position"]
    loc = (-pz * 100.0, px * 100.0, ground_height(px, pz) + 200.0)
    aim = (-cgz * 100.0, cgx * 100.0, ground_height(cgx, cgz) + 80.0)
    return loc, aim


CAM = trail_camera()
_phase = {"state": "warmup", "n": 0, "i": 0, "wait": 0}
_handle = {"value": None}
_current_cand = {"value": None}


def pp_actor():
    for actor in unreal.EditorLevelLibrary.get_all_level_actors():
        try:
            if actor.get_actor_label() == "VolchiyPostProcess":
                return actor
        except Exception:  # noqa: BLE001
            continue
    return None


def apply_candidate(cand):
    pp = pp_actor()
    if pp is None:
        raise RuntimeError("нет VolchiyPostProcess на уровне")
    settings = pp.get_editor_property("settings")
    settings.set_editor_property("override_auto_exposure_min_brightness", True)
    settings.set_editor_property("auto_exposure_min_brightness", float(cand.get("min", -10)))
    settings.set_editor_property("override_auto_exposure_max_brightness", True)
    settings.set_editor_property("auto_exposure_max_brightness", float(cand.get("max", 20)))
    settings.set_editor_property("override_auto_exposure_bias", True)
    settings.set_editor_property("auto_exposure_bias", float(cand.get("bias", 0.0)))
    for prop, override, key in (
        ("color_saturation", "override_color_saturation", "sat"),
        ("color_contrast", "override_color_contrast", "contrast"),
    ):
        if key in cand:
            settings.set_editor_property(override, True)
            v = float(cand[key])
            settings.set_editor_property(prop, unreal.Vector4(v, v, v, 1.0))
    if "gain" in cand:
        g = cand["gain"]
        settings.set_editor_property("override_color_gain", True)
        settings.set_editor_property("color_gain", unreal.Vector4(g[0], g[1], g[2], 1.0))
    pp.set_editor_property("settings", settings)


def set_camera(location, target):
    subsystem = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    loc = unreal.Vector(x=location[0], y=location[1], z=location[2])
    aim = unreal.Vector(x=target[0], y=target[1], z=target[2])
    rot = unreal.MathLibrary.find_look_at_rotation(loc, aim)
    try:
        subsystem.set_level_viewport_camera_info(loc, rot)
    except TypeError:
        subsystem.set_level_viewport_camera_info(loc, rot, "LevelEditorViewport")


def take_shot(path):
    lib = getattr(unreal, "AutomationLibrary", None) or getattr(
        unreal, "AutomationBlueprintFunctionLibrary", None
    )
    lib.take_high_res_screenshot(res_x=RES_X, res_y=RES_Y, filename=path, force_game_view=False)


def finish():
    if _handle["value"] is not None:
        unreal.unregister_slate_post_tick_callback(_handle["value"])
        _handle["value"] = None
    out = os.path.join(SHOT_DIR, "ue_tune_look.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(REPORT, fh, indent=2, ensure_ascii=False, default=str)
    unreal.log("[ue_tune] готово: %s" % json.dumps(REPORT, ensure_ascii=False)[:1500])
    unreal.SystemLibrary.quit_editor()


def hide_editor_grid():
    for command in ("ShowFlag.Floor 0", "ShowFlag.Grid 0"):
        try:
            unreal.SystemLibrary.execute_console_command(
                unreal.EditorLevelLibrary.get_editor_world(), command
            )
        except Exception as exc:  # noqa: BLE001
            REPORT["errors"].append("console %s: %s" % (command, exc))


def tick(_delta):
    _phase["n"] += 1
    state = _phase["state"]

    if state == "warmup":
        if _phase["n"] >= 90:
            try:
                REPORT["finalize"] = ue_finalize_level.run()
            except Exception as exc:  # noqa: BLE001
                REPORT["errors"].append("finalize: %s" % exc)
            hide_editor_grid()
            _phase["state"] = "apply"
            _phase["i"] = -1
            _phase["wait"] = 30
        return

    if state == "apply":
        # применяем вариант и даём экспозиции сойтись (авто — ~1.5 с, фикс — мгновенно)
        if _phase["wait"] > 0:
            _phase["wait"] -= 1
            return
        _phase["i"] += 1
        if _phase["i"] >= len(CANDIDATES):
            _phase["state"] = "settle"
            _phase["wait"] = 300
            return
        cand = CANDIDATES[_phase["i"]]
        _current_cand["value"] = cand
        try:
            apply_candidate(cand)
            set_camera(CAM[0], CAM[1])
        except Exception as exc:  # noqa: BLE001
            REPORT["errors"].append("%s: %s" % (cand.get("name"), exc))
            unreal.log_error("[ue_tune] apply %s: %s" % (cand.get("name"), exc))
        _phase["wait"] = 90 if float(cand.get("min", -10)) != float(cand.get("max", 20)) else 5
        _phase["state"] = "snap"
        return

    if state == "snap":
        if _phase["wait"] > 0:
            _phase["wait"] -= 1
            return
        cand = _current_cand["value"]
        path = os.path.join(SHOT_DIR, "ue_tune_%s.png" % cand["name"])
        try:
            set_camera(CAM[0], CAM[1])
            take_shot(path)
            REPORT["shots"].append({"name": cand["name"], "path": path, "cand": cand})
            unreal.log("[ue_tune] снято %s" % cand["name"])
        except Exception as exc:  # noqa: BLE001
            REPORT["errors"].append("%s: %s" % (cand.get("name"), exc))
            unreal.log_error("[ue_tune] snap %s: %s" % (cand.get("name"), exc))
        _phase["wait"] = 30
        _phase["state"] = "apply"
        return

    if _phase["wait"] > 0:
        _phase["wait"] -= 1
        return
    finish()


_handle["value"] = unreal.register_slate_post_tick_callback(tick)
unreal.log("[ue_tune] вариантов: %d" % len(CANDIDATES))
