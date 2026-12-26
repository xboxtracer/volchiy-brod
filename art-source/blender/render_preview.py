#!/usr/bin/env python3
"""Render the contact sheet docs/images/blender-assets-preview.png.

Run headless with Blender 5.3.1:

    blender --background --factory-startup --python art-source/blender/render_preview.py

Every 3D tile is a real headless Blender Workbench render of the re-imported
GLB export. Caption strips, header and footer are also rendered in Blender
(Workbench, flat lighting, built-in font). The finished sheet is assembled
with numpy and written by a small self-contained PNG codec; no external
images, textures or Python packages are used. Intermediate renders live in
the system temp directory and are removed automatically.
"""

from __future__ import annotations

import math
import os
import struct
import tempfile
import zlib
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MODEL_DIR = ROOT / "godot" / "assets" / "models"
OUT_PATH = ROOT / "docs" / "images" / "blender-assets-preview.png"

# ---- sheet layout (pixels) -------------------------------------------------
SHEET_W, SHEET_H = 1600, 1080
HEADER_H = 90
ACCENT_H = 3
FOOTER_H = 30
FOOTER_Y = SHEET_H - FOOTER_H
CONTENT_TOP = 108
CONTENT_BOTTOM = 1020
MARGIN = 28
GAP = 16
CAPTION_H = 58

# uniform 3 x 2 grid: one tile per asset
TILE_W = (SHEET_W - 2 * MARGIN - 2 * GAP) // 3      # 504
TILE_H = (CONTENT_BOTTOM - CONTENT_TOP - GAP) // 2  # 448
COL0 = MARGIN
COL1 = COL0 + TILE_W + GAP
COL2 = COL1 + TILE_W + GAP
ROW0 = CONTENT_TOP
ROW1 = ROW0 + TILE_H + GAP

INK = "#EFE6D1"
MUTED = "#A6B3B7"
HEADER_BG = "#172229"
FOOTER_BG = "#121B20"
CAPTION_BG = "#1B282E"
ACCENT = "#A57A42"
LINE = "#31454D"
CANVAS_BG = "#0D1316"


# ---- colours ---------------------------------------------------------------

def srgb_to_linear(channel):
    if channel <= 0.04045:
        return channel / 12.92
    return ((channel + 0.055) / 1.055) ** 2.4


def hex_linear(hex_color):
    h = hex_color.lstrip("#")
    return tuple(srgb_to_linear(int(h[i:i + 2], 16) / 255.0) for i in (0, 2, 4))


def hex_rgb(hex_color):
    h = hex_color.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


# ---- tiny PNG codec (8-bit RGB / RGBA, non-interlaced) ----------------------

