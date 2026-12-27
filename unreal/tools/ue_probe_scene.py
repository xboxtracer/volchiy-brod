"""Точная геометрия сцены: габариты актёров и трассировка лучей.

Отвечает на вопросы без картинок:
  * какие у актёров мировые габариты (рельеф, дальняя земля, хребет);
  * какая именно поверхность видна в центре кадра (по трассировке);
  * какой материал у этой поверхности в слоте 0.
"""

import json
import os

import unreal

SHOT_DIR = os.environ.get(
    "VB_SHOT_DIR", os.path.join(os.environ.get("TEMP", "."), "opencode", "ue_shots")
)
CAM = unreal.Vector(x=-1200.0, y=-1200.0, z=700.0)
AIM = unreal.Vector(x=600.0, y=1800.0, z=60.0)
LABELS = ("VolchiyTerrain", "FarGround", "ridge_0", "ridge_3")

REPORT = {"errors": []}


def _find(label):
    for actor in unreal.EditorLevelLibrary.get_all_level_actors():
        if str(actor.get_actor_label()) == label:
            return actor
    return None


def _bounds(label):
    actor = _find(label)
    if actor is None:
        return {"label": label, "error": "нет актёра"}
    try:
        origin, extent = actor.get_actor_bounds(False)
        return {
            "label": label,
            "origin": [round(origin.x, 1), round(origin.y, 1), round(origin.z, 1)],
            "extent": [round(extent.x, 1), round(extent.y, 1), round(extent.z, 1)],
            "min": [round(origin.x - extent.x, 1), round(origin.y - extent.y, 1),
                    round(origin.z - extent.z, 1)],
            "max": [round(origin.x + extent.x, 1), round(origin.y + extent.y, 1),
                    round(origin.z + extent.z, 1)],
        }
    except Exception as exc:  # noqa: BLE001
        return {"label": label, "error": str(exc)}


def _hit_material(component):
    try:
        material = component.get_material(0)
        return "<none>" if material is None else material.get_path_name()
    except Exception as exc:  # noqa: BLE001
        return "<%s>" % exc


def _trace(name, start, end):
    world = unreal.EditorLevelLibrary.get_editor_world()
    try:
        hit = unreal.SystemLibrary.line_trace_single(
            world, start, end,
            unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True,
            [], unreal.DrawDebugTrace.NONE, True,
        )
    except Exception as exc:  # noqa: BLE001
        return {"name": name, "error": str(exc)}
    actor = hit.get_editor_property("actor") if hit else None
    component = hit.get_editor_property("component") if hit else None
    location = hit.get_editor_property("location") if hit else None
    return {
        "name": name,
        "hit": hit is not None,
        "actor": None if actor is None else str(actor.get_actor_label()),
        "material": None if component is None else _hit_material(component),
        "location": None if location is None else [
            round(location.x, 1), round(location.y, 1), round(location.z, 1)
        ],
    }


def _run_once():
    try:
        _run()
    except Exception as exc:  # noqa: BLE001
        import traceback
        REPORT["errors"].append("run: %s" % traceback.format_exc())
        try:
            with open(os.path.join(SHOT_DIR, "ue_probe_scene.json"), "w",
                      encoding="utf-8") as fh:
                json.dump(REPORT, fh, indent=2, ensure_ascii=False, default=str)
        except Exception:  # noqa: BLE001
            pass
        unreal.log_error("[ue_probe] %s" % exc)
        unreal.SystemLibrary.quit_editor()


def _run():
    REPORT["labels"] = sorted(
        str(a.get_actor_label())
        for a in unreal.EditorLevelLibrary.get_all_level_actors()
    )
    REPORT["bounds"] = [_bounds(label) for label in LABELS]

    delta = AIM - CAM
    traces = []
    for t in (0.05, 0.15, 0.3, 0.5, 0.8, 1.2, 2.0, 4.0):
        point = CAM + delta * t
        traces.append(_trace("t=%.2f" % t, CAM, point))
    # Отдельно вниз, чтобы поймать ближнюю землю под камерой.
    traces.append(_trace("down", CAM, unreal.Vector(x=CAM.x, y=CAM.y, z=-5000.0)))
    REPORT["traces"] = traces

    try:
        with open(os.path.join(SHOT_DIR, "ue_probe_scene.json"), "w", encoding="utf-8") as fh:
            json.dump(REPORT, fh, indent=2, ensure_ascii=False, default=str)
    except Exception as exc:  # noqa: BLE001
        REPORT["errors"].append("write: %s" % exc)
    unreal.log("[ue_probe] %s" % json.dumps(REPORT, ensure_ascii=False, default=str)[:6000])
    unreal.SystemLibrary.quit_editor()


_state = {"n": 0}
_handle = {"value": None}


def _tick(_delta):
    _state["n"] += 1
    if _state["n"] < 90:
        return
    if _handle["value"] is not None:
        unreal.unregister_slate_post_tick_callback(_handle["value"])
        _handle["value"] = None
    _run_once()


_handle["value"] = unreal.register_slate_post_tick_callback(_tick)
unreal.log("[ue_probe] ждём редактор")
