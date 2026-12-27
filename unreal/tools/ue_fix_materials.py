"""Починить и проверить материалы сцены.

Гипотеза: у созданных скриптом материалов не выставлен флаг использования
`used_with_static_mesh`, поэтому статические меши (плоскость дальней земли и
конусы-хребты) рисуются дефолтной сеткой WorldGridMaterial, хотя материал в
слоте стоит правильный.

Шаги редактора (RHI):
  1. before            — как есть;
  2. flagfix           — выставлены used_with_static_mesh / instanced_static_meshes,
                          материалы перекомпилированы и сохранены;
  3. terrain_red       — рельефу выдан ярко-красный материал (однозначная метка);
  4. far_red           — дальней земле и хребтам красный, рельефу — родной;
  5. M_DiagRed удаляется, материалы возвращаются на место.
"""

import json
import os

import unreal

SHOT_DIR = os.environ.get(
    "VB_SHOT_DIR", os.path.join(os.environ.get("TEMP", "."), "opencode", "ue_shots")
)
CAM_LOC = (-1200.0, -1200.0, 700.0)
CAM_AIM = (600.0, 1800.0, 60.0)
WORLD_DIR = "/Game/World"
TERRAIN_MAT = WORLD_DIR + "/M_TerrainVertexColor"
GROUND_MAT = WORLD_DIR + "/M_FarGround"
RED_MAT = WORLD_DIR + "/M_DiagRed"

REPORT = {"steps": [], "materials": {}, "errors": []}
_phase = {"state": "warmup", "n": 0, "wait": 0}
_handle = {"value": None}


def _flags(material):
    out = {}
    for name in dir(material):
        if name.startswith("used_with_") or name == "automatically_set_usage_in_editor":
            try:
                out[name] = getattr(material, name)
            except Exception:  # noqa: BLE001
                pass
    return out


def _find(label):
    for actor in unreal.EditorLevelLibrary.get_all_level_actors():
        if str(actor.get_actor_label()) == label:
            return actor
    return None


def _assign(label, how, path):
    actor = _find(label)
    material = unreal.EditorAssetLibrary.load_asset(path)
    if actor is None or material is None:
        return "%s/%s: нет актёра или материала" % (label, path)
    mesh = actor.get_editor_property(how)
    mesh.set_material(0, material)
    return "%s <- %s" % (label, path)


def _fix_usage(path):
    material = unreal.EditorAssetLibrary.load_asset(path)
    if material is None:
        return {"path": path, "error": "не загрузился"}
    before = _flags(material)
    for flag in ("used_with_static_mesh", "used_with_instanced_static_meshes",
                 "used_with_skeletal_mesh"):
        try:
            material.set_editor_property(flag, True)
        except Exception as exc:  # noqa: BLE001
            REPORT["errors"].append("%s.%s: %s" % (path, flag, exc))
    try:
        material.set_editor_property("automatically_set_usage_in_editor", True)
    except Exception as exc:  # noqa: BLE001
        REPORT["errors"].append("%s.auto_usage: %s" % (path, exc))
    unreal.MaterialEditingLibrary.recompile_material(material)
    unreal.EditorAssetLibrary.save_loaded_asset(material)
    after = _flags(material)
    REPORT["materials"][path] = {
        "before_true": [k for k, v in before.items() if v is True],
        "after_true": [k for k, v in after.items() if v is True],
    }
    return {"path": path, "ok": True}


def _make_red():
    path = RED_MAT
    material = unreal.EditorAssetLibrary.load_asset(path)
    created = False
    if material is None:
        factory = unreal.MaterialFactoryNew()
        material = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            "M_DiagRed", WORLD_DIR, unreal.Material, factory
        )
        constant = unreal.MaterialEditingLibrary.create_material_expression(
            material, unreal.MaterialExpressionConstant3Vector, -400, 0
        )
        constant.set_editor_property("constant", unreal.LinearColor(1.0, 0.0, 0.0, 1.0))
        unreal.MaterialEditingLibrary.connect_material_property(
            constant, "", unreal.MaterialProperty.MP_BASE_COLOR
        )
        created = True
    for flag in ("used_with_static_mesh", "used_with_instanced_static_meshes"):
        material.set_editor_property(flag, True)
    unreal.MaterialEditingLibrary.recompile_material(material)
    unreal.EditorAssetLibrary.save_loaded_asset(material)
    return "M_DiagRed готов (создан=%s)" % created


def _ridge_red(path):
    material = unreal.EditorAssetLibrary.load_asset(path)
    changed = 0
    for actor in unreal.EditorLevelLibrary.get_all_level_actors():
        if str(actor.get_actor_label()).startswith("ridge"):
            mesh = actor.get_editor_property("static_mesh_component")
            if mesh is not None and material is not None:
                mesh.set_material(0, material)
                changed += 1
    return "ridge <- %s (%d)" % (path, changed)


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
    path = os.path.join(SHOT_DIR, "fix_%s.png" % name)
    unreal.AutomationLibrary.take_high_res_screenshot(
        res_x=1280, res_y=720, filename=path, force_game_view=False
    )
    REPORT["shots"] = REPORT.get("shots", []) + [path]
    unreal.log("[ue_fix] снято %s" % path)


def _finish():
    if _handle["value"] is not None:
        unreal.unregister_slate_post_tick_callback(_handle["value"])
        _handle["value"] = None
    try:
        with open(os.path.join(SHOT_DIR, "ue_fix_materials.json"), "w", encoding="utf-8") as fh:
            json.dump(REPORT, fh, indent=2, ensure_ascii=False, default=str)
    except Exception as exc:  # noqa: BLE001
        REPORT["errors"].append("write: %s" % exc)
    unreal.log("[ue_fix] итог: %s" % json.dumps(REPORT, ensure_ascii=False, default=str)[:4000])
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
        _phase["state"] = "before"
        _phase["wait"] = 40
        return
    if state == "before":
        _shot("before")
        REPORT["steps"].append(str(_fix_usage(TERRAIN_MAT)))
        REPORT["steps"].append(str(_fix_usage(GROUND_MAT)))
        _phase["state"] = "flagfix"
        _phase["wait"] = 150
        return
    if state == "flagfix":
        _shot("flagfix")
        _phase["state"] = "red"
        _phase["wait"] = 40
        return
    if state == "red":
        REPORT["steps"].append(_make_red())
        REPORT["steps"].append(_assign("VolchiyTerrain", "terrain", RED_MAT))
        _phase["state"] = "terrain_red"
        _phase["wait"] = 150
        return
    if state == "terrain_red":
        _shot("terrain_red")
        REPORT["steps"].append(_assign("VolchiyTerrain", "terrain", TERRAIN_MAT))
        REPORT["steps"].append(_assign("FarGround", "static_mesh_component", RED_MAT))
        REPORT["steps"].append(_ridge_red(RED_MAT))
        _phase["state"] = "far_red"
        _phase["wait"] = 150
        return
    if state == "far_red":
        _shot("far_red")
        REPORT["steps"].append(_assign("FarGround", "static_mesh_component", GROUND_MAT))
        REPORT["steps"].append(_ridge_red(GROUND_MAT))
        _phase["state"] = "done"
        _phase["wait"] = 120
        return
    _finish()


_handle["value"] = unreal.register_slate_post_tick_callback(_tick)
unreal.log("[ue_fix] старт починки и проверки материалов")
