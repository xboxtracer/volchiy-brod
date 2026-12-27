"""Диагностика материалов дальней земли и хребтов в редакторе.

Отвечает на вопрос, почему дальняя земля рисуется дефолтной сеткой
WorldGridMaterial, хотя `ue_finalize_level.py` отчитывается об успешном
назначении `M_FarGround`:

1. Печатает фактические материалы компонентов актёров карты.
2. Печатает внутренности материалов M_TerrainVertexColor и M_FarGround.
3. Подменяет материал дальней земли и хребтов на заведомо скомпилированный
   `/Engine/BasicShapes/BasicShapeMaterial` и снимает кадр, затем возвращает
   `M_FarGround` и снимает второй кадр.

Запуск — как у `ue_capture.py`: через `VB_CAPTURE_SCRIPT` и `init_unreal.py`.
"""

import json
import os

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
SHOT_DIR = os.environ.get(
    "VB_SHOT_DIR", os.path.join(os.environ.get("TEMP", "."), "opencode", "ue_shots")
)
ENGINE_MATERIAL = "/Engine/BasicShapes/BasicShapeMaterial"
TERRAIN_MATERIAL = "/Game/World/M_TerrainVertexColor"
GROUND_MATERIAL = "/Game/World/M_FarGround"

REPORT = {"steps": [], "errors": []}

_phase = {"state": "warmup", "n": 0, "wait": 0}
_handle = {"value": None}


def _ni(obj):
    """Имена полей объекта, о которых вообще стоит знать."""
    keys = ("used_with", "shading", "blend", "two_sided", "transluc", "constant")
    out = []
    for name in dir(obj):
        if name.startswith("_"):
            continue
        if any(k in name for k in keys):
            try:
                out.append("%s=%r" % (name, getattr(obj, name)))
            except Exception as exc:  # noqa: BLE001
                out.append("%s=<%s>" % (name, exc))
    return out


def _describe_material(path):
    material = unreal.EditorAssetLibrary.load_asset(path)
    info = {"path": path, "loaded": material is not None}
    if material is None:
        return info
    info["class"] = type(material).__name__
    info["flags"] = _ni(material)
    try:
        expressions = material.get_editor_property("expressions")
        described = []
        for expr in expressions or []:
            item = {"class": type(expr).__name__}
            for prop in ("r", "g", "b", "constant"):
                try:
                    item[prop] = repr(expr.get_editor_property(prop))
                except Exception:  # noqa: BLE001
                    pass
            described.append(item)
        info["expressions"] = described
    except Exception as exc:  # noqa: BLE001
        info["expressions_error"] = str(exc)
    try:
        info["stats"] = unreal.MaterialEditingLibrary.get_statistics(material)
    except Exception as exc:  # noqa: BLE001
        info["stats_error"] = str(exc)
    return info


def _component_material(actor):
    try:
        mesh = actor.static_mesh_component
        if mesh is None:
            return "<no static_mesh_component>"
        material = mesh.get_material(0)
        return "<none>" if material is None else material.get_path_name()
    except Exception as exc:  # noqa: BLE001
        return "<%s>" % exc


def _collect_actors():
    rows = []
    for actor in unreal.EditorLevelLibrary.get_all_level_actors():
        label = str(actor.get_actor_label())
        if label in ("FarGround", "VolchiyTerrain") or label.startswith("ridge"):
            rows.append({"label": label, "material": _component_material(actor)})
    return rows


def _targets():
    far, ridges = None, []
    for actor in unreal.EditorLevelLibrary.get_all_level_actors():
        label = str(actor.get_actor_label())
        if label == "FarGround":
            far = actor
        elif label.startswith("ridge"):
            ridges.append(actor)
    return far, ridges


def _assign(path):
    material = unreal.EditorAssetLibrary.load_asset(path)
    if material is None:
        return "нет материала %s" % path
    far, ridges = _targets()
    changed = 0
    if far is not None:
        far.static_mesh_component.set_material(0, material)
        changed += 1
    for actor in ridges:
        actor.static_mesh_component.set_material(0, material)
        changed += 1
    return "материал %s -> %d актёров" % (path, changed)


def _set_camera(location, target):
    subsystem = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    loc = unreal.Vector(x=location[0], y=location[1], z=location[2])
    aim = unreal.Vector(x=target[0], y=target[1], z=target[2])
    rot = unreal.MathLibrary.find_look_at_rotation(loc, aim)
    try:
        subsystem.set_level_viewport_camera_info(loc, rot)
    except TypeError:
        subsystem.set_level_viewport_camera_info(loc, rot, "LevelEditorViewport")


def _shot(name):
    path = os.path.join(SHOT_DIR, "diag_%s.png" % name)
    unreal.AutomationLibrary.take_high_res_screenshot(
        res_x=1280, res_y=720, filename=path, force_game_view=False
    )
    REPORT["shots"] = REPORT.get("shots", []) + [path]
    unreal.log("[ue_diag] снято %s" % path)


def _finish():
    if _handle["value"] is not None:
        unreal.unregister_slate_post_tick_callback(_handle["value"])
        _handle["value"] = None
    out = os.path.join(SHOT_DIR, "ue_diag.json")
    try:
        with open(out, "w", encoding="utf-8") as handle:
            json.dump(REPORT, handle, indent=2, ensure_ascii=False)
    except Exception:  # noqa: BLE001
        pass
    unreal.log("[ue_diag] итог: %s" % json.dumps(REPORT, ensure_ascii=False)[:4000])
    unreal.SystemLibrary.quit_editor()


def _tick(_delta):
    _phase["n"] += 1
    if _phase["state"] == "warmup":
        if _phase["n"] >= 90:
            REPORT["api"] = {
                "material_editing": [
                    n for n in dir(unreal.MaterialEditingLibrary)
                    if not n.startswith("_") and ("input" in n or "stat" in n or "compile" in n)
                ],
                "material_props": [
                    n for n in dir(unreal.Material) if not n.startswith("_")
                ][:80],
            }
            REPORT["actors_before"] = _collect_actors()
            REPORT["materials"] = [
                _describe_material(TERRAIN_MATERIAL),
                _describe_material(GROUND_MATERIAL),
            ]
            REPORT["engine_material"] = _describe_material(ENGINE_MATERIAL)
            _set_camera((-1200.0, -1200.0, 700.0), (600.0, 1800.0, 60.0))
            _phase["state"] = "settle_before"
            _phase["wait"] = 30
        return

    if _phase["state"] == "settle_before":
        if _phase["wait"] > 0:
            _phase["wait"] -= 1
            return
        _shot("our_material")
        REPORT["steps"].append(_assign(ENGINE_MATERIAL))
        REPORT["state_engine"] = _collect_actors()
        _phase["state"] = "settle_engine"
        _phase["wait"] = 30
        return

    if _phase["state"] == "settle_engine":
        if _phase["wait"] > 0:
            _phase["wait"] -= 1
            return
        _shot("engine_material")
        REPORT["steps"].append(_assign(GROUND_MATERIAL))
        REPORT["state_ours"] = _collect_actors()
        _phase["state"] = "settle_after"
        _phase["wait"] = 240
        return

    if _phase["wait"] > 0:
        _phase["wait"] -= 1
        return
    _finish()


_handle["value"] = unreal.register_slate_post_tick_callback(_tick)
unreal.log("[ue_diag] старт диагностики материалов")
