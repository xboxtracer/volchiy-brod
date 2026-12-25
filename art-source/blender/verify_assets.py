#!/usr/bin/env python3
"""Verify the exported GLBs and the Blender source.

Run headless with Blender 4.5 LTS:

    blender --background --factory-startup --python art-source/blender/verify_assets.py

The script performs three independent checks:
  1. Parses every GLB container and validates structure, names, node hierarchy,
     transforms, bounds, triangle counts, materials and the absence of external
     data (URIs, images, textures, cameras, lights, skins, animations).
  2. Re-imports every GLB into a clean Blender scene and compares names, types,
     parents, bounds, triangle counts and materials.
  3. Opens north_tract_assets.blend and checks the editable source collections,
     the SwordPivot rest pose, the Showcase collection and the absence of orphans.

Exit code is non-zero when any check fails.
"""

from __future__ import annotations

import hashlib
import json
import math
import struct
import sys
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MODEL_DIR = ROOT / "godot" / "assets" / "models"
BLEND = HERE / "north_tract_assets.blend"

ERRORS: list[str] = []


def check(condition, message):
    if not condition:
        ERRORS.append(message)
    return bool(condition)


SPECS = {
    "warrior": {
        "filename": "warrior.glb",
        "parents": {"Warrior": None, "WarriorBody": "Warrior", "SwordPivot": "Warrior", "Sword": "SwordPivot"},
        "meshes": {"WarriorBody", "Sword"},
        "tris": (1500, 4500),
        "material_count": 14,
        "size": {"x": (1.0, 1.3), "y": (1.78, 1.92), "z": (0.75, 1.05)},
        "mesh_tris": {"WarriorBody": (2500, 3800), "Sword": (250, 600)},
    },
    "wolf": {
        "filename": "wolf.glb",
        "parents": {"Wolf": None, "WolfBody": "Wolf"},
        "meshes": {"WolfBody"},
        "tris": (600, 2000),
        "material_count": 7,
        "size": {"x": (0.42, 0.65), "y": (0.85, 1.0), "z": (1.55, 1.70)},
        "mesh_tris": {"WolfBody": (600, 2000)},
    },
    "pine": {
        "filename": "pine.glb",
        "parents": {"Pine": None, "PineBody": "Pine"},
        "meshes": {"PineBody"},
        "tris": (250, 1200),
        "material_count": 6,
        "size": {"x": (2.4, 3.0), "y": (5.9, 6.1), "z": (2.4, 3.0)},
        "mesh_tris": {"PineBody": (250, 1200)},
    },
    "rock": {
        "filename": "rock.glb",
        "parents": {"Rock": None, "RockBody": "Rock"},
        "meshes": {"RockBody"},
        "tris": (200, 800),
        "material_count": 4,
        "size": {"x": (1.4, 1.8), "y": (0.8, 1.4), "z": (1.0, 1.6)},
        "mesh_tris": {"RockBody": (200, 800)},
    },
    "campfire": {
        "filename": "campfire.glb",
        "parents": {"Campfire": None, "CampfireBase": "Campfire", "Flames": "Campfire"},
        "meshes": {"CampfireBase", "Flames"},
        "tris": (400, 1300),
        "material_count": 11,
        "size": {"x": (0.9, 1.2), "y": (0.70, 0.95), "z": (0.9, 1.2)},
        "mesh_tris": {"CampfireBase": (300, 800), "Flames": (200, 600)},
    },
}


# ---------------------------------------------------------------------------
# GLB helpers (no Blender dependency)
# ---------------------------------------------------------------------------

