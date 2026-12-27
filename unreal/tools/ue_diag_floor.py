"""Проверка: сетка на земле — это пол/сетка вьюпорта редактора, а не геометрия.

Снимает кадр как есть, затем с выключенными флагами показа Floor/Grid и
сравнивает. Если сетка исчезает — она рисуется редактором (в игре её нет).
"""

import json
import os

import unreal

SHOT_DIR = os.environ.get(
    "VB_SHOT_DIR", os.path.join(os.environ.get("TEMP", "."), "opencode", "ue_shots")
)
CAM_LOC = (-1200.0, -1200.0, 700.0)
CAM_AIM = (600.0, 1800.0, 60.0)
COMMANDS = ("ShowFlag.Floor 0", "ShowFlag.Grid 0")

REPORT = {"steps": [], "errors": []}
_phase = {"state": "warmup", "n": 0, "wait": 0}
_handle = {"value": None}


def _world():
    return unreal.EditorLevelLibrary.get_editor_world()


def _exec(command):
    try:
        world = _world()
        unreal.SystemLibrary.execute_console_command(world, command)
        return "ok: %s" % command
    except Exception as exc:  # noqa: BLE001
        return "<%s: %s>" % (command, exc)


def _set_camera():
    subsystem = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    loc = unreal.Vector(x=CAM_LOC[0], y=CAM_LOC[1], z=CAM_LOC[2])
    aim = unreal.Vector(x=CAM_AIM[0], y=CAM_AIM[1], z=CAM_AIM[2])
    rot = unreal.MathLibrary.find_look_at_rotation(loc, aim)
    try:
        subsystem.set_level_viewport_camera_info(loc, rot)
    except TypeError:
        subsystem.set_level_viewport_camera_info(loc, rot, "LevelEditorViewport")


def _shot(name):
    path = os.path.join(SHOT_DIR, "floor_%s.png" % name)
    unreal.AutomationLibrary.take_high_res_screenshot(
        res_x=1280, res_y=720, filename=path, force_game_view=False
    )
    REPORT["shots"] = REPORT.get("shots", []) + [path]
    unreal.log("[ue_floor] снято %s" % path)


def _finish():
    if _handle["value"] is not None:
        unreal.unregister_slate_post_tick_callback(_handle["value"])
        _handle["value"] = None
    try:
        with open(os.path.join(SHOT_DIR, "ue_diag_floor.json"), "w", encoding="utf-8") as fh:
            json.dump(REPORT, fh, indent=2, ensure_ascii=False, default=str)
    except Exception as exc:  # noqa: BLE001
        REPORT["errors"].append("write: %s" % exc)
    unreal.log("[ue_floor] итог: %s" % json.dumps(REPORT, ensure_ascii=False, default=str)[:2000])
    unreal.SystemLibrary.quit_editor()


def _tick(_delta):
    _phase["n"] += 1
    if _phase["wait"] > 0:
        _phase["wait"] -= 1
        return
    state = _phase["state"]

    if state == "warmup":
        if _phase["n"] < 90:
            return
        _set_camera()
        _phase["state"] = "on"
        _phase["wait"] = 40
        return
    if state == "on":
        _shot("1_on")
        for command in COMMANDS:
            REPORT["steps"].append(_exec(command))
        _phase["state"] = "off"
        _phase["wait"] = 40
        return
    if state == "off":
        _shot("2_off")
        for command in ("ShowFlag.Floor 1", "ShowFlag.Grid 1"):
            REPORT["steps"].append(_exec(command))
        _phase["state"] = "done"
        _phase["wait"] = 60
        return
    _finish()


_handle["value"] = unreal.register_slate_post_tick_callback(_tick)
unreal.log("[ue_floor] старт проверки флагов показа")
