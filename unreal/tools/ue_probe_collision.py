"""Разведка коллизий для этапа «физика»: что у пропов и какие есть API.

Запуск headless:
  UnrealEditor-Cmd.exe <uproject> -run=PythonScript "-script=<этот файл>" ^
      -unattended -nopause -nosplash -nullrhi -stdout
"""

import json
import os

import unreal

OUT = os.environ.get(
    "VB_REPORT", os.path.join(os.environ.get("TEMP", "."), "opencode", "ue_probe_collision.json")
)
os.makedirs(os.path.dirname(OUT), exist_ok=True)

report = {"meshes": [], "api": {}, "errors": [], "pmc": {}}


def try_get(obj, prop):
    try:
        return str(obj.get_editor_property(prop))
    except Exception as exc:  # noqa: BLE001
        return "!%s" % exc


def try_call(func, *args):
    try:
        return str(func(*args))
    except Exception as exc:  # noqa: BLE001
        return "!%s" % exc


# --- 1. Все статические меши под /Game/Models ---
def walk(folder):
    for path in unreal.EditorAssetLibrary.list_assets(folder, recursive=True):
        data = unreal.EditorAssetLibrary.find_asset_data(path)
        if not data:
            continue
        if str(data.asset_class_path.asset_name) == "StaticMesh":
            yield path


models_dir = report.setdefault("models_dir", "/Game/Models")
for path in sorted(walk(models_dir)):
    entry = {"path": path}
    mesh = unreal.EditorAssetLibrary.load_asset(path)
    if mesh is None:
        entry["loaded"] = False
        report["meshes"].append(entry)
        continue
    entry["loaded"] = True
    entry["collision_trace_flag"] = try_get(mesh, "collision_trace_flag")
    entry["has_nanite"] = try_call(mesh.has_valid_nanite_data) if hasattr(mesh, "has_valid_nanite_data") else "n/a"
    entry["simple_collision_count"] = try_call(
        unreal.EditorStaticMeshLibrary.get_simple_collision_primitive_count, mesh
    ) if hasattr(unreal.EditorStaticMeshLibrary, "get_simple_collision_primitive_count") else "n/a"
    entry["triangles"] = try_call(
        unreal.EditorStaticMeshLibrary.get_number_triangles, mesh, 0
    ) if hasattr(unreal.EditorStaticMeshLibrary, "get_number_triangles") else "n/a"
    entry["body_setup"] = try_call(
        unreal.EditorStaticMeshLibrary.get_static_mesh_body_setup, mesh
    ) if hasattr(unreal.EditorStaticMeshLibrary, "get_static_mesh_body_setup") else "n/a"
    report["meshes"].append(entry)


# --- 2. API коллизий ---
def names(obj, *needles):
    result = {}
    for needle in needles:
        result[needle] = sorted(n for n in dir(obj) if needle in n.lower())
    return result


report["api"]["EditorStaticMeshLibrary"] = names(
    unreal.EditorStaticMeshLibrary, "collision", "convex", "body")
sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
report["api"]["StaticMeshEditorSubsystem"] = (
    names(sub, "collision", "convex", "nanite") if sub is not None else "нет"
)
report["api"]["has_classes"] = {
    n: hasattr(unreal, n)
    for n in (
        "CharacterMovementComponent",
        "StaticMeshComponent",
        "BoxComponent",
        "CylinderComponent",
        "CapsuleComponent",
        "PxShapeFlag",
        "CollisionTraceFlag",
        "CollisionEnabled",
        "CollisionProfileName",
        "BodySetup",
        "KAggregateGeom",
    )
}

# --- 3. ProceduralMeshComponent: свойства коллизий ---
report["pmc"] = names(
    unreal.ProceduralMeshComponent, "collision", "complex", "async", "cast")


with open(OUT, "w", encoding="utf-8") as handle:
    json.dump(report, handle, indent=2, ensure_ascii=False, default=str)
print(json.dumps(report, ensure_ascii=False, default=str)[:6000])
print("REPORT:", OUT)