def read_png(path):
    data = Path(path).read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"{path}: not a PNG file")
    pos = 8
    idat = []
    width = height = bit_depth = color_type = None
    while pos < len(data):
        length, kind = struct.unpack(">I4s", data[pos:pos + 8])
        chunk = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if kind == b"IHDR":
            width, height, bit_depth, color_type, comp, filt, interlace = struct.unpack(">IIBBBBB", chunk)
            if bit_depth != 8 or color_type not in (2, 6) or comp != 0 or filt != 0 or interlace != 0:
                raise ValueError(f"{path}: unsupported PNG format "
                                 f"(depth={bit_depth}, type={color_type}, interlace={interlace})")
        elif kind == b"IDAT":
            idat.append(chunk)
        elif kind == b"IEND":
            break
    channels = 4 if color_type == 6 else 3
    raw = zlib.decompress(b"".join(idat))
    stride = width * channels
    out = np.zeros((height, stride), dtype=np.uint8)
    prev = np.zeros(stride, dtype=np.uint8)
    p = 0
    for y in range(height):
        ftype = raw[p]
        p += 1
        row = np.frombuffer(raw[p:p + stride], dtype=np.uint8).astype(np.int32)
        p += stride
        if ftype == 0:
            rec = row
        elif ftype == 1:
            rec = (np.cumsum(row.reshape(width, channels), axis=0) & 255).reshape(-1)
        elif ftype == 2:
            rec = row + prev.astype(np.int32)
        elif ftype == 3:
            rec = np.zeros(stride, dtype=np.int32)
            prev2 = prev.reshape(width, channels).astype(np.int32)
            row2 = row.reshape(width, channels)
            rec2 = rec.reshape(width, channels)
            for x in range(width):
                left = rec2[x - 1] if x > 0 else 0
                # keep the reconstructed row in bytes: the left neighbour must
                # already be wrapped to 0..255 for the next pixel
                rec2[x] = (row2[x] + ((left + prev2[x]) >> 1)) & 255
        elif ftype == 4:
            rec = np.zeros(stride, dtype=np.int32)
            prev2 = prev.reshape(width, channels).astype(np.int32)
            row2 = row.reshape(width, channels)
            rec2 = rec.reshape(width, channels)
            for x in range(width):
                a = rec2[x - 1] if x > 0 else np.zeros(channels, dtype=np.int32)
                b = prev2[x]
                c = prev2[x - 1] if x > 0 else np.zeros(channels, dtype=np.int32)
                pp = a + b - c
                pa = np.abs(pp - a)
                pb = np.abs(pp - b)
                pc = np.abs(pp - c)
                pred = np.where((pa <= pb) & (pa <= pc), a, np.where(pb <= pc, b, c))
                rec2[x] = (row2[x] + pred) & 255
        else:
            raise ValueError(f"{path}: unknown PNG filter {ftype}")
        rec = (rec & 255).astype(np.uint8)
        out[y] = rec
        prev = rec
    return out.reshape(height, width, channels)


def write_png(path, image):
    image = np.ascontiguousarray(image, dtype=np.uint8)
    if image.ndim == 2:
        image = np.repeat(image[:, :, None], 3, axis=2)
    height, width, channels = image.shape
    color_type = 6 if channels == 4 else 2
    raw = b"".join(b"\x00" + image[y].tobytes() for y in range(height))
    compressed = zlib.compress(raw, 9)

    def chunk(kind, payload):
        return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, color_type, 0, 0, 0))
    png += chunk(b"IDAT", compressed)
    png += chunk(b"IEND", b"")
    Path(path).write_bytes(png)


# ---- Blender scene helpers --------------------------------------------------

def setup_workbench(res_w, res_h, flat=False, exposure=0.30):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x = res_w
    scene.render.resolution_y = res_h
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0 if flat else exposure
    scene.view_settings.gamma = 1.0
    scene.display.render_aa = "16"
    sh = scene.display.shading
    sh.color_type = "MATERIAL"
    sh.show_backface_culling = False
    if flat:
        sh.light = "FLAT"
        sh.show_shadows = False
        sh.show_cavity = False
        sh.show_object_outline = False
        sh.show_specular_highlight = False
    else:
        sh.light = "STUDIO"
        sh.show_shadows = True
        sh.shadow_intensity = 0.34
        sh.show_cavity = True
        sh.cavity_type = "BOTH"
        sh.curvature_ridge_factor = 1.0
        sh.curvature_valley_factor = 1.0
        sh.cavity_ridge_factor = 1.0
        sh.cavity_valley_factor = 1.0
        sh.show_object_outline = True
        sh.object_outline_color = (0.018, 0.024, 0.028)
        sh.show_specular_highlight = True
    sh.background_type = "WORLD"
    world = bpy.data.worlds.new("PreviewWorld")
    world.color = (0.035, 0.050, 0.060)
    scene.world = world
    return scene


def flat_material(name, hex_color):
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name)
        mat.use_nodes = False
    col = hex_linear(hex_color)
    mat.diffuse_color = (*col, 1.0)
    return mat


