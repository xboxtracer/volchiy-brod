"""Решающий опыт: на какой поверхности сетка и откуда она.

Панели (одна камера, редактор, RHI):
  a_base        — как есть;
  b_no_far      — дальняя земля скрыта;
  c_terrain_gray— рельефу выдан ровный серый материал /Engine/BasicShapes/BasicShapeMaterial;
  d_far_gray    — рельефу возвращён M_TerrainVertexColor, дальней земле и хребтам — серый.

Если сетка исчезает на c — её рисует рельеф (материал/тени). Если на b — дальняя
земля. Если остаётся всюду — сетка не от материалов.
"""

import json
import os

import unreal

SHOT_DIR = os.environ.get(
    "VB_SHOT_DIR", os.path.join(os.environ.get("TEMP", "."), "opencode", "ue_shots")
)
CAM_LOC = (-1200.0, -1200.0, 700.0)
CAM_AIM = (600.0, 1800.0, 60.0)
GRAY = "/Engine/BasicShapes/BasicShapeMaterial"
TERRAIN_MAT = "/Game/World/M_TerrainVertexColor"
GROUND_MAT = "/Game/World/M_FarGround"

REPORT = {"steps": [], "errors": []}
_phase = {"state": "warmup", "n": 0, "wait": 0}
_handle = {"value": None}


def _find(label):
    for actor in unreal.EditorLevelLibrary.get_all_level_actors():
        if str(actor.get_actor_label()) == label:
            return actor
    return None


def _component(actor, how):
    try:
        return actor.get_editor_property(how)
    except Exception:  # noqa: BLE001
        return None


def _set_actor_material(label, how, path):
    actor = _find(label)
    if actor is None:
        return "нет актёра %s" % label
    material = unreal.EditorAssetLibrary.load_asset(path)
    if material is None:
        return "нет материала %s" % path
    mesh = _component(actor, how)
    if mesh is None:
        return "нет компонента %s.%s" % (label, how)
    try:
        mesh.set_material(0, material)
        return "%s <- %s" % (label, path)
    except Exception as exc:  # noqa: BLE001
        return "<%s>" % exc


def _set_ridge_material(path):
    material = unreal.EditorAssetLibrary.load_asset(path)
    changed = 0
    for actor in unreal.EditorLevelLibrary.get_all_level_actors():
        if str(actor.get_actor_label()).startswith("ridge"):
            mesh = _component(actor, "static_mesh_component")
            if mesh is not None and material is not None:
                mesh.set_material(0, material)
                changed += 1
    return "ridge <- %s (%d)" % (path, changed)


def _hide(label, value):
    actor = _find(label)
    if actor is None:
        return "нет актёра %s" % label
    for method in ("set_actor_hidden", "set_is_temporarily_hidden"):
        fn = getattr(actor, method, None)
        if fn is not None:
            try:
                fn(value)
                return "%s.%s(%s)" % (label, method, value)
            except Exception as exc:  # noqa: BLE001
                last = "%s.%s: %s" % (label, method, exc)
                continue
    for how in ("terrain", "static_mesh_component"):
        mesh = _component(actor, how)
        fn = getattr(mesh, "set_visibility", None) if mesh is not None else None
        if fn is not None:
            try:
                fn(not value, True)
                return "%s.%s.set_visibility(%s)" % (label, how, not value)
            except Exception as exc:  # noqa: BLE001
                last = "%s.%s.set_visibility: %s" % (label, how, exc)
    return last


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
    path = os.path.join(SHOT_DIR, "surf_%s.png" % name)
    unreal.AutomationLibrary.take_high_res_screenshot(
        res_x=1280, res_y=720, filename=path, force_game_view=False
    )
    REPORT["shots"] = REPORT.get("shots", []) + [path]
    unreal.log("[ue_diag] снято %s" % path)


def _finish():
    if _handle["value"] is not None:
        unreal.unregister_slate_post_tick_callback(_handle["value"])
        _handle["value"] = None
    try:
        with open(os.path.join(SHOT_DIR, "ue_diag_surface.json"), "w", encoding="utf-8") as fh:
            json.dump(REPORT, fh, indent=2, ensure_ascii=False, default=str)
    except Exception as exc:  # noqa: BLE001
        REPORT["errors"].append("write: %s" % exc)
    unreal.log("[ue_diag] итог: %s" % json.dumps(REPORT, ensure_ascii=False, default=str)[:4000])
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
        _phase["state"] = "a"
        _phase["wait"] = 30
        return
    if state == "a":
        _shot("a_base")
        REPORT["steps"].append("hide: " + _hide("FarGround", True))
        _phase["state"] = "b"
        _phase["wait"] = 30
        return
    if state == "b":
        _shot("b_no_far")
        REPORT["steps"].append(_set_actor_material("FarGround", "static_mesh_component", GRAY))
        REPORT["steps"].append(_set_actor_material("VolchiyTerrain", "terrain", GRAY))
        _phase["state"] = "c"
        _phase["wait"] = 30
        return
    if state == "c":
        _shot("c_terrain_gray")
        REPORT["steps"].append(_set_actor_material("VolchiyTerrain", "terrain", TERRAIN_MAT))
        REPORT["steps"].append(_set_ridge_material(GRAY))
        REPORT["steps"].append(_set_actor_material("FarGround", "static_mesh_component", GROUND_MAT))
        _phase["state"] = "d"
        _phase["wait"] = 30
        return
    if state == "d":
        _shot("d_far_gray")
        _phase["state"] = "done"
        _phase["wait"] = 240
        return
    _finish()


_handle["value"] = unreal.register_slate_post_tick_callback(_tick)
unreal.log("[ue_diag] старт решающего опыта с поверхностями")
