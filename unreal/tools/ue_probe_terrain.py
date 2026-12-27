"""Проверка свойств рельефа на сохранённой карте (старт героя)."""

import json
import os

import unreal

OUT = os.environ.get("VB_REPORT", os.path.join(os.environ.get("TEMP", "."), "ue_terrain.json"))
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main")

report = {}
for actor in unreal.EditorLevelLibrary.get_all_level_actors():
    if actor.get_class().get_name() != "VolchiyTerrain":
        continue
    props = {}
    for name in ("player_start_godot", "b_has_player_start", "walk_limit_m", "vertex_count"):
        try:
            props[name] = str(actor.get_editor_property(name))
        except Exception as exc:  # noqa: BLE001
            props[name] = "ERR: %s" % exc
    report = {"label": str(actor.get_actor_label()), "props": props}
    try:
        report["obstacle_count"] = actor.get_obstacle_count()
    except Exception:  # noqa: BLE001
        pass

with open(OUT, "w", encoding="utf-8") as handle:
    json.dump(report, handle, indent=2, ensure_ascii=False, default=str)
print(json.dumps(report, ensure_ascii=False, default=str))