def add_mesh_object(name, verts, faces, material, collection=None):
    mesh = bpy.data.meshes.new(name + "Mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    mesh.materials.append(material)
    obj = bpy.data.objects.new(name, mesh)
    (collection or bpy.context.scene.collection).objects.link(obj)
    return obj


# ---- flat HUD strip renderer ------------------------------------------------

PX = 0.01  # world units per pixel in flat HUD scenes


def hud_world(width, height, x, y):
    return ((x - width * 0.5) * PX, (height * 0.5 - y) * PX)


def hud_rect(width, height, x0, y0, x1, y1, color, z=0.0, name="rect"):
    wx0, wy1 = hud_world(width, height, x0, y0)
    wx1, wy0 = hud_world(width, height, x1, y1)
    mat = flat_material("HUD_" + color.lstrip("#"), color)
    verts = [(wx0, wy0, z), (wx1, wy0, z), (wx1, wy1, z), (wx0, wy1, z)]
    return add_mesh_object(name, verts, [(0, 1, 2, 3)], mat)


def hud_text(width, height, x, y, text, size_px, color, align="LEFT", spacing=1.0, z=0.03, name="txt"):
    curve = bpy.data.curves.new(name, "FONT")
    curve.body = text
    curve.size = size_px * PX
    curve.align_x = align
    curve.align_y = "CENTER"
    curve.space_character = spacing
    curve.resolution_u = 6
    curve.extrude = 0.0
    curve.fill_mode = "FRONT"
    mat = flat_material("Text_" + color.lstrip("#"), color)
    curve.materials.append(mat)
    obj = bpy.data.objects.new(name, curve)
    bpy.context.scene.collection.objects.link(obj)
    wx, wy = hud_world(width, height, x, y)
    obj.location = (wx, wy, z)
    return obj


def render_hud_strip(width, height, out_path, elements, bg=HEADER_BG):
    scene = setup_workbench(width, height, flat=True)
    cam_data = bpy.data.cameras.new("HUDCamera")
    cam_data.type = "ORTHO"
    cam_data.sensor_fit = "VERTICAL"
    cam_data.ortho_scale = height * PX
    cam = bpy.data.objects.new("HUDCamera", cam_data)
    cam.location = (0.0, 0.0, 5.0)
    cam.rotation_euler = (0.0, 0.0, 0.0)
    scene.collection.objects.link(cam)
    scene.camera = cam
    # opaque background
    hud_rect(width, height, 0, 0, width, height, bg, z=0.0, name="bg")
    for el in elements:
        kind = el[0]
        if kind == "rect":
            _, x0, y0, x1, y1, color = el
            hud_rect(width, height, x0, y0, x1, y1, color, z=0.02, name="accent")
        elif kind == "text":
            _, x, y, text, size, color, align, spacing = el
            hud_text(width, height, x, y, text, size, color, align=align, spacing=spacing)
        else:
            raise ValueError(kind)
    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)


# ---- 3D tile renderer -------------------------------------------------------

def aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def render_tile(out_path, glb_name, width, height, cam_loc, target, ortho_v, dais_radius):
    scene = setup_workbench(width, height, flat=False, exposure=0.28)
    scene.world.color = (0.036, 0.050, 0.058)
    # ground plane
    ground_mat = flat_material("TileGround", "#27363D")
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=40.0)
    ground_mesh = bpy.data.meshes.new("GroundMesh")
    bm.to_mesh(ground_mesh)
    bm.free()
    ground_mesh.materials.append(ground_mat)
    ground = bpy.data.objects.new("Ground", ground_mesh)
    ground.location = (0.0, 0.0, -0.040)
    scene.collection.objects.link(ground)
    # low display dais (preview only, never exported)
    dais_mat = flat_material("TileDais", "#33474F")
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=dais_radius, depth=0.040, location=(0.0, 0.0, -0.020))
    dais = bpy.context.object
    dais.name = "Dais"
    dais.data.materials.append(dais_mat)

    bpy.ops.import_scene.gltf(filepath=str(MODEL_DIR / glb_name))

    cam_data = bpy.data.cameras.new("TileCamera")
    cam_data.type = "ORTHO"
    cam_data.sensor_fit = "VERTICAL"
    cam_data.ortho_scale = ortho_v
    cam_data.clip_end = 200.0
    cam = bpy.data.objects.new("TileCamera", cam_data)
    cam.location = cam_loc
    scene.collection.objects.link(cam)
    aim(cam, target)
    scene.camera = cam

    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)


