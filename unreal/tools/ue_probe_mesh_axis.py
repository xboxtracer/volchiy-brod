"""Разведка осей импортированной модели: локальные габариты и кость головы.

Запуск (headless, RHI не нужен):
    UnrealEditor-Cmd.exe <uproject> -allowcommandletrendering -run=PythonScript \
        -script=unreal/tools/ue_probe_mesh_axis.py -unattended -nopause -nosplash -nullrhi -stdout
"""

import json
import os

import unreal

MODELS = {
    "wolf": "/Game/Models/wolf/SkeletalMeshes/wolf",
    "warrior": "/Game/Models/warrior/SkeletalMeshes/warrior",
}
OUT = os.environ.get("VB_REPORT", os.path.join(os.environ.get("TEMP", "."), "ue_probe_mesh_axis.json"))


def _report_mesh(name, path, actor_subsystem):
    mesh = unreal.EditorAssetLibrary.load_asset(path)
    if mesh is None:
        return {"model": name, "error": "нет ассета " + path}
    info = {"model": name, "path": path}
    try:
        box = mesh.get_bounds()
        info["bounds_min"] = [round(box.min.x, 3), round(box.min.y, 3), round(box.min.z, 3)]
        info["bounds_max"] = [round(box.max.x, 3), round(box.max.y, 3), round(box.max.z, 3)]
    except Exception as exc:  # noqa: BLE001
        info["bounds_error"] = str(exc)

    actor = actor_subsystem.spawn_actor_from_class(
        unreal.SkeletalMeshActor, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0)
    )
    comp = actor.skeletal_mesh_component
    comp.set_skeletal_mesh(mesh)
    try:
        comp.set_animation_mode(unreal.AnimationMode.ANIMATION_SINGLE_NODE)
    except Exception:  # noqa: BLE001
        pass
    bones = {}
    for bone in ("head", "hips", "tail", "root", "foot_l", "foot.L"):
        try:
            loc = comp.get_bone_location(bone, unreal.BoneSpaces.COMPONENT_SPACE)
            bones[bone] = [round(loc.x, 3), round(loc.y, 3), round(loc.z, 3)]
        except Exception:  # noqa: BLE001
            pass
    info["bones_component_space"] = bones
    try:
        info["socket_names"] = [str(s) for s in comp.get_all_socket_names()]
    except Exception:  # noqa: BLE001
        pass
    actor_subsystem.destroy_actor(actor)
    return info


def run():
    actor_subsystem = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    report = [_report_mesh(name, path, actor_subsystem) for name, path in MODELS.items()]
    with open(OUT, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, ensure_ascii=False)
    unreal.log("[ue_probe_mesh_axis] " + json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    run()
