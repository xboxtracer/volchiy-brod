"""Probe: bounds of imported meshes + engine basic shapes, to nail the unit scale."""

import json
import os

import unreal

out = {"static_meshes": [], "skeletal_meshes": [], "engine_shapes": []}


def bounds_of(obj):
    try:
        b = obj.get_bounds()
        origin = b.origin
        extent = b.box_extent
        return {
            "origin": [round(v, 2) for v in (origin.x, origin.y, origin.z)],
            "extent": [round(v, 2) for v in (extent.x, extent.y, extent.z)],
        }
    except Exception as exc:  # noqa: BLE001
        return {"error": str(exc)}


for asset_path in unreal.EditorAssetLibrary.list_assets("/Game/Models", recursive=True):
    data = unreal.EditorAssetLibrary.find_asset_data(asset_path)
    if not data:
        continue
    cls = str(data.asset_class_path.asset_name)
    if cls not in ("StaticMesh", "SkeletalMesh"):
        continue
    obj = unreal.EditorAssetLibrary.load_asset(asset_path)
    if obj is None:
        continue
    entry = {"path": asset_path, "bounds": bounds_of(obj)}
    if cls == "StaticMesh":
        out["static_meshes"].append(entry)
    else:
        out["skeletal_meshes"].append(entry)

for shape in ("Cube", "Cone", "Sphere", "Cylinder", "Plane"):
    obj = unreal.EditorAssetLibrary.load_asset("/Engine/BasicShapes/" + shape)
    if obj is not None:
        out["engine_shapes"].append({"name": shape, "bounds": bounds_of(obj)})

report = os.path.join(os.environ.get("TEMP", "."), "ue_probe_meshes.json")
with open(report, "w", encoding="utf-8") as handle:
    json.dump(out, handle, indent=2, ensure_ascii=False)
print(json.dumps(out, ensure_ascii=False)[:4000])