def load_glb(path):
    data = path.read_bytes()
    check(len(data) >= 20, f"{path.name}: too short")
    magic, version, total = struct.unpack_from("<4sII", data, 0)
    check(magic == b"glTF", f"{path.name}: bad magic {magic!r}")
    check(version == 2, f"{path.name}: glTF container version {version}")
    check(total == len(data), f"{path.name}: header length {total} != {len(data)}")
    offset = 12
    chunks = []
    while offset + 8 <= len(data):
        clen, ctype = struct.unpack_from("<II", data, offset)
        chunks.append((ctype, data[offset + 8: offset + 8 + clen]))
        offset += 8 + clen
    check(len(chunks) == 2, f"{path.name}: expected JSON + BIN chunks, got {len(chunks)}")
    check(chunks and chunks[0][0] == 0x4E4F534A, f"{path.name}: first chunk is not JSON")
    check(len(chunks) > 1 and chunks[1][0] == 0x004E4942, f"{path.name}: second chunk is not BIN")
    doc = json.loads(chunks[0][1].decode("utf-8"))
    return doc, (chunks[1][1] if len(chunks) > 1 else b""), data


def find_key(obj, key, path=""):
    hits = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == key:
                hits.append(path + "/" + k)
            hits.extend(find_key(v, key, path + "/" + k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            hits.extend(find_key(v, key, path + f"[{i}]"))
    return hits


def quat_to_mat3(q):
    x, y, z, w = q
    return [
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ]


def local_matrix(node):
    if "matrix" in node:
        m = node["matrix"]
        return [[m[c * 4 + r] for c in range(4)] for r in range(4)]
    t = node.get("translation", [0.0, 0.0, 0.0])
    r = quat_to_mat3(node.get("rotation", [0.0, 0.0, 0.0, 1.0]))
    s = node.get("scale", [1.0, 1.0, 1.0])
    return [
        [r[0][0] * s[0], r[0][1] * s[1], r[0][2] * s[2], t[0]],
        [r[1][0] * s[0], r[1][1] * s[1], r[1][2] * s[2], t[1]],
        [r[2][0] * s[0], r[2][1] * s[1], r[2][2] * s[2], t[2]],
        [0.0, 0.0, 0.0, 1.0],
    ]


def mat_mul(a, b):
    return [[sum(a[r][k] * b[k][c] for k in range(4)) for c in range(4)] for r in range(4)]


def transform_point(m, p):
    return [sum(m[r][k] * (p[k] if k < 3 else 1.0) for k in range(4)) for r in range(3)]


def read_positions(doc, bin_chunk, accessor_index):
    """Decode a float32 VEC3 POSITION accessor from the embedded BIN chunk."""
    acc = doc["accessors"][accessor_index]
    check(acc.get("type") == "VEC3", f"accessor {accessor_index}: type {acc.get('type')}")
    check(acc.get("componentType") == 5126, f"accessor {accessor_index}: componentType {acc.get('componentType')}")
    check("sparse" not in acc, f"accessor {accessor_index}: sparse accessors unsupported")
    bv = doc["bufferViews"][acc["bufferView"]]
    base = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    stride = bv.get("byteStride", 12)
    count = acc["count"]
    check(base + max(0, count - 1) * stride + 12 <= len(bin_chunk), f"accessor {accessor_index}: outside BIN chunk")
    return [struct.unpack_from("<fff", bin_chunk, base + i * stride) for i in range(count)]


def is_identity_trs(node):
    return (
        all(abs(v) < 1e-6 for v in node.get("translation", [0.0, 0.0, 0.0]))
        and all(abs(v) < 1e-6 for v in node.get("rotation", [0.0, 0.0, 0.0, 1.0])[0:3])
        and abs(node.get("rotation", [0.0, 0.0, 0.0, 1.0])[3] - 1.0) < 1e-6
        and all(abs(v - 1.0) < 1e-6 for v in node.get("scale", [1.0, 1.0, 1.0]))
        and "matrix" not in node
    )


def check_glb(key, spec):
    path = MODEL_DIR / spec["filename"]
    doc, bin_chunk, raw = load_glb(path)
    name = path.name
    check(doc.get("asset", {}).get("version") == "2.0", f"{name}: asset.version is not 2.0")
    check(not find_key(doc, "uri"), f"{name}: external URI found: {find_key(doc, 'uri')}")
    for forbidden in ("images", "textures", "samplers", "cameras", "animations", "skins"):
        check(not doc.get(forbidden), f"{name}: unexpected {forbidden}")
    check(not doc.get("extensionsUsed"), f"{name}: extensionsUsed = {doc.get('extensionsUsed')}")
    check(not doc.get("extensionsRequired"), f"{name}: extensionsRequired = {doc.get('extensionsRequired')}")
    buffers = doc.get("buffers", [])
    check(len(buffers) == 1, f"{name}: expected exactly one buffer")
    if buffers:
        check(set(buffers[0].keys()) == {"byteLength"}, f"{name}: buffer keys {list(buffers[0].keys())}")
        check(buffers[0]["byteLength"] == len(bin_chunk), f"{name}: buffer byteLength mismatch")
    check(len(doc.get("scenes", [])) == 1, f"{name}: expected one scene")

    nodes = doc.get("nodes", [])
    node_by_name = {}
    for i, node in enumerate(nodes):
        check("name" in node, f"{name}: node {i} has no name")
        node_by_name[node.get("name")] = i
    check(len(node_by_name) == len(nodes), f"{name}: duplicate node names")
    check(set(node_by_name) == set(spec["parents"]), f"{name}: nodes {sorted(node_by_name)} != {sorted(spec['parents'])}")
    parents = {}
    for i, node in enumerate(nodes):
        for c in node.get("children", []):
            check(c not in parents, f"{name}: node {c} has two parents")
            parents[c] = i
    for child_name, parent_name in spec["parents"].items():
        ci = node_by_name[child_name]
        actual = nodes[parents[ci]]["name"] if ci in parents else None
        check(actual == parent_name, f"{name}: parent of {child_name} is {actual}, expected {parent_name}")
    scene_roots = doc["scenes"][0].get("nodes", [])
    root_name = [n for n, p in spec["parents"].items() if p is None][0]
    check(len(scene_roots) == 1 and scene_roots[0] == node_by_name[root_name], f"{name}: scene roots {scene_roots}")
    check(is_identity_trs(nodes[node_by_name[root_name]]), f"{name}: root {root_name} has non-identity transform")
    for nname in spec["parents"]:
        if nname not in ("Warrior", "SwordPivot"):
            check(is_identity_trs(nodes[node_by_name[nname]]), f"{name}: {nname} should have an identity local transform")

    # world matrices
    def world(i):
        m = local_matrix(nodes[i])
        while i in parents:
            i = parents[i]
            m = mat_mul(local_matrix(nodes[i]), m)
        return m

    materials = [m.get("name") for m in doc.get("materials", [])]
    check(len(materials) == spec["material_count"], f"{name}: material count {len(materials)} != {spec['material_count']}")
    check(len(set(materials)) == len(materials), f"{name}: duplicate material names")
    for mat in doc.get("materials", []):
        pbr = mat.get("pbrMetallicRoughness", {})
        check("baseColorFactor" in pbr, f"{name}: material {mat.get('name')} lacks baseColorFactor")
        check(not any(k.endswith("Texture") for k in mat.keys()), f"{name}: material {mat.get('name')} has a texture")
        check(not any(k.endswith("Texture") for k in pbr.keys()), f"{name}: material {mat.get('name')} pbr has a texture")
        check("extensions" not in mat, f"{name}: material {mat.get('name')} uses extensions")

    # primitives and per-mesh stats
    mesh_stats = {}
    overall_min = [float("inf")] * 3
    overall_max = [float("-inf")] * 3
    total_tris = 0
    used_materials = 0
    for nname, idx in node_by_name.items():
        if "mesh" not in nodes[idx]:
            continue
        mesh = doc["meshes"][nodes[idx]["mesh"]]
        W = world(idx)
        mt_min = [float("inf")] * 3
        mt_max = [float("-inf")] * 3
        tris_here = 0
        mset = set()
        for prim in mesh["primitives"]:
            check(prim.get("mode", 4) == 4, f"{name}: {nname} primitive mode {prim.get('mode')}")
            check("POSITION" in prim.get("attributes", {}), f"{name}: {nname} lacks POSITION")
            check("NORMAL" in prim.get("attributes", {}), f"{name}: {nname} lacks NORMAL")
            check("TEXCOORD_0" not in prim.get("attributes", {}), f"{name}: {nname} has UVs (unexpected)")
            check("material" in prim, f"{name}: {nname} primitive has no material")
            acc = doc["accessors"][prim["attributes"]["POSITION"]]
            if "indices" in prim:
                ic = doc["accessors"][prim["indices"]]["count"]
            else:
                ic = acc["count"]
            check(ic % 3 == 0, f"{name}: {nname} index count {ic} not divisible by 3")
            tris_here += ic // 3
            if "material" in prim:
                mset.add(materials[prim["material"]])
            # exact world-space bounds from the actual vertex data
            for pos in read_positions(doc, bin_chunk, prim["attributes"]["POSITION"]):
                p = transform_point(W, pos)
                for k in range(3):
                    mt_min[k] = min(mt_min[k], p[k])
                    mt_max[k] = max(mt_max[k], p[k])
        mesh_stats[nname] = {
            "triangles": tris_here,
            "materials": sorted(mset),
            "local_aabb": {"min": mt_min, "max": mt_max},
        }
        total_tris += tris_here
        used_materials += len(mset)
        for k in range(3):
            overall_min[k] = min(overall_min[k], mt_min[k])
            overall_max[k] = max(overall_max[k], mt_max[k])
    check(set(mesh_stats) == spec["meshes"], f"{name}: mesh nodes {sorted(mesh_stats)} != {sorted(spec['meshes'])}")
    check(spec["tris"][0] <= total_tris <= spec["tris"][1], f"{name}: total triangles {total_tris} outside {spec['tris']}")
    for mn, (lo, hi) in spec["mesh_tris"].items():
        check(lo <= mesh_stats[mn]["triangles"] <= hi, f"{name}: {mn} triangles {mesh_stats[mn]['triangles']} outside {(lo, hi)}")
    size = [overall_max[k] - overall_min[k] for k in range(3)]
    for k, axis in enumerate("xyz"):
        lo, hi = spec["size"][axis]
        check(lo <= size[k] <= hi, f"{name}: size_{axis} {size[k]:.4f} outside {(lo, hi)}")
    check(abs(overall_min[1]) <= 0.005, f"{name}: bottom is at {overall_min[1]:.5f}, expected the ground (Y=0)")
    # file size limits
    check(len(raw) < 1_000_000, f"{name}: GLB is {len(raw)} bytes (>= 1,000,000)")
    used = {m for st in mesh_stats.values() for m in st["materials"]}
    check(used == set(materials), f"{name}: unused materials {sorted(set(materials) - used)}")

    stats = {
        "file": f"godot/assets/models/{spec['filename']}",
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "nodes": sorted(node_by_name),
        "node_count": len(nodes),
        "triangles": total_tris,
        "mesh_triangles": {k: v["triangles"] for k, v in mesh_stats.items()},
        "materials": materials,
        "material_count": len(materials),
        "bounds_godot": {"min": [round(v, 4) for v in overall_min], "max": [round(v, 4) for v in overall_max],
                         "size": [round(v, 4) for v in size]},
        "external_uris": 0, "images": 0, "textures": 0, "cameras": 0, "lights": 0,
        "extensions_used": [],
    }
    if key == "warrior":
        stats["sword_pivot"] = check_sword_axes(doc, bin_chunk, node_by_name, mesh_stats)
    return stats


def check_sword_axes(doc, bin_chunk, node_by_name, mesh_stats):
    """Requirement: after import in Godot the blade runs along SwordPivot local +Y."""
    pivot = doc["nodes"][node_by_name["SwordPivot"]]
    sword = doc["nodes"][node_by_name["Sword"]]
    check("rotation" in pivot, "warrior: SwordPivot has no rest rotation")
    R = quat_to_mat3(pivot.get("rotation", [0.0, 0.0, 0.0, 1.0]))
    # Quaternion column 1 = pivot local +Y in glTF space (root is identity)
    ydir = [R[0][1], R[1][1], R[2][1]]
    check(ydir[1] > 0.85, f"warrior: SwordPivot local +Y does not point mostly up: {ydir}")
    check(0.25 < ydir[2] < 0.50, f"warrior: SwordPivot forward tilt unexpected: {ydir}")
    check(0.05 < -ydir[0] < 0.20, f"warrior: SwordPivot outward tilt unexpected: {ydir}")
    check(is_identity_trs(sword), "warrior: Sword node should have an identity local transform")
    pos = pivot.get("translation", [0.0, 0.0, 0.0])
    check(all(abs(a - b) < 1e-4 for a, b in zip(pos, (-0.35, 1.0, 0.155))), f"warrior: SwordPivot position {pos}")
    # Local mesh-space bounds of the Sword: +Y must be the blade (grip to tip).
    mn = [float("inf")] * 3
    mx = [float("-inf")] * 3
    sword_idx = node_by_name["Sword"]
    mesh = doc["meshes"][doc["nodes"][sword_idx]["mesh"]]
    for prim in mesh["primitives"]:
        for vpos in read_positions(doc, bin_chunk, prim["attributes"]["POSITION"]):
            for k in range(3):
                mn[k] = min(mn[k], vpos[k])
                mx[k] = max(mx[k], vpos[k])
    check(mx[1] > 0.88 and mn[1] < -0.14, f"warrior: sword local +Y range {mn[1]}..{mx[1]} does not span the whole sword")
    check(mx[1] - mn[1] > 1.0, "warrior: sword is not primarily aligned with local +Y")
    check(abs(mn[0]) > 0.12 and abs(mx[0]) <= 0.16, f"warrior: sword guard width along X unexpected: {mn[0]}..{mx[0]}")
    check(mx[2] - mn[2] <= 0.10, f"warrior: sword thickness along local Z is too large: {mn[2]}..{mx[2]}")
    tilt_deg = math.degrees(math.acos(max(-1.0, min(1.0, ydir[1]))))
    info = {
        "local_plus_y_in_gltf_world": [round(v, 4) for v in ydir],
        "blade_axis": "local +Y (grip toward tip)",
        "rest_tilt_from_vertical_deg": round(tilt_deg, 2),
        "rest_forward_plus_x_blender_minus_z": round(ydir[2], 4),
        "rest_outward_right_minus_x": round(-ydir[0], 4),
        "pivot_translation_gltf": [round(v, 4) for v in pos],
        "sword_local_bounds_min": [round(v, 4) for v in mn],
        "sword_local_bounds_max": [round(v, 4) for v in mx],
    }
    return info


# ---------------------------------------------------------------------------
# Blender re-import checks
# ---------------------------------------------------------------------------

def bounds_world(objs):
    """Exact world-space bounds (vertex based; bound_box is loose for rotated nodes)."""
    mn = Vector((float("inf"),) * 3)
    mx = Vector((float("-inf"),) * 3)
    for obj in objs:
        if obj.type != "MESH":
            continue
        for vert in obj.data.vertices:
            p = obj.matrix_world @ vert.co
            for k in range(3):
                mn[k] = min(mn[k], p[k])
                mx[k] = max(mx[k], p[k])
    return mn, mx


def check_reimport(key, spec, stats):
    path = MODEL_DIR / spec["filename"]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(path))
    objs = list(bpy.context.scene.objects)
    by_name = {o.name: o for o in objs}
    check(set(by_name) == set(spec["parents"]), f"{path.name} reimport: objects {sorted(by_name)} != {sorted(spec['parents'])}")
    for nname, pname in spec["parents"].items():
        obj = by_name.get(nname)
        if obj is None:
            continue
        check((obj.parent.name if obj.parent else None) == pname,
              f"{path.name} reimport: parent of {nname} is {obj.parent.name if obj.parent else None}, expected {pname}")
        if nname in spec["meshes"]:
            check(obj.type == "MESH", f"{path.name} reimport: {nname} is {obj.type}, expected MESH")
        else:
            check(obj.type == "EMPTY", f"{path.name} reimport: {nname} is {obj.type}, expected EMPTY")
    root_name = [n for n, p in spec["parents"].items() if p is None][0]
    root = by_name.get(root_name)
    if root:
        check(root.location.length < 1e-5, f"{path.name} reimport: root offset {root.location}")
    mesh_objs = [o for o in objs if o.type == "MESH"]
    check(len([o for o in objs if o.type == "CAMERA"]) == 0, f"{path.name} reimport: camera present")
    check(len([o for o in objs if o.type == "LIGHT"]) == 0, f"{path.name} reimport: light present")
    check(len([o for o in objs if o.type == "ARMATURE"]) == 0, f"{path.name} reimport: armature present")
    check(len(bpy.data.actions) == 0, f"{path.name} reimport: actions present")
    total = 0
    for obj in mesh_objs:
        obj.data.calc_loop_triangles()
        tris = len(obj.data.loop_triangles)
        total += tris
        expected = stats["mesh_triangles"].get(obj.name)
        check(expected == tris, f"{path.name} reimport: {obj.name} triangles {tris} != glTF {expected}")
        check(not obj.modifiers, f"{path.name} reimport: {obj.name} has modifiers")
        check(not obj.data.uv_layers, f"{path.name} reimport: {obj.name} has UV layers")
    check(total == stats["triangles"], f"{path.name} reimport: total triangles {total} != {stats['triangles']}")
    mn, mx = bounds_world(mesh_objs)
    # glTF is Y-up; Blender is Z-up: (x, y, z)_blender = (x, -z, y)_gltf.
    for k, axis in enumerate("xyz"):
        gmin = stats["bounds_godot"]["min"]
        gmax = stats["bounds_godot"]["max"]
        if k == 0:
            lo, hi = gmin[0], gmax[0]
        elif k == 1:
            lo, hi = -gmax[2], -gmin[2]
        else:
            lo, hi = gmin[1], gmax[1]
        check(abs(mn[k] - lo) < 2e-3 and abs(mx[k] - hi) < 2e-3,
              f"{path.name} reimport: bounds {axis} {mn[k]:.4f}..{mx[k]:.4f} != {lo}..{hi}")
    mats = list(bpy.data.materials)
    check(len(mats) == stats["material_count"], f"{path.name} reimport: {len(mats)} materials != {stats['material_count']}")
    for mat in mats:
        check(mat.use_nodes, f"{path.name} reimport: material {mat.name} does not use nodes")
        nodes = list(mat.node_tree.nodes)
        check(any(n.type == "BSDF_PRINCIPLED" for n in nodes), f"{path.name} reimport: {mat.name} lacks Principled BSDF")
        check(not any(n.type == "TEX_IMAGE" for n in nodes), f"{path.name} reimport: {mat.name} has an image texture")
    images_with_files = [im.name for im in bpy.data.images if im.filepath]
    check(not images_with_files, f"{path.name} reimport: image datablocks {images_with_files}")
    stats["reimport"] = {
        "objects": len(objs),
        "mesh_objects": sorted(o.name for o in mesh_objs),
        "triangles": total,
        "materials": len(mats),
        "bounds_min": [round(v, 4) for v in mn],
        "bounds_max": [round(v, 4) for v in mx],
    }


# ---------------------------------------------------------------------------
# Source .blend check
# ---------------------------------------------------------------------------

def find_layer_collection(layer_coll, name):
    if layer_coll.collection.name == name:
        return layer_coll
    for child in layer_coll.children:
        found = find_layer_collection(child, name)
        if found is not None:
            return found
    return None


def check_blend():
    check(BLEND.exists(), f"missing {BLEND}")
    if not BLEND.exists():
        return {}
    check(BLEND.stat().st_size < 15 * 1024 * 1024, "blend file is >= 15 MB")
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    coll_names = sorted(c.name for c in bpy.data.collections)
    check(coll_names == sorted(["Warrior", "Wolf", "Pine", "Rock", "Campfire", "Showcase"]),
          f"blend collections: {coll_names}")
    sfx = {}
    for key, spec in SPECS.items():
        root_name = [n for n, p in spec["parents"].items() if p is None][0]
        coll = bpy.data.collections.get(root_name)
        if coll is None:
            continue
        names = sorted(o.name for o in coll.objects)
        check(names == sorted(spec["parents"]), f"blend collection {root_name}: objects {names}")
        root = bpy.data.objects.get(root_name)
        if root:
            check(root.location.length < 1e-6, f"blend: source root {root_name} is not at the origin")
        lc = find_layer_collection(bpy.context.view_layer.layer_collection, root_name)
        check(lc is not None and lc.exclude, f"blend: source collection {root_name} should be excluded from the view layer")
        sfx[key] = {"collection": root_name, "objects": names}
        if key == "warrior":
            pivot = bpy.data.objects.get("SwordPivot")
            sword = bpy.data.objects.get("Sword")
            check(pivot is not None and pivot.parent and pivot.parent.name == "Warrior", "blend: SwordPivot parent")
            check(sword is not None and sword.parent and sword.parent.name == "SwordPivot", "blend: Sword parent")
            if pivot:
                loc = pivot.location
                rot = pivot.rotation_euler
                check(all(abs(a - b) < 1e-4 for a, b in zip(loc, (-0.35, -0.155, 1.00))), f"blend: SwordPivot location {loc}")
                check(abs(math.degrees(rot.x) - 22.0) < 0.1 and abs(math.degrees(rot.y) + 8.0) < 0.1,
                      f"blend: SwordPivot rest rotation {tuple(math.degrees(v) for v in rot)}")
            if sword:
                max_z = max(v.co.z for v in sword.data.vertices)
                min_z = min(v.co.z for v in sword.data.vertices)
                check(abs(max_z - 0.925) < 1e-3, f"blend: sword blade local Z max {max_z}")
                check(min_z < -0.17, f"blend: sword pommel local Z min {min_z}")
                check(max(abs(v.co.y) for v in sword.data.vertices) <= 0.05,
                      "blend: sword thickness should be along local Y")
    showcase = bpy.data.collections.get("Showcase")
    instances = [o for o in (showcase.objects if showcase else []) if o.instance_type == "COLLECTION"]
    check(len(instances) == 5, f"blend: Showcase has {len(instances)} collection instances, expected 5")
    root_names = {[n for n, p in spec["parents"].items() if p is None][0] for spec in SPECS.values()}
    check(all(o.instance_collection and o.instance_collection.name in root_names for o in instances),
          "blend: Showcase instance without an asset collection")
    check(bpy.context.scene.camera is not None, "blend: no scene camera in Showcase")
    check("README_NORTH_TRACT" in bpy.data.texts, "blend: README text datablock is missing")
    orphan_meshes = [m.name for m in bpy.data.meshes if m.users == 0]
    orphan_mats = [m.name for m in bpy.data.materials if m.users == 0]
    check(not orphan_meshes, f"blend: orphan meshes {orphan_meshes}")
    check(not orphan_mats, f"blend: orphan materials {orphan_mats}")
    return {
        "file": "art-source/blender/north_tract_assets.blend",
        "bytes": BLEND.stat().st_size,
        "collections": coll_names,
        "asset_collections": sfx,
        "showcase_instances": len(instances),
        "objects_total": len(bpy.data.objects),
        "orphan_meshes": 0,
        "orphan_materials": 0,
    }


def main():
    print("VERIFY_START models=%s" % MODEL_DIR)
    summary = {"models": {}}
    for key, spec in SPECS.items():
        stats = check_glb(key, spec)
        summary["models"][key] = stats
        check_reimport(key, spec, stats)
        print(f"CHECKED {key}: {stats['bytes']} B, {stats['node_count']} nodes, {stats['triangles']} tris, "
              f"{stats['material_count']} materials, size={stats['bounds_godot']['size']}")
    summary["blend"] = check_blend()
    total_bytes = sum(s["bytes"] for s in summary["models"].values())
    check(total_bytes < 4_000_000, f"sum of GLBs {total_bytes} >= 4,000,000 bytes")
    summary["glb_total_bytes"] = total_bytes
    print("VERIFY_SUMMARY_BEGIN")
    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    print("VERIFY_SUMMARY_END")
    if ERRORS:
        print("VERIFY_FAILED count=%d" % len(ERRORS))
        for e in ERRORS:
            print(" -", e)
        sys.exit(1)
    print("VERIFY_OK all checks passed; glb_total_bytes=%d" % total_bytes)


if __name__ == "__main__":
    main()