# ---- captions and sheet assembly -------------------------------------------

TILES = [
    {
        "key": "warrior", "glb": "warrior.glb", "number": "01", "title": "WARRIOR",
        "stats": "1.85 m tall  ·  3,762 tris  ·  4 nodes  ·  14 materials",
        "x": COL0, "y": ROW0, "w": TILE_W, "h": TILE_H,
        "cam": (-2.4, -5.2, 2.25), "target": (0.0, 0.0, 0.94), "ortho": 2.30, "dais": 1.05,
    },
    {
        "key": "wolf", "glb": "wolf.glb", "number": "02", "title": "WOLF",
        "stats": "1.63 m long  ·  0.94 m high (ears)  ·  1,608 tris  ·  2 nodes",
        "x": COL1, "y": ROW0, "w": TILE_W, "h": TILE_H,
        "cam": (-2.7, -3.4, 1.65), "target": (0.0, 0.0, 0.46), "ortho": 1.70, "dais": 1.12,
    },
    {
        "key": "pine", "glb": "pine.glb", "number": "03", "title": "PINE",
        "stats": "6.00 m tall  ·  2.77 m wide  ·  658 tris  ·  2 nodes",
        "x": COL2, "y": ROW0, "w": TILE_W, "h": TILE_H,
        "cam": (4.0, -9.5, 4.6), "target": (0.0, 0.0, 2.98), "ortho": 6.95, "dais": 2.00,
    },
    {
        "key": "rock", "glb": "rock.glb", "number": "04", "title": "ROCK",
        "stats": "1.61 m wide  ·  1.12 m high  ·  542 tris  ·  2 nodes",
        "x": COL0, "y": ROW1, "w": TILE_W, "h": TILE_H,
        "cam": (-3.2, -4.4, 2.3), "target": (0.0, 0.0, 0.53), "ortho": 1.71, "dais": 1.22,
    },
    {
        "key": "campfire", "glb": "campfire.glb", "number": "05", "title": "CAMPFIRE",
        "stats": "0.98 m wide  ·  0.85 m high  ·  1,082 tris  ·  3 nodes",
        "x": COL1, "y": ROW1, "w": TILE_W, "h": TILE_H,
        "cam": (-2.3, -3.8, 2.0), "target": (0.0, 0.0, 0.38), "ortho": 1.46, "dais": 0.76,
    },
    {
        "key": "knight", "glb": "knight.glb", "number": "06", "title": "KNIGHT",
        "stats": "2.02 m helm crest  ·  4,254 tris  ·  4 nodes  ·  10 materials",
        "x": COL2, "y": ROW1, "w": TILE_W, "h": TILE_H,
        "cam": (-2.6, -5.6, 2.45), "target": (0.0, 0.0, 1.05), "ortho": 2.50, "dais": 1.10,
    },
]


def caption_elements(width, tile):
    # 58 px tall caption strip: accent bar, top line, title and stats
    return [
        ("rect", 0, 0, 4, CAPTION_H, ACCENT),
        ("rect", 0, 0, width, 1, LINE),
        ("text", 18, 19, f"{tile['number']}   {tile['title']}", 20.0, INK, "LEFT", 1.05),
        ("text", 18, 41, tile["stats"], 12.4, MUTED, "LEFT", 1.0),
    ]


def header_elements():
    return [
        ("text", 28, 31, "NORTH TRACT  /  LOW-POLY ASSET SHEET", 30.0, INK, "LEFT", 1.08),
        ("text", 28, 61, "Original procedural models for the Volchiy Brod Godot vertical slice", 14.0, MUTED, "LEFT", 1.0),
        ("text", 1572, 30, "VOLCHIY BROD  /  SEVERNY TRAKT", 16.5, INK, "RIGHT", 1.05),
        ("text", 1572, 56, f"GODOT 4  ·  BLENDER {bpy.app.version_string}  ·  WORKBENCH", 11.8, MUTED, "RIGHT", 1.0),
    ]


