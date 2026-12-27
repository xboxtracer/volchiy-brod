#!/usr/bin/env python3
"""Verify the exported GLBs and the Blender source.

Run headless with Blender 5.3.1:

    blender --background --factory-startup --python art-source/blender/verify_assets.py

The script performs three independent checks:
  1. Parses every GLB container and validates structure, names, node hierarchy,
     transforms, bounds, triangle counts, materials and the absence of external
     data (URIs, images, textures, cameras, lights). Warrior and wolf are rigged:
     for them the skin, its joints, the per-vertex weights (two bones, sum 1) and
     the six animation clips are validated as well, while pine/rock/campfire must
     stay static.
  2. Re-imports every GLB into a clean Blender scene and compares names, types,
     parents, bounds, triangle counts and materials (plus armatures, vertex
     groups and actions for the rigged assets).
  3. Opens north_tract_assets.blend and checks the editable source collections,
     the armatures with their six actions per character, the sword skinned to
     hand.R, the skin weights, the Showcase collection and the absence of orphans.

Exit code is non-zero when any check fails.
"""

from __future__ import annotations

import hashlib
import json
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
        "rigged": True,
        # Every node of the GLB: the two scene nodes, the two skinned meshes and
        # the 21 skeleton joints (the sword is skinned, so there is no SwordPivot
        # node any more).
        "parents": {
            "Warrior": None,
            "WarriorSkeleton": "Warrior",
            "WarriorBody": "WarriorSkeleton",
            "Sword": "WarriorSkeleton",
            "hips": "WarriorSkeleton",
            "spine": "hips",
            "chest": "spine",
            "neck": "chest",
            "head": "neck",
            "clavicle.L": "chest",
            "upperarm.L": "clavicle.L",
            "forearm.L": "upperarm.L",
            "hand.L": "forearm.L",
            "clavicle.R": "chest",
            "upperarm.R": "clavicle.R",
            "forearm.R": "upperarm.R",
            "hand.R": "forearm.R",
            "thigh.L": "hips",
            "shin.L": "thigh.L",
            "foot.L": "shin.L",
            "toe.L": "foot.L",
            "thigh.R": "hips",
            "shin.R": "thigh.R",
            "foot.R": "shin.R",
            "toe.R": "foot.R",
        },
        "joints": [
            "hips", "spine", "chest", "neck", "head",
            "clavicle.L", "upperarm.L", "forearm.L", "hand.L",
            "clavicle.R", "upperarm.R", "forearm.R", "hand.R",
            "thigh.L", "shin.L", "foot.L", "toe.L",
            "thigh.R", "shin.R", "foot.R", "toe.R",
        ],
        # clip: (length in seconds, tolerance)
        "clips": {
            "Idle": (2.0, 0.02), "Walk": (0.8, 0.02), "Run": (0.5333, 0.02),
            "Attack": (0.6, 0.02), "Hurt": (0.4, 0.02), "Death": (1.5, 0.02),
        },
        # Blender objects after a re-import (joints become bones, not objects).
        "objects": {"Warrior": None, "WarriorSkeleton": "Warrior",
                    "WarriorBody": "WarriorSkeleton", "Sword": "WarriorSkeleton"},
        "identity_nodes": ["Warrior", "WarriorSkeleton", "WarriorBody", "Sword"],
        "armature": ("WarriorSkeleton", "Warrior"),
        # the sword is rigidly weighted to this joint of the right hand
        "rigid": ("Sword", "hand.R"),
        "meshes": {"WarriorBody", "Sword"},
        "tris": (1500, 4500),
        "material_count": 14,
        "size": {"x": (1.0, 1.3), "y": (1.78, 1.92), "z": (0.75, 1.05)},
        "mesh_tris": {"WarriorBody": (2500, 3800), "Sword": (250, 600)},
    },
    "knight": {
        "filename": "knight.glb",
        "rigged": True,
        # Root, armature, body, the sword skinned to hand.R and the 21 joints.
        "parents": {
            "Knight": None,
            "KnightSkeleton": "Knight",
            "KnightBody": "KnightSkeleton",
            "KnightSword": "KnightSkeleton",
            "hips": "KnightSkeleton",
            "spine": "hips",
            "chest": "spine",
            "neck": "chest",
            "head": "neck",
            "clavicle.L": "chest",
            "upperarm.L": "clavicle.L",
            "forearm.L": "upperarm.L",
            "hand.L": "forearm.L",
            "clavicle.R": "chest",
            "upperarm.R": "clavicle.R",
            "forearm.R": "upperarm.R",
            "hand.R": "forearm.R",
            "thigh.L": "hips",
            "shin.L": "thigh.L",
            "foot.L": "shin.L",
            "toe.L": "foot.L",
            "thigh.R": "hips",
            "shin.R": "thigh.R",
            "foot.R": "shin.R",
            "toe.R": "foot.R",
        },
        "joints": [
            "hips", "spine", "chest", "neck", "head",
            "clavicle.L", "upperarm.L", "forearm.L", "hand.L",
            "clavicle.R", "upperarm.R", "forearm.R", "hand.R",
            "thigh.L", "shin.L", "foot.L", "toe.L",
            "thigh.R", "shin.R", "foot.R", "toe.R",
        ],
        # the knight's cut is slower than the warrior's: 24 frames = 0.8 s
        "clips": {
            "Idle": (2.0, 0.02), "Walk": (0.8, 0.02), "Run": (0.5333, 0.02),
            "Attack": (0.8, 0.02), "Hurt": (0.4, 0.02), "Death": (1.5, 0.02),
        },
        "objects": {"Knight": None, "KnightSkeleton": "Knight", "KnightBody": "KnightSkeleton",
                    "KnightSword": "KnightSkeleton"},
        "identity_nodes": ["Knight", "KnightSkeleton", "KnightBody", "KnightSword"],
        "armature": ("KnightSkeleton", "Knight"),
        # the longsword is rigidly weighted to this joint of the right hand
        "rigid": ("KnightSword", "hand.R"),
        "meshes": {"KnightBody", "KnightSword"},
        "tris": (3300, 5300),
        "material_count": 10,
        "size": {"x": (1.00, 1.28), "y": (2.05, 2.32), "z": (0.85, 1.15)},
        "mesh_tris": {"KnightBody": (3000, 4400), "KnightSword": (420, 700)},
    },
    "wolf": {
        "filename": "wolf.glb",
        "rigged": True,
        "parents": {
            "Wolf": None,
            "WolfSkeleton": "Wolf",
            "WolfBody": "WolfSkeleton",
            "hips": "WolfSkeleton",
            "spine": "hips",
            "chest": "spine",
            "neck": "chest",
            "head": "neck",
            "frontleg.L": "chest",
            "frontshin.L": "frontleg.L",
            "frontfoot.L": "frontshin.L",
            "frontleg.R": "chest",
            "frontshin.R": "frontleg.R",
            "frontfoot.R": "frontshin.R",
            "tail": "hips",
            "tail.tip": "tail",
            "hindthigh.L": "hips",
            "hindshin.L": "hindthigh.L",
            "hindfoot.L": "hindshin.L",
            "hindthigh.R": "hips",
            "hindshin.R": "hindthigh.R",
            "hindfoot.R": "hindshin.R",
        },
        "joints": [
            "hips", "spine", "chest", "neck", "head",
            "frontleg.L", "frontshin.L", "frontfoot.L",
            "frontleg.R", "frontshin.R", "frontfoot.R",
            "tail", "tail.tip",
            "hindthigh.L", "hindshin.L", "hindfoot.L",
            "hindthigh.R", "hindshin.R", "hindfoot.R",
        ],
        "clips": {
            "Idle": (2.0, 0.02), "Walk": (0.8, 0.02), "Run": (0.5333, 0.02),
            "Attack": (1.0, 0.02), "Hurt": (0.4, 0.02), "Death": (1.2, 0.02),
        },
        "objects": {"Wolf": None, "WolfSkeleton": "Wolf", "WolfBody": "WolfSkeleton"},
        "identity_nodes": ["Wolf", "WolfSkeleton", "WolfBody"],
        "armature": ("WolfSkeleton", "Wolf"),
        "rigid": None,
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

for _spec in SPECS.values():
    _spec.setdefault("rigged", False)
    _spec.setdefault("objects", {n: p for n, p in _spec["parents"].items()})
    _spec.setdefault("identity_nodes", list(_spec["parents"]))
    _spec.setdefault("armature", None)
    _spec.setdefault("rigid", None)
    _spec.setdefault("joints", [])
    _spec.setdefault("clips", {})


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


COMPONENT_FORMATS = {5121: ("B", 1), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}
TYPE_COMPONENTS = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def read_accessor(doc, bin_chunk, accessor_index, label=""):
    """Decode any tightly-packed accessor from the embedded BIN chunk."""
    acc = doc["accessors"][accessor_index]
    ctype = acc.get("componentType")
    atype = acc.get("type")
    if not check(ctype in COMPONENT_FORMATS, f"{label}: accessor {accessor_index} componentType {ctype}"):
        return []
    if not check(atype in TYPE_COMPONENTS, f"{label}: accessor {accessor_index} type {atype}"):
        return []
    check("sparse" not in acc, f"{label}: accessor {accessor_index} is sparse")
    fmt, size = COMPONENT_FORMATS[ctype]
    ncomp = TYPE_COMPONENTS[atype]
    bv = doc["bufferViews"][acc["bufferView"]]
    base = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    stride = bv.get("byteStride") or size * ncomp
    count = acc["count"]
    check(base + max(0, count - 1) * stride + size * ncomp <= len(bin_chunk),
          f"{label}: accessor {accessor_index} runs past the BIN chunk")
    return [struct.unpack_from("<" + fmt * ncomp, bin_chunk, base + i * stride) for i in range(count)]


def read_time_accessor(doc, bin_chunk, accessor_index, label=""):
    acc = doc["accessors"][accessor_index]
    check(acc.get("type") == "SCALAR" and acc.get("componentType") == 5126,
          f"{label}: animation input {accessor_index} is not a float SCALAR")
    check("min" in acc and "max" in acc, f"{label}: animation input {accessor_index} lacks min/max")
    values = [v[0] for v in read_accessor(doc, bin_chunk, accessor_index, label)]
    if "min" in acc and values:
        check(abs(acc["min"][0] - values[0]) < 1e-5 and abs(acc["max"][0] - values[-1]) < 1e-5,
              f"{label}: animation input {accessor_index} min/max disagree with the data")
    return values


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
    if spec["rigged"]:
        check(len(doc.get("skins", [])) == 1, f"{name}: expected exactly one skin, got {len(doc.get('skins', []))}")
        check(len(doc.get("animations", [])) == len(spec["clips"]),
              f"{name}: {len(doc.get('animations', []))} clips != {len(spec['clips'])}")
    else:
        for forbidden in ("skins", "animations"):
            check(not doc.get(forbidden), f"{name}: unexpected {forbidden}")
    for forbidden in ("images", "textures", "samplers", "cameras"):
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
    for nname in spec["identity_nodes"]:
        check(is_identity_trs(nodes[node_by_name[nname]]),
              f"{name}: {nname} should have an identity local transform")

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

    rig = {}
    if spec["rigged"]:
        rig = check_skin(doc, bin_chunk, spec, node_by_name, world, name)
        rig["clips"] = check_clips(doc, bin_chunk, spec, node_by_name, name)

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
        "skins": len(doc.get("skins", [])),
        "animations": sorted(a.get("name") for a in doc.get("animations", [])),
    }
    if rig:
        stats["rig"] = rig
    return stats


