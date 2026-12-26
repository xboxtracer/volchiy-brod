"""Render the rigged warrior, knight and wolf poses as three contact strips.

One Workbench render per character: six copies of the model, each frozen on one
key pose of a different clip, so idle / walk / run / attack / hurt / death can
be judged side by side without opening the editor.

Run:  blender --background --factory-startup --python art-source/blender/render_rig_preview.py
"""
from pathlib import Path
import math
import sys

import bpy

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_assets as art  # noqa: E402

ROOT = HERE.parents[1]
OUT_DIR = ROOT / "docs" / "images"

WIDTH = 1800
HEIGHT = 520
AZIMUTH = math.radians(42.0)
CAMERA_DISTANCE = 16.0

WARRIOR_POSES = [
    ("Idle", 20), ("Walk", 0), ("Run", 8), ("Attack", 8), ("Hurt", 4), ("Death", 45),
]
KNIGHT_POSES = [
    ("Idle", 20), ("Walk", 0), ("Run", 8), ("Attack", 16), ("Hurt", 4), ("Death", 45),
]
WOLF_POSES = [
    ("Idle", 20), ("Walk", 0), ("Run", 8), ("Attack", 15), ("Hurt", 4), ("Death", 36),
]
ROWS = [
    ("warrior", "Warrior", art.build_warrior, WARRIOR_POSES, 1.25, 7.5, 1.0),
    ("knight", "Knight", art.build_knight, KNIGHT_POSES, 1.35, 8.0, 1.05),
    ("wolf", "Wolf", art.build_wolf, WOLF_POSES, 1.85, 9.3, 0.55),
]


def build_row(coll, build, poses, spacing):
    """One model per pose; returns [(armature, clip, frame)]."""
    built = []
    for index, (clip, frame) in enumerate(poses):
        root, _objects = build(coll)
        root.location.x = (index - (len(poses) - 1) / 2.0) * spacing
        armature = root.children[0]
        action = None
        for track in armature.animation_data.nla_tracks:
            track.mute = True
            if track.name == clip:
                action = track.strips[0].action
        assert action is not None, clip
        armature.animation_data.action = action
        built.append((root, clip, frame))
    return built


def render_row(name, build, poses, spacing, ortho_scale, target_height_start):
    collection = art.new_collection(name.capitalize() + "RigPreview")
    built = build_row(collection, build, poses, spacing)
    scene = bpy.context.scene
    scene.render.resolution_x = WIDTH
    scene.render.resolution_y = HEIGHT
    scene.render.resolution_percentage = 100

    cam_data = bpy.data.cameras.new("RigPreviewCamera")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = ortho_scale
    cam_data.clip_start = 0.1
    cam_data.clip_end = 80.0
    cam = bpy.data.objects.new("RigPreviewCamera", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    for index, (root, clip, frame) in enumerate(built):
        bpy.context.scene.frame_set(frame)
        bpy.context.view_layer.update()
        print("POSE", name, clip, "frame", frame, "x", round(root.location.x, 3))

    centre = 0.0
    target = (centre, 0.0, target_height_start)
    cam.location = (
        centre + math.sin(AZIMUTH) * CAMERA_DISTANCE,
        -math.cos(AZIMUTH) * CAMERA_DISTANCE,
        target_height_start + 1.9,
    )
    art.aim_object(cam, target)

    out_path = OUT_DIR / ("rig-preview-" + name + ".png")
    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)
    print("RENDERED", out_path)

    for obj in list(collection.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.collections.remove(collection)
    bpy.data.objects.remove(cam, do_unlink=True)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    art.configure_scene()
    art.make_materials()
    for name, _kind, build, poses, spacing, ortho_scale, target_height in ROWS:
        render_row(name, build, poses, spacing, ortho_scale, target_height)


if __name__ == "__main__":
    main()