def footer_elements():
    return [
        ("text", 28, 15, "ORIGINAL PROCEDURAL ASSETS  ·  MIT LICENSE  ·  NO TEXTURES  ·  NO EXTERNAL URIs",
         11.0, MUTED, "LEFT", 1.02),
        ("text", 1572, 15, "METRES  ·  +Y UP  ·  ORIGIN AT GROUND  ·  FORWARD +Z IN GODOT",
         11.0, MUTED, "RIGHT", 1.02),
    ]


def paste(canvas, image, x, y, border=None):
    h, w = image.shape[:2]
    canvas[y:y + h, x:x + w] = image[:, :, :3]
    if border is not None:
        canvas[y:y + h, x] = border
        canvas[y:y + h, x + w - 1] = border
        canvas[y, x:x + w] = border
        canvas[y + h - 1, x:x + w] = border


def main():
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmpdir = tempfile.TemporaryDirectory(prefix="north_tract_preview_")
    tmp = Path(tmpdir.name)
    try:
        # flat HUD pieces
        header_png = tmp / "header.png"
        render_hud_strip(SHEET_W, HEADER_H, header_png, header_elements(), bg=HEADER_BG)
        footer_png = tmp / "footer.png"
        render_hud_strip(SHEET_W, FOOTER_H, footer_png, footer_elements(), bg=FOOTER_BG)
        for tile in TILES:
            cap_png = tmp / f"caption_{tile['key']}.png"
            render_hud_strip(tile["w"], CAPTION_H, cap_png, caption_elements(tile["w"], tile), bg=CAPTION_BG)
            img_w, img_h = tile["w"], tile["h"] - CAPTION_H
            tile_png = tmp / f"tile_{tile['key']}.png"
            render_tile(tile_png, tile["glb"], img_w, img_h, tile["cam"], tile["target"], tile["ortho"], tile["dais"])
            tile["_tile_png"] = tile_png
            tile["_cap_png"] = cap_png
            print("TILE_RENDERED", tile["key"], img_w, img_h)

        canvas = np.empty((SHEET_H, SHEET_W, 3), dtype=np.uint8)
        canvas[:] = hex_rgb(CANVAS_BG)

        header = read_png(header_png)
        assert header.shape[:2] == (HEADER_H, SHEET_W), header.shape
        paste(canvas, header, 0, 0)
        # oxblood/ochre spines and separator bars
        canvas[0:HEADER_H, 0:7] = hex_rgb(ACCENT)
        canvas[HEADER_H:HEADER_H + ACCENT_H, :] = hex_rgb(ACCENT)
        canvas[HEADER_H + ACCENT_H:HEADER_H + ACCENT_H + 2, :] = hex_rgb(LINE)

        border = hex_rgb(LINE)
        for tile in TILES:
            tile_img = read_png(tile["_tile_png"])
            cap_img = read_png(tile["_cap_png"])
            img_h = tile["h"] - CAPTION_H
            assert tile_img.shape[:2] == (img_h, tile["w"]), (tile["key"], tile_img.shape)
            assert cap_img.shape[:2] == (CAPTION_H, tile["w"]), (tile["key"], cap_img.shape)
            paste(canvas, tile_img, tile["x"], tile["y"], border=border)
            paste(canvas, cap_img, tile["x"], tile["y"] + img_h, border=border)

        footer = read_png(footer_png)
        assert footer.shape[:2] == (FOOTER_H, SHEET_W), footer.shape
        paste(canvas, footer, 0, FOOTER_Y)
        canvas[FOOTER_Y:FOOTER_Y + 1, :] = hex_rgb(LINE)

        write_png(OUT_PATH, canvas)
        print("PREVIEW_SAVED", OUT_PATH, OUT_PATH.stat().st_size, f"{SHEET_W}x{SHEET_H}")
    finally:
        tmpdir.cleanup()


if __name__ == "__main__":
    main()
