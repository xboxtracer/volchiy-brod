"""Inspect imported /Game/Models assets: classes, skeletons, bones, animations.

Writes a JSON report (VB_INSPECT_REPORT) and prints a compact summary.
Also records which bone/animation APIs exist in this engine build, so later
scripts can rely on names that actually work.
"""

import collections
import json
import os

import unreal

ROOT = os.environ.get("VB_INSPECT_ROOT", "/Game/Models")
REPORT_PATH = os.environ.get(
    "VB_INSPECT_REPORT",
    os.path.join(os.environ.get("TEMP", r"C:\Windows\Temp"), "ue_inspect_report.json"),
)


def call(obj, name, *args):
    """Call obj.name(*args) if it exists; return None if missing, 'ERR:...' on failure."""
    fn = getattr(obj, name, None)
    if not callable(fn):
        return None
    try:
        return fn(*args)
    except Exception as exc:  # noqa: BLE001
        return "ERR:%s" % exc


def bone_names(obj):
    names = call(obj, "get_bone_names")
    if names and not (isinstance(names, str) and names.startswith("ERR")):
        return [str(n) for n in names]
    fn = getattr(obj, "get_bone_name", None)
    if callable(fn):
        out = []
        for i in range(1024):
            value = call(obj, "get_bone_name", i)
            if value is None or (isinstance(value, str) and value.startswith("ERR")):
                break
            text = str(value)
            if text in ("None", "None."):
                break
            out.append(text)
        return out or None
    return None


report = {"root": ROOT, "by_class": {}, "skeletal": [], "animations": [], "probe": {}}

paths = sorted(str(p) for p in unreal.EditorAssetLibrary.list_assets(ROOT, recursive=True))
report["count"] = len(paths)

by_class = collections.Counter()
loaded = {}
for path in paths:
    data = unreal.EditorAssetLibrary.find_asset_data(path)
    cls = str(data.asset_class_path.asset_name) if data else "?"
    by_class[cls] += 1
    if cls in ("SkeletalMesh", "Skeleton", "AnimSequence", "StaticMesh"):
        loaded[path] = (cls, unreal.EditorAssetLibrary.load_asset(path))
report["by_class"] = dict(by_class)

probe_targets = {}
for path, (cls, obj) in sorted(loaded.items()):
    if cls in ("SkeletalMesh", "Skeleton", "AnimSequence") and cls not in probe_targets:
        probe_targets[cls] = (path, obj)
for cls, (path, obj) in probe_targets.items():
    report["probe"][cls] = {
        "path": path,
        "bone_like": sorted(m for m in dir(obj) if "bone" in m.lower()),
        "skeleton_like": sorted(m for m in dir(obj) if "skeleton" in m.lower()),
        "length_like": sorted(
            m for m in dir(obj)
            if "length" in m.lower() or "duration" in m.lower() or "frames" in m.lower()
        ),
    }

for path, (cls, obj) in sorted(loaded.items()):
    if cls == "Skeleton":
        report["skeletal"].append(
            {"path": path, "class": "Skeleton", "bones": bone_names(obj)}
        )
    elif cls == "SkeletalMesh":
        skel = call(obj, "get_editor_property", "Skeleton")
        bones = bone_names(obj)
        report["skeletal"].append({
            "path": path,
            "class": cls,
            "skeleton": str(skel) if skel else None,
            "bone_count": len(bones) if bones else None,
            "bones": bones,
            "lods": call(obj, "get_lod_count"),
            "num_tri_lod0": call(obj, "get_num_triangles", 0),
            "num_verts_lod0": call(obj, "get_num_vertices", 0),
        })
    elif cls == "AnimSequence":
        report["animations"].append({
            "path": path,
            "length": call(obj, "get_play_length"),
            "frames": call(obj, "get_number_of_frames"),
            "skeleton": str(call(obj, "get_editor_property", "skeleton")),
        })

with open(REPORT_PATH, "w", encoding="utf-8") as handle:
    json.dump(report, handle, indent=2, ensure_ascii=False, default=str)

summary = {
    "count": report["count"],
    "by_class": report["by_class"],
    "animations": report["animations"],
    "skeletal_brief": [
        {k: v for k, v in row.items() if k != "bones"} for row in report["skeletal"]
    ],
}
print(json.dumps(summary, ensure_ascii=False, default=str)[:6000])