def check_skin(doc, bin_chunk, spec, node_by_name, world, name):
    """Skin, joint list, per-vertex weights and the rigid sword binding."""
    skin = doc["skins"][0]
    joints = skin.get("joints", [])
    joint_names = [doc["nodes"][j].get("name") for j in joints]
    check(len(joints) == len(spec["joints"]),
          f"{name}: {len(joints)} joints != {len(spec['joints'])}")
    check(sorted(joint_names) == sorted(spec["joints"]),
          f"{name}: joint names {sorted(joint_names)} != {sorted(spec['joints'])}")
    check(len(set(joints)) == len(joints), f"{name}: a node is listed twice as a joint")
    check("skeleton" not in skin or not skin["skeleton"],
          f"{name}: skin.skeleton is {skin.get('skeleton')}, expected the armature node")
    check("inverseBindMatrices" in skin, f"{name}: skin lacks inverseBindMatrices")
    if "inverseBindMatrices" in skin:
        ibm = read_accessor(doc, bin_chunk, skin["inverseBindMatrices"], name)
        check(len(ibm) == len(joints), f"{name}: {len(ibm)} bind matrices != {len(joints)} joints")
    # every mesh node is skinned, and every vertex is influenced by at most two
    # joints with weights normalised to one
    skinned = sorted(n for n, i in node_by_name.items() if "mesh" in doc["nodes"][i])
    check(skinned == sorted(spec["meshes"]), f"{name}: skinned meshes {skinned} != {sorted(spec['meshes'])}")
    max_influences = 0
    for nname in skinned:
        node = doc["nodes"][node_by_name[nname]]
        check(node.get("skin") == 0, f"{name}: {nname} is not bound to skin 0")
        for prim in doc["meshes"][node["mesh"]]["primitives"]:
            attrs = prim.get("attributes", {})
            if not check("JOINTS_0" in attrs and "WEIGHTS_0" in attrs,
                         f"{name}: {nname} primitive lacks JOINTS_0/WEIGHTS_0"):
                continue
            j_arr = read_accessor(doc, bin_chunk, attrs["JOINTS_0"], name)
            w_arr = read_accessor(doc, bin_chunk, attrs["WEIGHTS_0"], name)
            check(len(j_arr) == len(w_arr), f"{name}: {nname} JOINTS_0/WEIGHTS_0 counts differ")
            for js, ws in zip(j_arr, w_arr):
                for j in js:
                    check(j < len(joints), f"{name}: {nname} joint index {j} >= {len(joints)}")
                total = sum(ws)
                check(abs(total - 1.0) < 1e-3, f"{name}: {nname} weights sum to {total:.4f}")
                used = sum(1 for w in ws if w > 1e-6)
                max_influences = max(max_influences, used)
                check(used <= 2, f"{name}: {nname} vertex has {used} influences")
    rigid_ok = True
    if spec["rigid"]:
        mesh_name, bone_name = spec["rigid"]
        bone = joint_names.index(bone_name)
        node = doc["nodes"][node_by_name[mesh_name]]
        for prim in doc["meshes"][node["mesh"]]["primitives"]:
            attrs = prim["attributes"]
            j_arr = read_accessor(doc, bin_chunk, attrs["JOINTS_0"], name)
            w_arr = read_accessor(doc, bin_chunk, attrs["WEIGHTS_0"], name)
            for js, ws in zip(j_arr, w_arr):
                if js[0] != bone or abs(ws[0] - 1.0) > 1e-3:
                    rigid_ok = False
        check(rigid_ok, f"{name}: {mesh_name} is not rigidly weighted to {bone_name}")
    # the sword reaches the right hand and stays clear of the left one
    sword_hold = {}
    if spec["rigid"]:
        mesh_name, bone_name = spec["rigid"]
        hand_r = transform_point(world(node_by_name[bone_name]), (0.0, 0.0, 0.0))
        hand_l = transform_point(world(node_by_name["hand.L"]), (0.0, 0.0, 0.0))
        mn = [float("inf")] * 3
        mx = [float("-inf")] * 3
        node = doc["nodes"][node_by_name[mesh_name]]
        for prim in doc["meshes"][node["mesh"]]["primitives"]:
            for pos in read_positions(doc, bin_chunk, prim["attributes"]["POSITION"]):
                for k in range(3):
                    mn[k] = min(mn[k], pos[k])
                    mx[k] = max(mx[k], pos[k])
        sword_hold = {"right_hand": [round(v, 4) for v in hand_r], "left_hand": [round(v, 4) for v in hand_l],
                      "bounds_min": [round(v, 4) for v in mn], "bounds_max": [round(v, 4) for v in mx]}
        check(all(mn[k] - 0.12 <= hand_r[k] <= mx[k] + 0.12 for k in range(3)),
              f"{name}: the sword is not held in the right hand ({hand_r})")
        check(mx[1] - mn[1] > 0.85, f"{name}: the sword does not stand up along the blade")
        check(mx[2] - mn[2] > 0.22, f"{name}: the sword is not tilted forward")
        gap = max(max(mn[k] - hand_l[k], hand_l[k] - mx[k], 0.0) for k in range(3))
        check(gap > 0.25, f"{name}: the sword is too close to the left hand (gap {gap:.3f})")
    return {
        "joints": joint_names,
        "joint_count": len(joints),
        "rest_bones": sum(1 for j in joints if not is_identity_trs(doc["nodes"][j])),
        "max_influences": max_influences,
        "rigid_ok": rigid_ok,
        "sword": sword_hold,
    }


