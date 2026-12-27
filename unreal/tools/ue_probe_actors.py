"""Проверка карты: какие актёры и какого класса (ищу PlayerStart)."""

import json
import os

import unreal

OUT = os.environ.get("VB_REPORT", os.path.join(os.environ.get("TEMP", "."), "ue_actors.json"))
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Main")

actors = []
for actor in unreal.EditorLevelLibrary.get_all_level_actors():
    location = actor.get_actor_location()
    actors.append({
        "label": str(actor.get_actor_label()),
        "class": actor.get_class().get_path_name(),
        "loc": [round(location.x, 1), round(location.y, 1), round(location.z, 1)],
    })

report = {
    "total": len(actors),
    "classes": sorted({a["class"] for a in actors}),
    "starts": [a for a in actors if "Start" in a["label"] or "Start" in a["class"]],
    "non_props": [a for a in actors if not any(
        a["label"].startswith(p) for p in ("fir_", "rock_", "campfire_", "ridge_"))],
}
with open(OUT, "w", encoding="utf-8") as handle:
    json.dump(report, handle, indent=2, ensure_ascii=False, default=str)
print(json.dumps(report, ensure_ascii=False, default=str)[:2500])
