"""Где именно сетка: подмена материала рельефа и удаление поверхностей.

Один прогон редактора:
  1_both        — как есть;
  2_terrain_red — рельефу красный (и читаем материалы соседей: не «протёк» ли он);
  3_no_far      — дальняя земля удалена;
  4_no_terrain  — удалён и рельеф.

Карта не сохраняется, так что разрушения временные.
"""

import json
import os

import unreal

SHOT_DIR = os.environ.get(
    "VB_SHOT_DIR", os.path.join(os.environ.get("TEMP", "."), "opencode", "ue_shots")
)
CAM_LOC = (-1200.0, -1200.0, 700.0)
CAM_AIM = (600.0, 1800.0, 60.0)
TERRAIN_MAT = "/Game/World/M_TerrainVertexColor"
RED_MAT = "/Game/World/M_DiagRed"
WATCH = ("VolchiyTerrain", "FarGround", "ridge_0", "fir_10")

REPORT = {"steps": [], "materials": {}, "errors": []}
_phase = {"state": "warmup", "n": 0, "wait": 0}
_handle = {"value": None}


def _find(label):
    for actor in unreal.EditorLevelLibrary.get_all_level_actors():
        if str(actor.get_actor_label()) == label:
            return actor
    return None


def _material_of(label):
    actor = _find(label)
    if actor is None:
        return "<нет актёра>"
    for how in ("terrain", "static_mesh_component"):
        try:
            mesh = actor.get_editor_property(how)
        except Exception:  # noqa: BLE001
            continue
        if mesh is None:
            continue
        try:
            material = mesh.get_material(0)
            return "<none>" if material is None else material.get_path_name()
        except Exception as exc:  # noqa: BLE001
            return "<%s>" % exc
    return "<нет компонента>"


def _snapshot():
    return {label: _material_of(label) for label in WATCH}


def _assign_terrain(path):
    actor = _find("VolchiyTerrain")
    material = unreal.EditorAssetLibrary.load_asset(path)
    if actor is None or material is None:
        return "нет актёра или материала"
    actor.get_editor_property("terrain").set_material(0, material)
    return "VolchiyTerrain <- %s" % path


def _destroy(label):
    actor = _find(label)
    if actor is None:
        return "нет актёра %s" % label
    unreal.EditorLevelLibrary.destroy_actor(actor)
    return "удалён %s" % label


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
    path = os.path.join(SHOT_DIR, "hide_%s.png" % name)
    unreal.AutomationLibrary.take_high_res_screenshot(
        res_x=1280, res_y=720, filename=path, force_game_view=False
    )
    REPORT["shots"] = REPORT.get("shots", []) + [path]
    unreal.log("[ue_hide] снято %s" % path)


def _finish():
    if _handle["value"] is not None:
        unreal.unregister_slate_post_tick_callback(_handle["value"])
        _handle["value"] = None
    try:
        with open(os.path.join(SHOT_DIR, "ue_diag_hide.json"), "w", encoding="utf-8") as fh:
            json.dump(REPORT, fh, indent=2, ensure_ascii=False, default=str)
    except Exception as exc:  # noqa: BLE001
        REPORT["errors"].append("write: %s" % exc)
    unreal.log("[ue_hide] итог: %s" % json.dumps(REPORT, ensure_ascii=False, default=str)[:3000])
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
        _phase["state"] = "both"
        _phase["wait"] = 40
        return
    if state == "both":
        _shot("1_both")
        REPORT["materials"]["before"] = _snapshot()
        _phase["state"] = "terrain_red"
        _phase["wait"] = 40
        return
    if state == "terrain_red":
        REPORT["steps"].append(_assign_terrain(RED_MAT))
        REPORT["wait_after_assign"] = True
        _phase["state"] = "terrain_red_shot"
        _phase["wait"] = 150
        return
    if state == "terrain_red_shot":
        _shot("2_terrain_red")
        REPORT["materials"]["terrain_red"] = _snapshot()
        REPORT["steps"].append(_assign_terrain(TERRAIN_MAT))
        _phase["state"] = "restore"
        _phase["wait"] = 30
        return
    if state == "restore":
        REPORT["materials"]["restored"] = _snapshot()
        REPORT["steps"].append(_destroy("FarGround"))
        _phase["state"] = "no_far"
        _phase["wait"] = 40
        return
    if state == "no_far":
        _shot("3_no_far")
        REPORT["steps"].append(_destroy("VolchiyTerrain"))
        _phase["state"] = "no_terrain"
        _phase["wait"] = 40
        return
    if state == "no_terrain":
        _shot("4_no_terrain")
        _phase["state"] = "done"
        _phase["wait"] = 120
        return
    _finish()


_handle["value"] = unreal.register_slate_post_tick_callback(_tick)
unreal.log("[ue_hide] старт опыта с удалением поверхностей")
