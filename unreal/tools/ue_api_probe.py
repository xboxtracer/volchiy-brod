"""Разовая разведка Python-API UE: что доступно для PIE и съёмки игрового вида."""

import json
import os

import unreal

OUT = os.environ.get("VB_REPORT", os.path.join(os.environ.get("TEMP", "."), "ue_api.json"))
report = {}


def names(obj, *needles):
    result = {}
    for needle in needles:
        result[needle] = sorted(n for n in dir(obj) if needle in n.lower())
    return result


report["EditorLevelLibrary"] = names(
    unreal.EditorLevelLibrary, "world", "play", "pie", "camera", "actor")
report["LevelEditorSubsystem"] = names(
    unreal.LevelEditorSubsystem, "play", "world", "pie", "camera")
report["AutomationLibrary"] = names(unreal.AutomationLibrary, "shot", "screen", "view")
report["GameplayStatics"] = names(unreal.GameplayStatics, "pawn", "player", "world")
report["has"] = {n: hasattr(unreal, n) for n in (
    "get_editor_subsystem", "EditorActorSubsystem", "VolchiyHero", "PlayerStart",
    "EditorWorldExtension")}

with open(OUT, "w", encoding="utf-8") as handle:
    json.dump(report, handle, indent=2, ensure_ascii=False, default=str)
print(json.dumps(report, ensure_ascii=False, default=str))