def check_clips(doc, bin_chunk, spec, node_by_name, name):
    """The six clips: names, lengths, and full coverage of every joint."""
    seen = {}
    out = {}
    joint_names = set(spec["joints"])
    for anim in doc.get("animations", []):
        cname = anim.get("name")
        seen[cname] = seen.get(cname, 0) + 1
        if cname not in spec["clips"]:
            check(False, f"{name}: unexpected clip {cname!r}")
            continue
        expected, tol = spec["clips"][cname]
        starts = set()
        ends = set()
        for sampler in anim["samplers"]:
            check(sampler.get("interpolation", "LINEAR") == "LINEAR",
                  f"{name}: clip {cname} interpolation {sampler.get('interpolation')}")
            times = read_time_accessor(doc, bin_chunk, sampler["input"], name)
            values = doc["accessors"][sampler["output"]]
            check(values["count"] == len(times), f"{name}: clip {cname} sampler counts differ")
            check(all(b >= a for a, b in zip(times, times[1:])),
                  f"{name}: clip {cname} key times are not sorted")
            starts.add(round(times[0], 4))
            ends.add(round(times[-1], 4))
        check(all(abs(v) < 1e-4 for v in starts), f"{name}: clip {cname} does not start at 0: {sorted(starts)}")
        check(all(abs(v - expected) <= tol for v in ends),
              f"{name}: clip {cname} ends at {sorted(ends)}, expected {expected}")
        targets = {}
        for ch in anim["channels"]:
            target = ch["target"]
            tname = doc["nodes"][target["node"]].get("name")
            check(tname in joint_names, f"{name}: clip {cname} animates non-joint node {tname}")
            targets.setdefault(tname, set()).add(target["path"])
        check(set(targets) == joint_names,
              f"{name}: clip {cname} leaves joints {sorted(joint_names ^ set(targets))} unkeyed")
        for tname, paths in targets.items():
            check(paths == {"translation", "rotation", "scale"},
                  f"{name}: clip {cname} keys {tname} only on {sorted(paths)}")
        out[cname] = {
            "length": round(max(ends), 4) if ends else 0.0,
            "channels": len(anim["channels"]),
            "samples": len(anim["samplers"]),
        }
    for cname in spec["clips"]:
        check(seen.get(cname) == 1, f"{name}: clip {cname} appears {seen.get(cname, 0)} times")
    return out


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
    # Blender's glTF importer adds one shared helper object (the bone custom
    # shape) in the collection "glTF_not_exported". It is not part of the asset.
    helpers = {o.name for o in objs if any(c.name == "glTF_not_exported" for c in o.users_collection)}
    asset_objs = [o for o in objs if o.name not in helpers]
    by_name = {o.name: o for o in asset_objs}
    check(set(by_name) == set(spec["objects"]),
          f"{path.name} reimport: objects {sorted(by_name)} != {sorted(spec['objects'])}")
    for nname, pname in spec["objects"].items():
        obj = by_name.get(nname)
        if obj is None:
            continue
        check((obj.parent.name if obj.parent else None) == pname,
              f"{path.name} reimport: parent of {nname} is {obj.parent.name if obj.parent else None}, expected {pname}")
        if nname in spec["meshes"]:
            check(obj.type == "MESH", f"{path.name} reimport: {nname} is {obj.type}, expected MESH")
        elif spec["armature"] and nname == spec["armature"][0]:
            check(obj.type == "ARMATURE", f"{path.name} reimport: {nname} is {obj.type}, expected ARMATURE")
        else:
            check(obj.type == "EMPTY", f"{path.name} reimport: {nname} is {obj.type}, expected EMPTY")
    root_name = [n for n, p in spec["objects"].items() if p is None][0]
    root = by_name.get(root_name)
    if root:
        check(root.location.length < 1e-5, f"{path.name} reimport: root offset {root.location}")
    mesh_objs = [o for o in asset_objs if o.type == "MESH"]
    check(len([o for o in asset_objs if o.type == "CAMERA"]) == 0, f"{path.name} reimport: camera present")
    check(len([o for o in asset_objs if o.type == "LIGHT"]) == 0, f"{path.name} reimport: light present")
    armatures = [o for o in asset_objs if o.type == "ARMATURE"]
    check(len(armatures) == (1 if spec["rigged"] else 0),
          f"{path.name} reimport: armatures {[o.name for o in armatures]}")
    actions = sorted(a.name for a in bpy.data.actions)
    check(actions == (sorted(spec["clips"]) if spec["rigged"] else []),
          f"{path.name} reimport: actions {actions} != {sorted(spec['clips'])}")
    rig = {}
    if spec["armature"]:
        arm = by_name.get(spec["armature"][0])
        if arm:
            bones = sorted(b.name for b in arm.data.bones)
            check(bones == sorted(spec["joints"]), f"{path.name} reimport: bones {bones} != {sorted(spec['joints'])}")
            fps = bpy.context.scene.render.fps / bpy.context.scene.render.fps_base
            lengths = {}
            for action in bpy.data.actions:
                frames = action.frame_range
                lengths[action.name] = round((frames[1] - frames[0]) / fps, 4)
                expected, tol = spec["clips"][action.name]
                check(abs(lengths[action.name] - expected) <= tol,
                      f"{path.name} reimport: action {action.name} lasts {lengths[action.name]}s != {expected}")
            rig = {"bones": len(arm.data.bones), "actions": actions, "clip_lengths": lengths}
        for mesh in mesh_objs:
            influences = sorted({len(v.groups) for v in mesh.data.vertices})
            check(influences and set(influences) <= {1, 2},
                  f"{path.name} reimport: {mesh.name} influence counts {influences}")
            check(all(abs(sum(g.weight for g in v.groups) - 1.0) < 1e-3 for v in mesh.data.vertices),
                  f"{path.name} reimport: {mesh.name} vertex weights do not sum to 1")
            check(sorted(g.name for g in mesh.vertex_groups) == sorted(spec["joints"]),
                  f"{path.name} reimport: {mesh.name} vertex groups {sorted(g.name for g in mesh.vertex_groups)}")
        if spec["rigid"]:
            mesh_name, bone_name = spec["rigid"]
            mesh = by_name.get(mesh_name)
            if mesh:
                rigid = all(len(v.groups) == 1 and abs(v.groups[0].weight - 1.0) < 1e-3
                            and mesh.vertex_groups[v.groups[0].group].name == bone_name
                            for v in mesh.data.vertices)
                check(rigid, f"{path.name} reimport: {mesh_name} is not rigidly weighted to {bone_name}")
    total = 0
    for obj in mesh_objs:
        obj.data.calc_loop_triangles()
        tris = len(obj.data.loop_triangles)
        total += tris
        expected = stats["mesh_triangles"].get(obj.name)
        check(expected == tris, f"{path.name} reimport: {obj.name} triangles {tris} != glTF {expected}")
        if spec["rigged"]:
            check([m.type for m in obj.modifiers] == ["ARMATURE"],
                  f"{path.name} reimport: {obj.name} modifiers {[m.type for m in obj.modifiers]}")
            check(all(m.object is not None and m.object.name == spec["armature"][0] for m in obj.modifiers),
                  f"{path.name} reimport: {obj.name} has the wrong armature modifier")
        else:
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
        "objects": len(asset_objs),
        "helper_objects": sorted(helpers),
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
    check(coll_names == sorted(["Warrior", "Knight", "Wolf", "Pine", "Rock", "Campfire", "Showcase"]),
          f"blend collections: {coll_names}")
    sfx = {}
    for key, spec in SPECS.items():
        root_name = [n for n, p in spec["parents"].items() if p is None][0]
        coll = bpy.data.collections.get(root_name)
        if coll is None:
            continue
        names = sorted(o.name for o in coll.objects)
        check(names == sorted(spec["objects"]), f"blend collection {root_name}: objects {names}")
        root = bpy.data.objects.get(root_name)
        if root:
            check(root.location.length < 1e-6, f"blend: source root {root_name} is not at the origin")
        lc = find_layer_collection(bpy.context.view_layer.layer_collection, root_name)
        check(lc is not None and lc.exclude, f"blend: source collection {root_name} should be excluded from the view layer")
        sfx[key] = {"collection": root_name, "objects": names}
        if spec["armature"]:
            arm_name = spec["armature"][0]
            arm = bpy.data.objects.get(arm_name)
            check(arm is not None and arm.type == "ARMATURE", f"blend: {arm_name} is not an armature")
            if arm:
                bones = sorted(b.name for b in arm.data.bones)
                check(bones == sorted(spec["joints"]), f"blend: {arm_name} bones {bones} != {sorted(spec['joints'])}")
                tracks = arm.animation_data.nla_tracks if arm.animation_data else []
                check(sorted(t.name for t in tracks) == sorted(spec["clips"]),
                      f"blend: {arm_name} NLA tracks {sorted(t.name for t in tracks)} != {sorted(spec['clips'])}")
                for track in tracks:
                    check(len(track.strips) == 1 and track.strips[0].action is not None,
                          f"blend: {arm_name} track {track.name} does not carry exactly one action")
                sfx[key]["bones"] = len(arm.data.bones)
                sfx[key]["tracks"] = sorted(t.name for t in tracks)
            for mesh_name in spec["meshes"]:
                mesh = bpy.data.objects.get(mesh_name)
                if mesh is None:
                    continue
                check(mesh.parent is not None and mesh.parent.name == arm_name,
                      f"blend: {mesh_name} parent is {mesh.parent and mesh.parent.name}, expected {arm_name}")
                check(sorted(g.name for g in mesh.vertex_groups) == sorted(spec["joints"]),
                      f"blend: {mesh_name} vertex groups {sorted(g.name for g in mesh.vertex_groups)}")
        if spec["rigid"]:
            mesh_name, bone_name = spec["rigid"]
            mesh = bpy.data.objects.get(mesh_name)
            if mesh:
                rigid = all(len(v.groups) == 1 and abs(v.groups[0].weight - 1.0) < 1e-3
                            and mesh.vertex_groups[v.groups[0].group].name == bone_name
                            for v in mesh.data.vertices)
                check(rigid, f"blend: {mesh_name} is not rigidly weighted to {bone_name}")
    rigged = [spec for spec in SPECS.values() if spec["rigged"]]
    rigged_clips = sorted({c for spec in rigged for c in spec["clips"]})
    action_names = sorted(a.name for a in bpy.data.actions)
    check(len(action_names) == len(rigged) * len(rigged_clips),
          f"blend: {len(action_names)} actions, expected {len(rigged) * len(rigged_clips)}")
    for clip in rigged_clips:
        check(sum(1 for n in action_names if n == clip or n.startswith(clip + ".")) == len(rigged),
              f"blend: expected {len(rigged)} {clip} actions, got {[n for n in action_names if n.startswith(clip)]}")
    showcase = bpy.data.collections.get("Showcase")
    instances = [o for o in (showcase.objects if showcase else []) if o.instance_type == "COLLECTION"]
    check(len(instances) == len(rigged) + 3,
          f"blend: Showcase has {len(instances)} collection instances, expected {len(rigged) + 3}")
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
        "actions": len(action_names),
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
              f"{stats['material_count']} materials, size={stats['bounds_godot']['size']}, "
              f"skins={stats['skins']}, clips={len(stats['animations'])}")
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
