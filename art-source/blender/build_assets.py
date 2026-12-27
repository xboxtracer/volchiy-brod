#!/usr/bin/env python3
"""Build the six original low-poly assets for "Volchiy Brod - Severny Trakt".

Run with Blender 5.3.1 (headless):

    blender --background --factory-startup --python art-source/blender/build_assets.py

The script is deterministic, uses no external assets and writes:
    godot/assets/models/{warrior,wolf,knight,pine,rock,campfire}.glb
    art-source/blender/north_tract_assets.blend

Authoring convention (Blender): +Z is up, the asset faces -Y.
glTF export converts this to the Godot convention: +Y is up, the asset faces +Z.
All geometry below is authored directly in Blender metres and the exported node
transforms are kept identity for roots: the resting pose of every sword is baked
into its vertices, so both blades follow the right hand rigidly.
"""

import math
import random
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MODEL_DIR = ROOT / "godot" / "assets" / "models"
BLEND_PATH = HERE / "north_tract_assets.blend"


# ---------------------------------------------------------------------------
# Materials (Principled BSDF, flat colours, no textures / images)
# ---------------------------------------------------------------------------

MATERIAL_SPECS = {
    # warrior
    "Skin":        dict(color="#C69A77", rough=0.72),
    "Hair":        dict(color="#7C5234", rough=0.88),
    "SteelDark":   dict(color="#3B4148", rough=0.45, metal=0.80),
    "SteelLight":  dict(color="#8B969D", rough=0.32, metal=0.85),
    "LeatherDark": dict(color="#32251B", rough=0.85),
    "LeatherMid":  dict(color="#61442E", rough=0.80),
    "ClothRed":    dict(color="#7D332D", rough=0.92),
    "ClothRedDark": dict(color="#552522", rough=0.92),
    "Ochre":       dict(color="#A57A42", rough=0.85),
    "ClothDark":   dict(color="#2C2F34", rough=0.92),
    "FurGrey":     dict(color="#777164", rough=0.95),
    "FurLight":    dict(color="#A49A85", rough=0.95),
    "WoodDark":    dict(color="#483527", rough=0.88),
    "EyeDark":     dict(color="#151210", rough=0.45),
    # wolf
    "FurDark":     dict(color="#514C43", rough=0.95),
    "FurMid":      dict(color="#70695C", rough=0.95),
    "FurPale":     dict(color="#B8B09C", rough=0.95),
    "FurLegDark":  dict(color="#36322D", rough=0.95),
    "NoseBlack":   dict(color="#171513", rough=0.42),
    "EyeAmber":    dict(color="#D9A43B", rough=0.30, emission="#B77A1E", emission_strength=0.35),
    "EarInner":    dict(color="#8A746C", rough=0.90),
    # pine
    "BarkDark":    dict(color="#3A2B20", rough=0.95),
    "BarkMid":     dict(color="#59422E", rough=0.90),
    "NeedleDark":  dict(color="#1E382C", rough=0.95),
    "NeedleMid":   dict(color="#2D4E3B", rough=0.95),
    "NeedleLight": dict(color="#436550", rough=0.95),
    "Snow":        dict(color="#D2DEE0", rough=0.80),
    # rock
    "StoneBase":   dict(color="#696E71", rough=0.92),
    "StoneLight":  dict(color="#8A9092", rough=0.90),
    "StoneDark":   dict(color="#4A5054", rough=0.95),
    "Lichen":      dict(color="#5E684F", rough=0.95),
    # campfire
    "FireStone":   dict(color="#6C6D6B", rough=0.95),
    "FireStoneLight": dict(color="#8A8B86", rough=0.92),
    "FireStoneDark": dict(color="#484B4D", rough=0.95),
    "Ash":         dict(color="#282725", rough=1.00),
    "CharredWood": dict(color="#2A211C", rough=0.95),
    "WoodCut":     dict(color="#6D5238", rough=0.88),
    "EmberOrange": dict(color="#E85B1D", rough=0.80, emission="#F15A1A", emission_strength=1.0),
    "EmberYellow": dict(color="#FFC24A", rough=0.80, emission="#FFC24A", emission_strength=1.0),
    "FlameRed":    dict(color="#C43A1E", rough=0.90, emission="#D8401F", emission_strength=1.0),
    "FlameOrange": dict(color="#F07A24", rough=0.90, emission="#F27A25", emission_strength=1.0),
    "FlameYellow": dict(color="#FFD35C", rough=0.90, emission="#FFD35C", emission_strength=1.0),
    # knight
    "GoldBright":  dict(color="#D9A93C", rough=0.26, metal=0.95),
    "GoldMid":     dict(color="#B4862C", rough=0.34, metal=0.92),
    "GoldDark":    dict(color="#7E5C1C", rough=0.46, metal=0.88),
    "SilverLight": dict(color="#C9CFD4", rough=0.24, metal=0.92),
    "SilverDark":  dict(color="#8E979E", rough=0.40, metal=0.85),
    "ClothCream":  dict(color="#E2D9C4", rough=0.92),
    "ClothCreamDark": dict(color="#B9AB8E", rough=0.92),
    "GemRed":      dict(color="#8A1F24", rough=0.30),
}

MATS = {}


def srgb_to_linear(channel):
    if channel <= 0.04045:
        return channel / 12.92
    return ((channel + 0.055) / 1.055) ** 2.4


def hex_to_linear(hex_color):
    h = hex_color.lstrip("#")
    return tuple(srgb_to_linear(int(h[i:i + 2], 16) / 255.0) for i in (0, 2, 4))


def make_materials():
    global MATS
    MATS = {}
    for name, spec in MATERIAL_SPECS.items():
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        col = hex_to_linear(spec["color"])
        rgba = (*col, 1.0)
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Roughness"].default_value = spec.get("rough", 0.8)
        bsdf.inputs["Metallic"].default_value = spec.get("metal", 0.0)
        if "emission" in spec:
            bsdf.inputs["Emission Color"].default_value = (*hex_to_linear(spec["emission"]), 1.0)
            bsdf.inputs["Emission Strength"].default_value = spec.get("emission_strength", 1.0)
        else:
            bsdf.inputs["Emission Strength"].default_value = 0.0
        # viewport / Workbench display values
        mat.diffuse_color = rgba
        mat.metallic = spec.get("metal", 0.0)
        mat.roughness = spec.get("rough", 0.8)
        mat.use_backface_culling = False
        MATS[name] = mat


# ---------------------------------------------------------------------------
# Geometry builder and low-poly primitives
# ---------------------------------------------------------------------------

class Builder:
    """Accumulates vertices, polygons, per-polygon material names and, when the
    asset is rigged, the candidate bone chain of every vertex.

    ``chain`` is set before a group of primitives is added; ``bind_skin`` then
    picks the two closest bones of that chain for every vertex, which keeps the
    weights deterministic without any heat-map solving on overlapping parts.
    """

    def __init__(self):
        self.verts = []
        self.faces = []
        self.mats = []
        self.chains = []
        self.chain = None

    def add(self, verts, faces, mats):
        off = len(self.verts)
        self.verts.extend(Vector(v) for v in verts)
        self.faces.extend(tuple(off + i for i in f) for f in faces)
        if isinstance(mats, str):
            mats = [mats] * len(faces)
        assert len(mats) == len(faces), (len(mats), len(faces))
        self.mats.extend(mats)
        self.chains.extend([self.chain] * len(verts))

    def add_bm(self, bm, mat_fn=None, mat=None):
        """Append a BMesh, recalculate outward normals and resolve materials."""
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        bm.normal_update()
        bm.verts.index_update()
        bm.verts.ensure_lookup_table()
        verts = [v.co.copy() for v in bm.verts]
        faces = [[v.index for v in f.verts] for f in bm.faces]
        if mat_fn is not None:
            mats = [mat_fn(f.calc_center_median(), f.normal.copy(), f) for f in bm.faces]
        else:
            mats = [mat] * len(faces)
        self.add(verts, faces, mats)

    def to_object(self, name, collection):
        mesh = bpy.data.meshes.new(name + "Mesh")
        mesh.from_pydata([tuple(v) for v in self.verts], [], self.faces)
        names = []
        for m in self.mats:
            if m not in names:
                names.append(m)
        for n in names:
            mesh.materials.append(MATS[n])
        for i, poly in enumerate(mesh.polygons):
            poly.material_index = names.index(self.mats[i])
            poly.use_smooth = False
        mesh.validate(verbose=False)
        mesh.update()
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        collection.objects.link(obj)
        return obj


def _rot_matrix(rot):
    if not rot:
        return Matrix.Identity(4)
    return Euler(rot, "XYZ").to_matrix().to_4x4()


def _hash3(co, seed=0.0):
    x = math.sin(co.x * 12.9898 + co.y * 78.233 + co.z * 37.719 + seed * 3.17) * 43758.5453123
    return (x - math.floor(x)) * 2.0 - 1.0


def add_box(b, center, size, mat, rot=None, bevel=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    if bevel > 0.0:
        bmesh.ops.bevel(
            bm,
            geom=bm.edges[:],
            offset=bevel,
            segments=1,
            profile=0.5,
            affect="EDGES",
            clamp_overlap=True,
        )
    R = _rot_matrix(rot)
    c = Vector(center)
    for v in bm.verts:
        v.co = R @ v.co + c
    b.add_bm(bm, None, mat)
    bm.free()


def add_ico(b, center, scale, mat, subdiv=1, rot=None, noise=0.0, seed=0.0, mat_fn=None):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    R = _rot_matrix(rot)
    c = Vector(center)
    s = Vector(scale)
    for v in bm.verts:
        f = 1.0
        if noise:
            f += noise * _hash3(v.co, seed)
        v.co = R @ Vector((v.co.x * s.x * f, v.co.y * s.y * f, v.co.z * s.z * f)) + c
    b.add_bm(bm, mat_fn, mat)
    bm.free()


def add_cyl(b, p1, p2, r1, r2, sides, mat, cap_bottom_mat=None, cap_top_mat=None, phase=0.0):
    p1 = Vector(p1)
    p2 = Vector(p2)
    d = p2 - p1
    length = d.length
    if length < 1e-7:
        return
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=sides,
        radius1=r1,
        radius2=r2,
        depth=length,
    )
    bm.normal_update()
    # remember cap faces while the cone is still in its local Z-up frame
    face_mats = {}
    for f in bm.faces:
        if abs(f.normal.z) > 0.99 and len(f.verts) > 2:
            if f.calc_center_median().z < 0:
                face_mats[f] = cap_bottom_mat or mat
            else:
                face_mats[f] = cap_top_mat or mat
    q = Vector((0.0, 0.0, 1.0)).rotation_difference(d.normalized())
    R = q.to_matrix()
    if phase:
        R = R @ Matrix.Rotation(phase, 3, "Z")
    mid = (p1 + p2) * 0.5
    for v in bm.verts:
        v.co = R @ v.co + mid
    b.add_bm(bm, lambda c, n, f: face_mats.get(f, mat))
    bm.free()


def add_pyramid(b, base_center, half_u, half_v, apex, mat, mat_fn=None):
    c = Vector(base_center)
    u = Vector(half_u)
    v = Vector(half_v)
    a = Vector(apex)
    verts = [c - u - v, c + u - v, c + u + v, c - u + v, a]
    faces = [(0, 1, 2, 3), (0, 4, 1), (1, 4, 2), (2, 4, 3), (3, 4, 0)]
    bm = bmesh.new()
    bv = [bm.verts.new(p) for p in verts]
    for f in faces:
        bm.faces.new([bv[i] for i in f])
    b.add_bm(bm, mat_fn, mat)
    bm.free()


def add_loft(b, rings, sides, mat, mat_fn=None, cap_start=True, cap_end=True, phase=0.0):
    """Closed loft through elliptical rings.

    Each ring is (center, u, v[, extra_phase]) where ``center + u*cos(a) + v*sin(a)``
    is a ring vertex. Material assignment is done after normals are fixed.
    """
    bm = bmesh.new()
    ring_verts = []
    for ring in rings:
        c = Vector(ring[0])
        u = Vector(ring[1])
        v = Vector(ring[2])
        ph = phase + (ring[3] if len(ring) > 3 else 0.0)
        vs = []
        for i in range(sides):
            a = 2.0 * math.pi * i / sides + ph
            vs.append(bm.verts.new(c + u * math.cos(a) + v * math.sin(a)))
        ring_verts.append(vs)
    for k in range(len(ring_verts) - 1):
        A = ring_verts[k]
        B = ring_verts[k + 1]
        for i in range(sides):
            j = (i + 1) % sides
            bm.faces.new((A[i], A[j], B[j], B[i]))
    if cap_start:
        bm.faces.new(list(reversed(ring_verts[0])))
    if cap_end:
        bm.faces.new(ring_verts[-1])
    b.add_bm(bm, mat_fn, mat)
    bm.free()


def zring(z, rx, ry, cx=0.0, cy=0.0, extra_phase=0.0):
    return (Vector((cx, cy, z)), Vector((rx, 0.0, 0.0)), Vector((0.0, ry, 0.0)), extra_phase)


def yring(y, cz, rx, rz, cx=0.0, extra_phase=0.0):
    return (Vector((cx, y, cz)), Vector((rx, 0.0, 0.0)), Vector((0.0, 0.0, rz)), extra_phase)


# ---------------------------------------------------------------------------
# Asset 1: Warrior (root Warrior, WarriorBody mesh, SwordPivot empty, Sword mesh)
# ---------------------------------------------------------------------------

def _add_cloak(b):
    cols = [-1.0, -2.0 / 3.0, -1.0 / 3.0, 0.0, 1.0 / 3.0, 2.0 / 3.0, 1.0]
    rows = [0.0, 0.25, 0.5, 0.74, 0.88, 1.0]
    thick = 0.024

    def pt(i, j, outer):
        t = cols[i]
        s = rows[j]
        x = t * (0.245 + 0.115 * s)
        z = 1.468 - 1.165 * s - 0.012 * s * math.sin(t * 4.0)
        fold = 0.034 * math.cos(t * math.pi * 3.0) + 0.010 * math.sin(t * math.pi * 5.0)
        y = 0.120 + 0.195 * s + fold * s + (thick if outer else 0.0)
        return Vector((x, y, z))

    verts = []
    faces = []
    mats = []
    outer_idx = {}
    inner_idx = {}
    for outer in (True, False):
        for i in range(len(cols)):
            for j in range(len(rows)):
                idx = len(verts)
                verts.append(pt(i, j, outer))
                (outer_idx if outer else inner_idx)[(i, j)] = idx

    def quad(a, c, d, e, mat):
        faces.append((a, c, d, e))
        mats.append(mat)

    for i in range(len(cols) - 1):
        for j in range(len(rows) - 1):
            mat = "Ochre" if j == len(rows) - 2 else ("ClothRedDark" if i in (1, 4) else "ClothRed")
            quad(outer_idx[(i, j)], outer_idx[(i, j + 1)], outer_idx[(i + 1, j + 1)], outer_idx[(i + 1, j)], mat)
            inner_mat = "Ochre" if j == len(rows) - 2 else "ClothRedDark"
            quad(inner_idx[(i, j)], inner_idx[(i + 1, j)], inner_idx[(i + 1, j + 1)], inner_idx[(i, j + 1)], inner_mat)
    jmax = len(rows) - 1
    imax = len(cols) - 1
    for i in range(imax):
        quad(outer_idx[(i, 0)], outer_idx[(i + 1, 0)], inner_idx[(i + 1, 0)], inner_idx[(i, 0)], "ClothRedDark")
        quad(outer_idx[(i, jmax)], inner_idx[(i, jmax)], inner_idx[(i + 1, jmax)], outer_idx[(i + 1, jmax)], "Ochre")
    for j in range(jmax):
        quad(outer_idx[(0, j)], inner_idx[(0, j)], inner_idx[(0, j + 1)], outer_idx[(0, j + 1)], "ClothRedDark")
        quad(outer_idx[(imax, j)], outer_idx[(imax, j + 1)], inner_idx[(imax, j + 1)], inner_idx[(imax, j)], "ClothRedDark")
    b.add(verts, faces, mats)


def _add_warrior_shield(b):
    """Round painted shield, built around local origin with its face normal -Y."""
    n = 12
    # front profile rings: (radius, local y)
    front_rings = [
        (0.095, -0.040),
        (0.145, -0.033),
        (0.285, -0.006),
        (0.335, 0.002),
    ]
    back_ring = (0.312, 0.036)
    verts = []
    faces = []
    mats = []

    def add_v(p):
        verts.append(Vector(p))
        return len(verts) - 1

    front_centers = []
    for k, (r, y) in enumerate(front_rings):
        if k == 0:
            front_centers.append(add_v((0.0, -0.044, 0.0)))
        ring = []
        for i in range(n):
            a = 2.0 * math.pi * i / n
            ring.append(add_v((r * math.cos(a), y, r * math.sin(a))))
        front_centers.append(ring)
    back_center = add_v((0.0, 0.042, 0.0))
    back = []
    for i in range(n):
        a = 2.0 * math.pi * i / n
        back.append(add_v((back_ring[0] * math.cos(a), back_ring[1], back_ring[0] * math.sin(a))))

    def face(ids, mat):
        faces.append(tuple(ids))
        mats.append(mat)

    # center fan hidden under the boss, then painted bands
    c0 = front_centers[0]
    r0 = front_centers[1]
    for i in range(n):
        face((c0, r0[i], r0[(i + 1) % n]), "ClothRed")
    for k in (1, 2):
        A = front_centers[k]
        B = front_centers[k + 1]
        for i in range(n):
            j = (i + 1) % n
            if k == 1:
                mat = "Ochre"
            else:
                mat = "ClothRed" if i % 2 == 0 else "ClothRedDark"
            face((A[i], B[i], B[j], A[j]), mat)
    # wooden back
    for i in range(n):
        j = (i + 1) % n
        mat = "WoodDark" if i % 2 == 0 else "LeatherDark"
        face((back[i], back_center, back[j]), mat)
    # front ombre rim ring between painted field and back (rim thickness)
    A = front_centers[3]
    B = front_centers[4]
    for i in range(n):
        j = (i + 1) % n
        face((A[i], B[i], B[j], A[j]), "SteelDark")
    # small connecting rim outer edge to back
    B = front_centers[4]
    for i in range(n):
        j = (i + 1) % n
        face((B[i], back[i], back[j], B[j]), "SteelDark")

    # apply the shield's resting rotation and place it at the left arm
    R = Matrix.Rotation(math.radians(35.0), 3, "Z")
    for i, v in enumerate(verts):
        verts[i] = R @ v + Vector((0.365, -0.205, 0.950))
    b.add(verts, faces, mats)

    def loc(p):
        return R @ Vector(p) + Vector((0.365, -0.205, 0.950))

    # steel boss (squashed icosphere) and rivets
    add_ico(b, loc((0.0, -0.040, 0.0)), (0.095, 0.055, 0.095), "SteelDark", subdiv=1, rot=(0, 0, math.radians(35.0)))
    add_ico(b, loc((0.0, -0.060, 0.0)), (0.040, 0.030, 0.040), "SteelLight", subdiv=1, rot=(0, 0, math.radians(35.0)))
    for i in range(6):
        a = math.radians(30.0 + i * 60.0)
        add_ico(b, loc((0.238 * math.cos(a), -0.026, 0.238 * math.sin(a))),
                (0.018, 0.012, 0.018), "SteelLight", subdiv=1)


def _add_sword_blade(b):
    rings = [(0.132, 0.088, 0.026), (0.55, 0.075, 0.021), (0.855, 0.058, 0.016)]
    verts = []
    idxs = []
    for y, w, t in rings:
        pts = [
            Vector((-w / 2, y, 0.0)),
            Vector((-w / 4, y, t / 2)),
            Vector((w / 4, y, t / 2)),
            Vector((w / 2, y, 0.0)),
            Vector((w / 4, y, -t / 2)),
            Vector((-w / 4, y, -t / 2)),
        ]
        ids = []
        for p in pts:
            ids.append(len(verts))
            verts.append(p)
        idxs.append(ids)
    faces = []
    mats = []

    def edge_mat(i):
        return "SteelDark" if i in (1, 4) else "SteelLight"

    for k in range(len(idxs) - 1):
        A = idxs[k]
        B = idxs[k + 1]
        for i in range(6):
            j = (i + 1) % 6
            faces.append((A[i], A[j], B[j], B[i]))
            mats.append(edge_mat(i))
    faces.append(tuple(idxs[0]))
    mats.append("SteelDark")
    tip_idx = len(verts)
    verts.append(Vector((0.0, 0.925, 0.0)))
    A = idxs[-1]
    for i in range(6):
        j = (i + 1) % 6
        faces.append((A[i], A[j], tip_idx))
        mats.append(edge_mat(i))
    b.add(verts, faces, mats)


def build_warrior_geometry(b):
    # ---- legs and boots ----
    hips = {"L": Vector((0.105, 0.0, 0.94)), "R": Vector((-0.105, 0.0, 0.94))}
    knees = {"L": Vector((0.142, -0.055, 0.53)), "R": Vector((-0.145, 0.015, 0.53))}
    ankles = {"L": Vector((0.152, -0.075, 0.155)), "R": Vector((-0.155, 0.035, 0.155))}
    for side, sx in (("L", 1), ("R", -1)):
        b.chain = ["thigh." + side, "shin." + side, "foot." + side, "hips"]
        hip, knee, ankle = hips[side], knees[side], ankles[side]
        add_cyl(b, hip, knee, 0.105, 0.080, 7, "ClothDark")
        add_ico(b, knee + Vector((0.0, -0.062, 0.0)), (0.062, 0.050, 0.072), "LeatherDark", subdiv=1)
        knee_pad = knee + Vector((0.0, -0.082, 0.0))
        add_box(b, knee_pad, (0.075, 0.036, 0.085), "LeatherMid", bevel=0.014)
        add_cyl(b, knee, ankle, 0.074, 0.056, 7, "ClothDark")
        direction = (ankle - knee).normalized()
        for t, bandmat in ((0.26, "LeatherMid"), (0.45, "LeatherDark"), (0.64, "LeatherMid")):
            p = knee.lerp(ankle, t)
            r = 0.074 + (0.056 - 0.074) * t + 0.008
            add_cyl(b, p - direction * 0.018, p + direction * 0.018, r, r - 0.002, 7, bandmat)
        add_cyl(b, ankle + Vector((0, 0, -0.015)), ankle + Vector((0, 0, 0.105)), 0.072, 0.081, 7, "LeatherDark")
        fc = Vector((ankle.x + sx * 0.006, ankle.y - 0.045, 0.065))
        add_box(b, fc, (0.135, 0.285, 0.13), "LeatherDark", rot=(0, 0, math.radians(8 * sx)), bevel=0.026)
        add_box(b, fc + Vector((sx * 0.016, -0.108, 0.0)), (0.112, 0.085, 0.096), "LeatherMid",
                rot=(0, 0, math.radians(8 * sx)), bevel=0.02)
        # thin cuff band at boot top
        add_cyl(b, ankle + Vector((0, 0, 0.085)), ankle + Vector((0, 0, 0.112)), 0.086, 0.083, 7, "LeatherMid")

    # ---- tunic skirt ----
    b.chain = ["hips", "spine"]
    skirt_rings = [
        zring(1.005, 0.185, 0.140),
        zring(0.86, 0.225, 0.170),
        zring(0.735, 0.252, 0.195),
        zring(0.690, 0.260, 0.200),
    ]

    def skirt_mat(c, n, f):
        if abs(n.z) > 0.8:
            return "ClothRedDark"
        if c.z < 0.742:
            return "Ochre"
        a = (math.atan2(c.y, c.x) + math.pi) % (2 * math.pi)
        band = int(a / (2 * math.pi / 10))
        return "ClothRedDark" if band % 3 == 2 else "ClothRed"

    add_loft(b, skirt_rings, 10, "ClothRed", mat_fn=skirt_mat, cap_start=True, cap_end=True)

    # front tabard panel and trim
    add_box(b, (0.0, -0.190, 0.86), (0.135, 0.028, 0.34), "Ochre", rot=(math.radians(-7), 0, 0), bevel=0.01)
    add_box(b, (0.0, -0.213, 0.704), (0.142, 0.032, 0.036), "ClothRedDark",
            rot=(math.radians(-7), 0, 0), bevel=0.007)
    add_box(b, (0.0, -0.187, 0.935), (0.047, 0.022, 0.047), "SteelLight",
            rot=(0, math.radians(45), 0), bevel=0.009)

    # ---- torso / cuirass ----
    b.chain = ["hips", "spine", "chest"]
    torso_rings = [
        zring(0.99, 0.180, 0.125),
        zring(1.08, 0.190, 0.135),
        zring(1.20, 0.215, 0.150),
        zring(1.34, 0.255, 0.165),
        zring(1.43, 0.230, 0.140),
        zring(1.47, 0.115, 0.095),
    ]

    def torso_mat(c, n, f):
        if abs(n.z) > 0.8:
            return "LeatherDark"
        if c.z > 1.445:
            return "LeatherDark"
        if n.y < -0.45 and c.z > 1.045:
            return "SteelDark"
        return "LeatherMid"

    add_loft(b, torso_rings, 10, "LeatherMid", mat_fn=torso_mat, cap_start=True, cap_end=True)
    # belt
    add_loft(b, [zring(0.985, 0.195, 0.142), zring(1.045, 0.195, 0.142)], 10, "LeatherDark",
             cap_start=True, cap_end=True)
    add_box(b, (0.0, -0.156, 1.018), (0.092, 0.036, 0.078), "SteelLight", bevel=0.012)
    add_box(b, (0.0, -0.177, 1.018), (0.048, 0.02, 0.038), "LeatherDark", bevel=0.006)
    # chest emblem (ochre diamond)
    add_box(b, (0.0, -0.171, 1.29), (0.07, 0.024, 0.07), "Ochre",
            rot=(0, math.radians(45), 0), bevel=0.01)
    # belt pouch on the left hip
    pouch_rot = (0, math.radians(-10), math.radians(15))
    add_box(b, (0.192, -0.036, 0.948), (0.10, 0.085, 0.135), "LeatherMid", rot=pouch_rot, bevel=0.022)
    add_box(b, (0.194, -0.038, 0.99), (0.106, 0.09, 0.05), "LeatherDark", rot=pouch_rot, bevel=0.014)
    add_box(b, (0.196, -0.039, 1.02), (0.035, 0.094, 0.075), "LeatherDark", rot=pouch_rot, bevel=0.006)
    add_ico(b, (0.228, -0.088, 0.972), (0.015, 0.02, 0.018), "SteelLight", subdiv=1)

    # ---- arms ----
    # right (sword) arm, character's right = -X
    b.chain = ["upperarm.R", "forearm.R", "hand.R", "chest"]
    r_sh = Vector((-0.275, 0.0, 1.395))
    r_el = Vector((-0.385, -0.035, 1.19))
    r_wr = Vector((-0.36, -0.125, 1.045))
    add_ico(b, r_sh, (0.085, 0.085, 0.085), "ClothRed", subdiv=1)
    add_cyl(b, r_sh, r_el, 0.082, 0.068, 7, "ClothRed")
    add_ico(b, r_el, (0.07, 0.07, 0.07), "LeatherDark", subdiv=1)
    add_cyl(b, r_el, r_wr, 0.074, 0.056, 7, "LeatherDark")
    rd = (r_wr - r_el).normalized()
    for t in (0.24, 0.50, 0.76):
        p = r_el.lerp(r_wr, t)
        add_cyl(b, p - rd * 0.014, p + rd * 0.014, 0.067, 0.064, 7, "LeatherMid")
    add_ico(b, (-0.35, -0.155, 1.005), (0.058, 0.055, 0.068), "LeatherDark", subdiv=1, rot=(math.radians(10), 0, 0))
    add_box(b, (-0.402, -0.165, 1.0), (0.028, 0.072, 0.062), "SteelDark", bevel=0.009)
    # left (shield) arm, character's left = +X
    b.chain = ["upperarm.L", "forearm.L", "hand.L", "chest"]
    l_sh = Vector((0.275, 0.0, 1.395))
    l_el = Vector((0.39, -0.06, 1.20))
    l_wr = Vector((0.33, -0.14, 1.015))
    add_ico(b, l_sh, (0.085, 0.085, 0.085), "ClothRed", subdiv=1)
    add_cyl(b, l_sh, l_el, 0.082, 0.068, 7, "ClothRed")
    add_ico(b, l_el, (0.07, 0.07, 0.07), "LeatherDark", subdiv=1)
    add_cyl(b, l_el, l_wr, 0.074, 0.056, 7, "LeatherDark")
    ld = (l_wr - l_el).normalized()
    for t in (0.24, 0.50, 0.76):
        p = l_el.lerp(l_wr, t)
        add_cyl(b, p - ld * 0.014, p + ld * 0.014, 0.067, 0.064, 7, "LeatherMid")
    add_ico(b, (0.325, -0.152, 0.955), (0.058, 0.055, 0.068), "LeatherDark", subdiv=1, rot=(math.radians(10), 0, 0))

    # pauldrons
    b.chain = ["upperarm.L", "upperarm.R", "chest"]
    add_ico(b, (-0.300, 0.0, 1.435), (0.12, 0.115, 0.078), "SteelDark", subdiv=1)
    add_ico(b, (0.300, 0.0, 1.435), (0.12, 0.115, 0.078), "SteelDark", subdiv=1)
    add_box(b, (-0.300, 0.0, 1.490), (0.14, 0.04, 0.02), "SteelLight", bevel=0.007)
    add_box(b, (0.300, 0.0, 1.490), (0.14, 0.04, 0.02), "SteelLight", bevel=0.007)

    # fur mantle around the neck and shoulders
    b.chain = ["chest", "neck"]
    fur_lumps = [
        ((-0.215, -0.020, 1.462), (0.120, 0.105, 0.075), "FurGrey", 0.06),
        ((0.215, -0.020, 1.462), (0.120, 0.105, 0.075), "FurGrey", 0.06),
        ((-0.125, -0.105, 1.478), (0.100, 0.085, 0.065), "FurLight", 0.08),
        ((0.125, -0.105, 1.478), (0.100, 0.085, 0.065), "FurLight", 0.08),
        ((-0.100, 0.100, 1.482), (0.125, 0.085, 0.078), "FurGrey", 0.07),
        ((0.100, 0.100, 1.482), (0.125, 0.085, 0.078), "FurGrey", 0.07),
        ((0.0, 0.118, 1.492), (0.145, 0.090, 0.078), "FurLight", 0.07),
        ((0.0, -0.108, 1.432), (0.090, 0.050, 0.058), "FurLight", 0.06),
        ((-0.235, 0.075, 1.465), (0.105, 0.080, 0.070), "FurLight", 0.07),
        ((0.235, 0.075, 1.465), (0.105, 0.080, 0.070), "FurLight", 0.07),
    ]
    for k, (c, s, m, nz) in enumerate(fur_lumps):
        add_ico(b, c, s, m, subdiv=1, noise=nz, seed=k + 1.0)

    # neck scarf / collar
    b.chain = ["neck", "chest"]
    add_loft(b, [zring(1.44, 0.102, 0.096), zring(1.53, 0.086, 0.082)], 8, "ClothRedDark",
             cap_start=True, cap_end=True)

    # cloak clasp on the right collarbone
    b.chain = ["chest"]
    add_ico(b, (-0.165, -0.133, 1.438), (0.050, 0.032, 0.050), "Ochre", subdiv=1)
    add_ico(b, (-0.183, -0.158, 1.438), (0.024, 0.02, 0.024), "SteelLight", subdiv=1)

    # ---- head ----
    b.chain = ["head", "neck"]
    head_c = Vector((0.0, -0.025, 1.635))
    add_ico(b, head_c, (0.105, 0.110, 0.120), "Skin", subdiv=2)
    # dark eye slits
    for sx in (-1, 1):
        add_box(b, (sx * 0.045, -0.135, 1.612), (0.038, 0.018, 0.014), "EyeDark",
                rot=(0, 0, math.radians(-8 * sx)), bevel=0.004)
    # nose
    add_box(b, (0.0, -0.150, 1.592), (0.040, 0.055, 0.062), "Skin", bevel=0.014)
    # hair at the back and sides
    add_ico(b, (0.0, 0.068, 1.607), (0.107, 0.060, 0.102), "Hair", subdiv=1)
    for sx in (-1, 1):
        add_ico(b, (sx * 0.097, -0.005, 1.600), (0.036, 0.070, 0.088), "Hair", subdiv=1)
    # beard, moustache and braid
    add_ico(b, (0.0, -0.100, 1.537), (0.100, 0.075, 0.085), "Hair", subdiv=1, noise=0.05, seed=23.0)
    for sx in (-1, 1):
        add_box(b, (sx * 0.034, -0.141, 1.574), (0.068, 0.028, 0.026), "Hair",
                rot=(0, 0, math.radians(12 * sx)), bevel=0.008)
    add_cyl(b, (0.0, -0.145, 1.47), (0.0, -0.155, 1.37), 0.043, 0.017, 6, "Hair", cap_top_mat="Hair")
    add_cyl(b, (0.0, -0.149, 1.438), (0.0, -0.151, 1.408), 0.047, 0.047, 6, "Ochre")
    # ear hints under the helmet
    for sx in (-1, 1):
        add_ico(b, (sx * 0.106, -0.020, 1.609), (0.026, 0.038, 0.048), "Skin", subdiv=1)

    # ---- helmet ----
    b.chain = ["head"]
    add_ico(b, (0.0, -0.018, 1.712), (0.122, 0.127, 0.085), "SteelDark", subdiv=2)
    add_loft(b, [zring(1.635, 0.128, 0.133, 0.0, -0.018), zring(1.672, 0.128, 0.133, 0.0, -0.018)],
             10, "SteelLight", cap_start=True, cap_end=True)
    add_box(b, (0.0, -0.152, 1.605), (0.032, 0.024, 0.142), "SteelLight", bevel=0.008)
    # helmet top knob
    add_cyl(b, (0.0, -0.018, 1.785), (0.0, -0.018, 1.818), 0.036, 0.012, 8, "SteelLight")
    # cheek guards
    for sx in (-1, 1):
        add_box(b, (sx * 0.119, -0.012, 1.605), (0.028, 0.085, 0.115), "SteelDark",
                rot=(0, math.radians(-6 * sx), 0), bevel=0.01)
    # small rivets on the brow band
    for sx in (-0.078, 0.0, 0.078):
        add_ico(b, (sx, -0.153, 1.655), (0.013, 0.012, 0.013), "Ochre", subdiv=1)

    # ---- cloak (back) ----
    b.chain = ["chest", "spine"]
    _add_cloak(b)

    # ---- shield on the left arm ----
    b.chain = ["forearm.L", "hand.L", "upperarm.L"]
    _add_warrior_shield(b)


def build_sword_geometry(b):
    # Authored here in (X across guard, Y along blade, Z thickness).
    # glTF maps Blender-local (x, y, z) to (x, z, -y), so before export we
    # remap the vertices to Blender-local (X, thickness, blade) and the blade
    # ends up along the node-local +Y axis after the glTF import in Godot.
    start = len(b.verts)
    add_cyl(b, (0, -0.10, 0), (0, 0.095, 0), 0.023, 0.023, 8, "LeatherDark")
    for y0 in (-0.070, -0.028, 0.020, 0.062):
        add_cyl(b, (0, y0, 0), (0, y0 + 0.018, 0), 0.027, 0.027, 8, "LeatherMid")
    add_ico(b, (0, -0.125, 0), (0.042, 0.042, 0.038), "SteelDark", subdiv=1)
    add_cyl(b, (0, -0.108, 0), (0, -0.092, 0), 0.031, 0.031, 8, "Ochre")
    add_ico(b, (0, -0.163, 0), (0.020, 0.018, 0.020), "Ochre", subdiv=1)
    # crossguard
    add_box(b, (0, 0.112, 0), (0.250, 0.040, 0.046), "SteelDark", bevel=0.012)
    for sx in (-1, 1):
        add_box(b, (sx * 0.125, 0.112, 0), (0.030, 0.048, 0.056), "SteelLight", bevel=0.009)
    add_box(b, (0, 0.112, 0), (0.062, 0.050, 0.056), "SteelLight", bevel=0.012)
    add_ico(b, (0, 0.078, 0), (0.034, 0.022, 0.032), "Ochre", subdiv=1)
    _add_sword_blade(b)
    for i in range(start, len(b.verts)):
        v = b.verts[i]
        b.verts[i] = Vector((v.x, v.z, v.y))


def build_warrior(coll):
    root = new_root("Warrior", coll, 0.25)

    body_builder = Builder()
    build_warrior_geometry(body_builder)

    # The sword is skinned rigidly to hand.R, so its authored pivot pose has to
    # be baked into the vertices: the blade still points up-forward, but it now
    # follows the animated right hand instead of a static pivot empty.
    sword_builder = Builder()
    build_sword_geometry(sword_builder)
    pivot_matrix = (
        Matrix.Translation(SWORD_PIVOT_LOCATION)
        @ Euler(SWORD_PIVOT_ROTATION, "XYZ").to_matrix().to_4x4()
    )
    sword_builder.verts = [pivot_matrix @ v for v in sword_builder.verts]
    sword_builder.chains = [["hand.R"]] * len(sword_builder.verts)

    objects = build_rigged(
        coll, root, "Warrior", body_builder, WARRIOR_BONES, _warrior_clips(),
        extra_meshes=[("Sword", sword_builder)],
    )
    return root, objects


# ---------------------------------------------------------------------------
# Asset 2: Wolf (root Wolf, WolfBody mesh)
# ---------------------------------------------------------------------------

def build_wolf_geometry(b):
    # ---- torso ----
    b.chain = ["hips", "spine", "chest"]
    torso = [
        yring(0.42, 0.555, 0.130, 0.140),
        yring(0.30, 0.570, 0.185, 0.190),
        yring(0.10, 0.570, 0.160, 0.175),
        yring(-0.08, 0.580, 0.200, 0.215),
        yring(-0.24, 0.585, 0.205, 0.215),
        yring(-0.34, 0.625, 0.145, 0.155),
    ]

    def torso_mat(c, n, f):
        if abs(n.y) > 0.75:
            return "FurMid"
        if n.z > 0.45:
            return "FurDark"
        if n.z < -0.35:
            return "FurPale" if c.y < 0.12 else "FurMid"
        if n.y < -0.40 and c.z < 0.70:
            return "FurPale"
        return "FurMid"

    add_loft(b, torso, 8, "FurMid", mat_fn=torso_mat, cap_start=True, cap_end=True)

    # ---- neck ----
    b.chain = ["neck", "chest"]
    neck = [
        yring(-0.31, 0.640, 0.150, 0.155),
        yring(-0.42, 0.665, 0.135, 0.140),
        yring(-0.53, 0.695, 0.112, 0.120),
    ]

    def neck_mat(c, n, f):
        if abs(n.y) > 0.75:
            return "FurMid"
        if n.z > 0.35:
            return "FurDark"
        if n.z < -0.30 or n.y < -0.45:
            return "FurPale"
        return "FurMid"

    add_loft(b, neck, 8, "FurMid", mat_fn=neck_mat, cap_start=True, cap_end=True)

    # ruff: thick side tufts and a hanging chest bib
    add_ico(b, (0.165, -0.425, 0.675), (0.070, 0.115, 0.105), "FurMid", subdiv=1, noise=0.07, seed=31.0)
    add_ico(b, (-0.165, -0.425, 0.675), (0.070, 0.115, 0.105), "FurMid", subdiv=1, noise=0.07, seed=32.0)
    add_pyramid(b, (0.180, -0.435, 0.655), (0.0, 0.072, 0.0), (0.0, 0.0, 0.078),
                (0.255, -0.405, 0.560), "FurPale")
    add_pyramid(b, (-0.180, -0.435, 0.655), (0.0, 0.072, 0.0), (0.0, 0.0, 0.078),
                (-0.255, -0.405, 0.560), "FurPale")
    add_ico(b, (0.0, -0.330, 0.585), (0.135, 0.095, 0.150), "FurPale", subdiv=1, noise=0.05, seed=33.0)
    add_pyramid(b, (0.0, -0.360, 0.560), (0.110, 0.0, 0.0), (0.0, 0.050, 0.0),
                (0.0, -0.420, 0.420), "FurPale")
    # shaggy fur ridge along the spine
    b.chain = ["chest", "spine"]
    for k, (c, hu, hv, apex, m) in enumerate([
        ((0.0, -0.235, 0.785), (0.085, 0.0, 0.0), (0.0, 0.075, 0.0), (0.0, -0.170, 0.845), "FurDark"),
        ((0.0, -0.070, 0.780), (0.095, 0.0, 0.0), (0.0, 0.080, 0.0), (0.0, 0.010, 0.830), "FurDark"),
        ((0.0, 0.110, 0.735), (0.080, 0.0, 0.0), (0.0, 0.080, 0.0), (0.0, 0.190, 0.785), "FurDark"),
    ]):
        add_pyramid(b, c, hu, hv, apex, m)

    # ---- head ----
    b.chain = ["head", "neck"]

    def head_mat(c, n, f):
        if n.z > 0.38:
            return "FurDark"
        if n.z < -0.15:
            return "FurPale"
        return "FurMid"

    add_ico(b, (0.0, -0.555, 0.705), (0.115, 0.140, 0.120), "FurMid", subdiv=2, mat_fn=head_mat)

    # muzzle
    muzzle = [
        yring(-0.610, 0.683, 0.087, 0.074),
        yring(-0.690, 0.670, 0.068, 0.056),
        yring(-0.755, 0.658, 0.049, 0.040),
        yring(-0.790, 0.650, 0.036, 0.030),
    ]

    def muzzle_mat(c, n, f):
        if abs(n.y) > 0.8:
            return "FurPale"
        if n.z > 0.30:
            return "FurMid"
        return "FurPale"

    add_loft(b, muzzle, 8, "FurPale", mat_fn=muzzle_mat, cap_start=True, cap_end=True, phase=math.pi / 8.0)
    # dark mouth line and pale lower jaw
    add_box(b, (0.0, -0.705, 0.625), (0.090, 0.150, 0.014), "NoseBlack", rot=(math.radians(-4), 0, 0), bevel=0.004)
    add_box(b, (0.0, -0.700, 0.607), (0.082, 0.145, 0.030), "FurPale", rot=(math.radians(-4), 0, 0), bevel=0.010)
    # nose
    add_ico(b, (0.0, -0.807, 0.657), (0.038, 0.030, 0.030), "NoseBlack", subdiv=1, rot=(math.radians(-8), 0, 0))
    # amber eyes, dark pupils and angled brows
    for sx in (-1, 1):
        add_ico(b, (sx * 0.068, -0.640, 0.724), (0.028, 0.022, 0.022), "EyeAmber", subdiv=1)
        add_ico(b, (sx * 0.079, -0.653, 0.724), (0.012, 0.010, 0.015), "NoseBlack", subdiv=1)
        add_box(b, (sx * 0.063, -0.646, 0.745), (0.066, 0.045, 0.020), "FurDark",
                rot=(0, math.radians(-15 * sx), 0), bevel=0.007)
    # ears (dark outer shell + muted inner wedge)
    for sx in (-1, 1):
        add_pyramid(b, (sx * 0.072, -0.530, 0.790), (0.046, 0.0, 0.0), (0.0, 0.050, 0.0),
                    (sx * 0.092, -0.515, 0.935), "FurDark")
        add_pyramid(b, (sx * 0.073, -0.548, 0.800), (0.026, 0.0, 0.0), (0.0, 0.030, 0.0),
                    (sx * 0.089, -0.532, 0.895), "EarInner")
    # cheek tufts pointing out and slightly back
    for sx in (-1, 1):
        add_pyramid(b, (sx * 0.100, -0.560, 0.665), (0.0, 0.072, 0.0), (0.0, 0.0, 0.075),
                    (sx * 0.192, -0.520, 0.600), "FurPale")

    # ---- tail ----
    b.chain = ["tail", "tail.tip", "hips"]
    tail = [
        yring(0.40, 0.600, 0.060, 0.065),
        yring(0.48, 0.600, 0.085, 0.100),
        yring(0.57, 0.570, 0.100, 0.115),
        yring(0.66, 0.510, 0.090, 0.105),
        yring(0.73, 0.440, 0.060, 0.075),
        yring(0.775, 0.390, 0.040, 0.050),
        yring(0.795, 0.355, 0.012, 0.016),
    ]

    def tail_mat(c, n, f):
        if abs(n.y) > 0.8:
            return "FurMid"
        if n.z > 0.35:
            return "FurDark"
        if n.z < -0.25:
            return "FurPale"
        return "FurDark" if c.y > 0.755 else "FurMid"

    add_loft(b, tail, 8, "FurMid", mat_fn=tail_mat, cap_start=True, cap_end=True)

    # ---- legs ----
    for sx in (-1, 1):
        side = "L" if sx > 0 else "R"
        # front leg
        b.chain = ["frontleg." + side, "frontshin." + side, "frontfoot." + side, "chest"]
        top = Vector((sx * 0.135, -0.225, 0.590))
        elbow = Vector((sx * 0.150, -0.215, 0.415))
        wrist = Vector((sx * 0.145, -0.250, 0.150))
        add_ico(b, (sx * 0.125, -0.225, 0.560), (0.078, 0.105, 0.120), "FurMid", subdiv=1, noise=0.04, seed=40 + sx)
        add_cyl(b, top, elbow, 0.078, 0.055, 6, "FurMid")
        add_ico(b, elbow, (0.058, 0.058, 0.060), "FurMid", subdiv=1)
        add_cyl(b, elbow, wrist, 0.052, 0.037, 6, "FurLegDark")
        add_cyl(b, wrist, (sx * 0.145, -0.270, 0.075), 0.036, 0.043, 6, "FurLegDark")
        add_box(b, (sx * 0.145, -0.292, 0.047), (0.105, 0.175, 0.094), "FurLegDark",
                rot=(0, 0, math.radians(sx * 4)), bevel=0.025)
        # toes
        for tx in (-0.032, 0.0, 0.032):
            add_ico(b, (sx * 0.145 + tx, -0.365, 0.032), (0.021, 0.035, 0.030), "FurLegDark", subdiv=1)

        # hind leg
        b.chain = ["hindthigh." + side, "hindshin." + side, "hindfoot." + side, "hips"]
        hip = Vector((sx * 0.150, 0.290, 0.570))
        knee = Vector((sx * 0.165, 0.240, 0.400))
        hock = Vector((sx * 0.160, 0.350, 0.225))
        ankle = Vector((sx * 0.155, 0.300, 0.100))
        add_ico(b, (sx * 0.155, 0.300, 0.520), (0.100, 0.145, 0.170), "FurMid", subdiv=1,
                rot=(math.radians(10), 0, 0), noise=0.04, seed=50 + sx)
        add_cyl(b, hip, knee, 0.085, 0.060, 6, "FurMid")
        add_cyl(b, knee, hock, 0.055, 0.038, 6, "FurMid")
        add_cyl(b, hock, ankle, 0.037, 0.034, 6, "FurLegDark")
        add_cyl(b, ankle, (sx * 0.155, 0.275, 0.070), 0.034, 0.045, 6, "FurLegDark")
        add_box(b, (sx * 0.155, 0.260, 0.047), (0.105, 0.170, 0.094), "FurLegDark", bevel=0.025)
        for tx in (-0.032, 0.0, 0.032):
            add_ico(b, (sx * 0.155 + tx, 0.185, 0.032), (0.021, 0.035, 0.030), "FurLegDark", subdiv=1)


def build_wolf(coll):
    root = new_root("Wolf", coll, 0.25)
    b = Builder()
    build_wolf_geometry(b)
    objects = build_rigged(coll, root, "Wolf", b, WOLF_BONES, _wolf_clips())
    return root, objects


# ---------------------------------------------------------------------------
# Asset 3: Pine (root Pine, PineBody mesh)
# ---------------------------------------------------------------------------

def _add_pine_tier(b, tier_idx, z_bottom, z_apex, radius, phase, sides=12, rng=None):
    rng = rng or random.Random(7000 + tier_idx)
    apex = Vector((0.0, 0.0, z_apex))
    ring = []
    for i in range(sides):
        a_out = phase + 2.0 * math.pi * i / sides
        a_in = phase + 2.0 * math.pi * (i + 0.5) / sides
        r_out = radius * (0.92 + rng.random() * 0.16)
        r_in = radius * 0.60 * (0.94 + rng.random() * 0.12)
        z_tip = z_bottom + (rng.random() - 0.5) * 0.08
        z_notch = z_bottom + 0.20 + (rng.random() - 0.5) * 0.05
        ring.append(Vector((r_out * math.cos(a_out), r_out * math.sin(a_out), z_tip)))
        ring.append(Vector((r_in * math.cos(a_in), r_in * math.sin(a_in), z_notch)))
    bottom_center = Vector((0.0, 0.0, z_bottom + 0.16))
    # snow-capped branch tips: 2 on lower tiers, 3-4 on upper tiers
    snow_count = 2 if tier_idx < 3 else (3 if tier_idx < 6 else 4)
    snow_tips = set(rng.sample(range(sides), snow_count))
    verts = [v.copy() for v in ring] + [apex, bottom_center]
    n = sides * 2
    apex_i = n
    bottom_i = n + 1
    faces = []
    mats = []
    for k in range(n):
        k2 = (k + 1) % n
        # top fan
        faces.append((apex_i, k, k2))
        if k % 2 == 0:
            tip = k // 2
            if tip in snow_tips:
                mats.append("Snow")
            else:
                mats.append("NeedleMid" if (tip + tier_idx) % 3 != 0 else "NeedleLight")
        else:
            # face from notch k to next tip
            tip = (k + 1) // 2 % sides
            if tip in snow_tips:
                mats.append("Snow")
            else:
                mats.append("NeedleDark" if (tip + tier_idx) % 2 == 0 else "NeedleMid")
        # underside fan
        faces.append((bottom_i, k2, k))
        mats.append("NeedleDark" if k % 4 else "NeedleMid")
    b.add(verts, faces, mats)


def build_pine_geometry(b, variant=0):
    # trunk (tapered, 7-sided)
    trunk = [
        zring(0.0, 0.270, 0.270),
        zring(0.22, 0.190, 0.190),
        zring(0.80, 0.155, 0.155),
        zring(1.60, 0.125, 0.125),
        zring(3.00, 0.085, 0.085),
        zring(4.50, 0.050, 0.050),
        zring(5.75, 0.025, 0.025),
    ]

    def trunk_mat(c, n, f):
        if abs(n.z) > 0.7:
            return "BarkMid"
        a = (math.atan2(c.y, c.x) + 2 * math.pi) % (2 * math.pi)
        band = int(a / (2 * math.pi / 7))
        return "BarkMid" if band in (1, 4) else "BarkDark"

    add_loft(b, trunk, 7, "BarkDark", mat_fn=trunk_mat, cap_start=True, cap_end=True, phase=math.radians(12))

    # buttress roots around the base
    for k in range(5):
        a = math.radians(20.0 + k * 72.0)
        p1 = Vector((0.10 * math.cos(a), 0.10 * math.sin(a), 0.35))
        p2 = Vector((0.48 * math.cos(a), 0.48 * math.sin(a), 0.045))
        add_cyl(b, p1, p2, 0.085, 0.030, 5, "BarkDark", cap_top_mat="BarkDark", cap_bottom_mat="BarkDark")
        add_ico(b, (p2.x * 0.92, p2.y * 0.92, 0.078), (0.075, 0.075, 0.070), "BarkDark", subdiv=1,
                noise=0.05, seed=60.0 + k)

    # a few dead branch stubs below the crown
    for k, (z, ang, length, r) in enumerate([(0.58, 20.0, 0.42, 0.045), (0.86, 165.0, 0.36, 0.040), (0.42, 285.0, 0.34, 0.040)]):
        a = math.radians(ang)
        p1 = Vector((0.09 * math.cos(a), 0.09 * math.sin(a), z + 0.06))
        p2 = Vector(((0.14 + length) * math.cos(a), (0.14 + length) * math.sin(a), z - 0.06))
        add_cyl(b, p1, p2, r, r * 0.35, 5, "BarkDark", cap_top_mat="BarkMid", cap_bottom_mat="BarkDark")

    # crown tiers
    tiers = [
        (1.02, 2.48, 1.42, 0.10),
        (1.68, 3.05, 1.24, 0.46),
        (2.32, 3.65, 1.06, 0.82),
        (2.94, 4.22, 0.88, 1.18),
        (3.56, 4.80, 0.70, 1.52),
        (4.16, 5.36, 0.54, 1.86),
        (4.76, 6.00, 0.36, 2.20),
    ]
    for idx, (zb, za, r, ph) in enumerate(tiers):
        if variant == 0:
            # Preserve the exact original asset's tier geometry and random stream.
            _add_pine_tier(b, idx, zb, za, r, ph, sides=12, rng=random.Random(7001 + idx))
        else:
            variant_rng = random.Random(7001 + idx + variant * 7919)
            radius_scale = 1.0 + (variant_rng.random() - 0.5) * 0.16
            height_shift = (variant_rng.random() - 0.5) * 0.16
            _add_pine_tier(b, idx, zb, za + height_shift, r * radius_scale, ph + variant * 0.37, sides=12, rng=variant_rng)


def build_pine(coll):
    root = new_root("Pine", coll, 0.35)
    b = Builder()
    build_pine_geometry(b)
    body = b.to_object("PineBody", coll)
    parent_identity(body, root)
    return root, [root, body]


# ---------------------------------------------------------------------------
# Asset 4: Rock (root Rock, RockBody mesh)
# ---------------------------------------------------------------------------

def _add_rock(b, seed, center, scale, subdiv=2, noise=0.14, cut_z=0.0, moss=0.24):
    rng = random.Random(seed)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    factors = [1.0 + rng.uniform(-noise, noise) for _ in bm.verts]
    for i, v in enumerate(bm.verts):
        x, y, z = v.co
        lump = 1.0 + 0.10 * math.sin(2.3 * x + 1.1 * y + seed) * math.cos(1.7 * y - 0.8 * z + seed * 0.3) \
            + 0.06 * math.sin(3.1 * z + seed * 0.7)
        f = factors[i] * lump
        v.co = Vector((x * scale[0] * f, y * scale[1] * f, z * scale[2] * f))
    for v in bm.verts:
        v.co += Vector(center)
    geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
    # positive Z is kept, the part below cut_z is removed
    res = bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-5, plane_co=(0.0, 0.0, cut_z),
                                 plane_no=(0.0, 0.0, 1.0), clear_inner=True, clear_outer=False)
    boundary = [e for e in bm.edges if e.is_boundary]
    if boundary:
        bmesh.ops.holes_fill(bm, edges=boundary, sides=0)
    bm.normal_update()
    mat_rng = random.Random(seed + 777)

    def rock_mat(c, n, f):
        r = mat_rng.random()
        if c.z < cut_z + 0.03 and n.z < -0.5:
            return "StoneDark"
        if n.z > 0.35:
            if r < 0.50:
                return "StoneLight"
            if r < 0.50 + moss:
                return "Lichen"
            return "StoneBase"
        if n.z < -0.15:
            return "StoneDark" if r < 0.80 else "StoneBase"
        if r < 0.58:
            return "StoneBase"
        if r < 0.83:
            return "StoneLight"
        return "StoneDark"

    b.add_bm(bm, rock_mat)
    bm.free()


def build_rock_geometry(b):
    _add_rock(b, seed=101, center=(0.0, 0.0, 0.50), scale=(0.72, 0.62, 0.60), subdiv=3, noise=0.13,
              cut_z=0.0, moss=0.24)
    _add_rock(b, seed=102, center=(0.585, -0.300, 0.100), scale=(0.185, 0.170, 0.145), subdiv=2, noise=0.16,
              cut_z=0.0, moss=0.20)
    _add_rock(b, seed=103, center=(-0.560, 0.235, 0.075), scale=(0.165, 0.180, 0.120), subdiv=2, noise=0.16,
              cut_z=0.0, moss=0.15)


def build_rock(coll):
    root = new_root("Rock", coll, 0.25)
    b = Builder()
    build_rock_geometry(b)
    body = b.to_object("RockBody", coll)
    parent_identity(body, root)
    return root, [root, body]


# ---------------------------------------------------------------------------
# Asset 5: Campfire (root Campfire, CampfireBase mesh, Flames mesh)
# ---------------------------------------------------------------------------

def build_campfire_base(b):
    # ash bed
    ash_rings = [
        zring(0.0, 0.300, 0.300),
        zring(0.035, 0.320, 0.320),
        zring(0.055, 0.240, 0.240),
    ]
    add_loft(b, ash_rings, 12, "Ash", cap_start=True, cap_end=True, phase=0.0)

    # charred lumps and glowing embers on the ash
    rng = random.Random(901)
    for k in range(8):
        a = rng.uniform(0.0, 2.0 * math.pi)
        r = rng.uniform(0.02, 0.20)
        z = 0.060 + rng.uniform(0.0, 0.025)
        sz = rng.uniform(0.045, 0.075)
        if k % 3 == 0:
            continue
        add_ico(b, (r * math.cos(a), r * math.sin(a), z), (sz, sz * 0.8, sz * 0.55),
                "CharredWood" if k % 2 else "Ash", subdiv=1,
                rot=(0, 0, rng.uniform(0, math.pi)), noise=0.10, seed=910.0 + k)
    ember_positions = [(-0.10, 0.05, "EmberOrange"), (0.07, -0.10, "EmberYellow"), (0.12, 0.10, "EmberOrange"),
                       (-0.05, -0.14, "EmberYellow"), (-0.17, -0.02, "EmberOrange"), (0.03, 0.01, "EmberYellow")]
    for k, (x, y, m) in enumerate(ember_positions):
        add_ico(b, (x, y, 0.066 + (k % 2) * 0.008), (0.048, 0.040, 0.022), m, subdiv=1,
                rot=(0, 0, k * 0.7), noise=0.12, seed=920.0 + k)

    # ring of nine camp stones
    for k in range(9):
        a = math.radians(10.0 + k * 40.0) + rng.uniform(-0.08, 0.08)
        radius = 0.385 + rng.uniform(-0.015, 0.015)
        sx = rng.uniform(0.115, 0.150)
        sy = rng.uniform(0.095, 0.130)
        sz = rng.uniform(0.078, 0.100)
        zc = sz * 1.06 + 0.004
        mat = ("FireStone", "FireStoneLight", "FireStoneDark")[k % 3]
        add_ico(b, (radius * math.cos(a), radius * math.sin(a), zc), (sx, sy, sz), mat, subdiv=1,
                rot=(0, 0, a + rng.uniform(-0.4, 0.4)), noise=0.12, seed=930.0 + k)

    # leaning logs (teepee) with glowing top ends
    lean_logs = [
        (20.0, 0.31, 0.32, "EmberOrange"),
        (92.0, 0.30, 0.36, "EmberYellow"),
        (164.0, 0.32, 0.33, "EmberOrange"),
        (236.0, 0.30, 0.38, "EmberYellow"),
        (308.0, 0.32, 0.34, "EmberOrange"),
    ]
    for k, (ang, r0, ztop, tipmat) in enumerate(lean_logs):
        a = math.radians(ang)
        p1 = Vector((r0 * math.cos(a), r0 * math.sin(a), 0.055))
        a2 = a + math.radians(24.0)
        p2 = Vector((0.045 * math.cos(a2), 0.045 * math.sin(a2), ztop))
        add_cyl(b, p1, p2, 0.060, 0.044, 6, "CharredWood", cap_bottom_mat="WoodCut", cap_top_mat=tipmat)
    # two logs lying across the ash
    for k, (p1, p2, r) in enumerate([
        ((-0.30, 0.10, 0.090), (0.27, -0.12, 0.090), 0.052),
        ((0.05, 0.28, 0.086), (-0.10, -0.26, 0.086), 0.046),
    ]):
        add_cyl(b, p1, p2, r, r * 0.92, 6, "CharredWood", cap_bottom_mat="WoodCut", cap_top_mat="WoodCut")
    # two short split sticks
    add_box(b, (-0.20, -0.22, 0.072), (0.20, 0.045, 0.040), "CharredWood",
            rot=(0, 0, math.radians(38)), bevel=0.008)


def _add_flame_tongue(b, base, height, radius, lean, mats, seed, sides=6, twist=0.55, yellow=False):
    rng = random.Random(seed)
    levels = [0.0, 0.16, 0.38, 0.62, 0.82, 0.94]
    rfactors = [0.62, 1.0, 0.92, 0.68, 0.42, 0.20]
    bx, by, bz = base
    lx, ly = lean
    rings = []
    for k, (t, rf) in enumerate(zip(levels, rfactors)):
        cz = bz + height * t
        offx = bx + lx * (t ** 1.5) + math.sin(t * 5.0 + seed) * 0.012
        offy = by + ly * (t ** 1.5) + math.cos(t * 4.0 + seed) * 0.010
        r = radius * rf * (0.94 + rng.random() * 0.12)
        rings.append((Vector((offx, offy, cz)), Vector((r, 0.0, 0.0)), Vector((0.0, r * 0.85, 0.0)), k * twist * 0.22 + seed * 0.13))
    top = Vector((bx + lx + math.sin(seed) * 0.025, by + ly, bz + height))

    # build loft without top cap and attach an apex vertex
    bm = bmesh.new()
    ring_verts = []
    n = sides
    for ring in rings:
        c, u, v, ph = ring
        vs = []
        for i in range(n):
            a = 2.0 * math.pi * i / n + ph
            vs.append(bm.verts.new(c + u * math.cos(a) + v * math.sin(a)))
        ring_verts.append(vs)
    for k in range(len(ring_verts) - 1):
        A, B = ring_verts[k], ring_verts[k + 1]
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((A[i], A[j], B[j], B[i]))
    bm.faces.new(list(reversed(ring_verts[0])))
    tip = bm.verts.new(top)
    A = ring_verts[-1]
    for i in range(n):
        bm.faces.new((A[i], A[(i + 1) % n], tip))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.normal_update()
    face_mats = {}
    for f in bm.faces:
        # find approximate ring level from face center z
        t = (f.calc_center_median().z - bz) / max(height, 1e-6)
        if len(f.verts) == n:
            # bottom n-gon
            face_mats[f] = mats[0]
        elif len(f.verts) == 3:
            # apex triangles
            face_mats[f] = mats[-1] if yellow else mats[1]
        else:
            # side quads: alternate colour by side and level for a faceted flame
            if yellow:
                face_mats[f] = mats[0] if t < 0.5 else mats[1]
            else:
                fc = f.calc_center_median()
                side = int(round(math.atan2(fc.y - by, fc.x - bx) / (2 * math.pi / n))) % 2
                if t < 0.25:
                    face_mats[f] = mats[0]
                elif side == 0:
                    face_mats[f] = mats[1]
                else:
                    face_mats[f] = mats[0] if t < 0.7 else mats[1]
    b.add_bm(bm, lambda c, nn, f: face_mats.get(f, mats[0]))
    bm.free()


def build_flames_geometry(b):
    # Big rear tongue (orange/red shell)
    _add_flame_tongue(b, (0.0, 0.055, 0.11), 0.70, 0.165, (0.025, 0.020),
                      ("FlameRed", "FlameOrange"), seed=1.0)
    # Side tongues
    _add_flame_tongue(b, (-0.115, -0.045, 0.10), 0.45, 0.110, (-0.055, -0.010),
                      ("FlameRed", "FlameOrange"), seed=2.0)
    _add_flame_tongue(b, (0.110, -0.055, 0.10), 0.52, 0.115, (0.060, -0.005),
                      ("FlameRed", "FlameOrange"), seed=3.0)
    # Yellow inner cores placed in front so they remain visible without transparency
    _add_flame_tongue(b, (0.0, -0.085, 0.115), 0.43, 0.115, (0.010, -0.005),
                      ("FlameYellow", "FlameOrange"), seed=4.0, yellow=True)
    _add_flame_tongue(b, (0.010, -0.025, 0.22), 0.34, 0.075, (0.020, 0.010),
                      ("FlameYellow", "FlameYellow"), seed=5.0, yellow=True)
    # small flying embers
    for k, (x, y, z, s) in enumerate([(-0.10, -0.02, 0.62, 0.020), (0.13, 0.01, 0.70, 0.016),
                                      (-0.02, -0.04, 0.83, 0.014), (0.045, 0.02, 0.56, 0.012)]):
        add_ico(b, (x, y, z), (s, s, s * 1.3), "EmberYellow", subdiv=1, rot=(0, 0, k), noise=0.15, seed=950.0 + k)


def build_campfire(coll):
    root = new_root("Campfire", coll, 0.25)
    base_builder = Builder()
    build_campfire_base(base_builder)
    base = base_builder.to_object("CampfireBase", coll)
    parent_identity(base, root)
    flame_builder = Builder()
    build_flames_geometry(flame_builder)
    flames = flame_builder.to_object("Flames", coll)
    parent_identity(flames, root)
    return root, [root, base, flames]


# ---------------------------------------------------------------------------
# Asset 6: Knight (root Knight, KnightBody mesh, KnightSword skinned to hand.R)
# ---------------------------------------------------------------------------
#
# The paladin of the reference sheet: bright gold plate over a pale surcoat, an
# ornate crowned helm with a swept comb and a closed visor, and a long
# ceremonial longsword. Same authoring convention as the warrior - metres,
# +Z up, the model faces -Y, and the sword is rigidly skinned to hand.R.

def _add_knight_cloak(b):
    """Long cream cloak with a gold border, hanging from the shoulders."""
    cols = [-1.0, -2.0 / 3.0, -1.0 / 3.0, 0.0, 1.0 / 3.0, 2.0 / 3.0, 1.0]
    rows = [0.0, 0.22, 0.46, 0.70, 0.86, 1.0]
    thick = 0.022
    jmax = len(rows) - 1

    def pt(i, j, outer):
        t = cols[i]
        s = rows[j]
        x = t * (0.250 + 0.135 * s)
        z = 1.520 - 1.335 * s - 0.014 * s * math.sin(t * 4.0)
        fold = 0.032 * math.cos(t * math.pi * 3.0) + 0.010 * math.sin(t * math.pi * 5.0)
        y = 0.135 + 0.215 * s + fold * s + (thick if outer else 0.0)
        return Vector((x, y, z))

    verts = []
    faces = []
    mats = []
    outer_idx = {}
    inner_idx = {}
    for outer in (True, False):
        for i in range(len(cols)):
            for j in range(len(rows)):
                idx = len(verts)
                verts.append(pt(i, j, outer))
                (outer_idx if outer else inner_idx)[(i, j)] = idx

    def quad(a, c, d, e, mat):
        faces.append((a, c, d, e))
        mats.append(mat)

    for i in range(len(cols) - 1):
        for j in range(len(rows) - 1):
            if j == jmax - 1:
                mat = "GoldBright"
            elif i in (1, 4):
                mat = "ClothCreamDark"
            else:
                mat = "ClothCream"
            quad(outer_idx[(i, j)], outer_idx[(i, j + 1)], outer_idx[(i + 1, j + 1)], outer_idx[(i + 1, j)], mat)
            inner_mat = "GoldMid" if j == jmax - 1 else "ClothCreamDark"
            quad(inner_idx[(i, j)], inner_idx[(i + 1, j)], inner_idx[(i + 1, j + 1)], inner_idx[(i, j + 1)], inner_mat)
    imax = len(cols) - 1
    for i in range(imax):
        quad(outer_idx[(i, 0)], outer_idx[(i + 1, 0)], inner_idx[(i + 1, 0)], inner_idx[(i, 0)], "GoldMid")
        quad(outer_idx[(i, jmax)], inner_idx[(i, jmax)], inner_idx[(i + 1, jmax)], outer_idx[(i + 1, jmax)], "GoldBright")
    for j in range(jmax):
        quad(outer_idx[(0, j)], inner_idx[(0, j)], inner_idx[(0, j + 1)], outer_idx[(0, j + 1)], "GoldMid")
        quad(outer_idx[(imax, j)], outer_idx[(imax, j + 1)], inner_idx[(imax, j + 1)], inner_idx[(imax, j)], "GoldMid")
    b.add(verts, faces, mats)


def _add_knight_star(b, center, radius, length, mat_edge, mat_core):
    """Small sunburst plate: six thin blades around a raised core."""
    for k in range(6):
        a = math.radians(k * 60.0)
        add_box(b, center, (0.014, 0.014, length), mat_edge, rot=(0.0, a, 0.0), bevel=0.003)
    add_ico(b, center, (radius, radius * 0.62, radius), mat_core, subdiv=1)


def build_knight_geometry(b):
    hips = {"L": Vector((0.118, 0.0, 1.005)), "R": Vector((-0.118, 0.0, 1.005))}
    knees = {"L": Vector((0.152, -0.050, 0.575)), "R": Vector((-0.154, 0.020, 0.575))}
    ankles = {"L": Vector((0.158, -0.072, 0.170)), "R": Vector((-0.160, 0.042, 0.170))}

    # ---- legs: cuisses, poleyns, greaves and sabatons ----
    for side, sx in (("L", 1), ("R", -1)):
        b.chain = ["thigh." + side, "shin." + side, "foot." + side, "hips"]
        hip, knee, ankle = hips[side], knees[side], ankles[side]
        add_cyl(b, hip, hip.lerp(knee, 0.34), 0.106, 0.114, 8, "LeatherDark")
        add_cyl(b, hip.lerp(knee, 0.08), knee, 0.116, 0.092, 8, "GoldMid")
        cu = hip.lerp(knee, 0.52)
        add_box(b, (cu.x + sx * 0.012, cu.y - 0.100, cu.z), (0.038, 0.034, 0.290), "GoldBright", bevel=0.008)
        # poleyn (knee cop) with a small side fin
        add_ico(b, knee + Vector((0.0, -0.062, 0.008)), (0.079, 0.070, 0.086), "GoldBright", subdiv=1)
        add_box(b, knee + Vector((sx * 0.054, -0.072, 0.006)), (0.042, 0.072, 0.054), "GoldMid",
                rot=(0, 0, math.radians(12 * sx)), bevel=0.010)
        # greave with a shin ridge and two lames
        add_cyl(b, knee, ankle, 0.084, 0.066, 8, "GoldBright")
        shin = knee.lerp(ankle, 0.5)
        add_box(b, (shin.x, shin.y - 0.082, shin.z), (0.032, 0.030, 0.235), "GoldMid", bevel=0.007)
        for t in (0.30, 0.62):
            p = knee.lerp(ankle, t)
            add_cyl(b, p - Vector((0.0, 0.0, 0.020)), p + Vector((0.0, 0.0, 0.020)), 0.081, 0.078, 8, "GoldMid")
        add_cyl(b, ankle + Vector((0, 0, -0.012)), ankle + Vector((0, 0, 0.058)), 0.078, 0.086, 8, "LeatherDark")
        # sabaton: a gold foot plate with an overlapping lame and a pointed toe
        fc = Vector((ankle.x + sx * 0.004, ankle.y - 0.054, 0.058))
        rot = (0, 0, math.radians(7 * sx))
        add_box(b, fc, (0.152, 0.300, 0.116), "GoldMid", rot=rot, bevel=0.026)
        add_box(b, fc + Vector((0, 0, 0.060)), (0.134, 0.238, 0.052), "GoldBright", rot=rot, bevel=0.016)
        add_pyramid(b, fc + Vector((0.0, -0.188, 0.0)), Vector((0.064, 0.0, 0.0)), Vector((0.0, 0.058, 0.0)),
                    fc + Vector((0.0, -0.350, -0.010)), "GoldBright")
        add_ico(b, fc + Vector((sx * 0.070, -0.052, 0.052)), (0.018, 0.016, 0.016), "GoldDark", subdiv=1)

    # ---- fauld, tassets and the pale surcoat ----
    b.chain = ["hips", "spine"]
    fauld_rings = [
        zring(0.945, 0.214, 0.174),
        zring(0.988, 0.230, 0.186),
        zring(1.032, 0.226, 0.180),
        zring(1.072, 0.206, 0.164),
    ]

    def fauld_mat(c, n, f):
        if abs(n.z) > 0.8:
            return "GoldDark"
        if c.z > 1.020:
            return "GoldBright"
        return "GoldMid"

    add_loft(b, fauld_rings, 10, "GoldBright", mat_fn=fauld_mat, cap_start=True, cap_end=True)
    for sx in (-1, 1):
        tass = (math.radians(-6), 0, math.radians(-9 * sx))
        add_box(b, (sx * 0.172, -0.112, 0.905), (0.112, 0.064, 0.188), "GoldBright", rot=tass, bevel=0.020)
        add_box(b, (sx * 0.172, -0.126, 0.812), (0.094, 0.052, 0.078), "GoldMid", rot=tass, bevel=0.014)
    add_box(b, (0.0, -0.196, 0.900), (0.158, 0.028, 0.410), "ClothCream", rot=(math.radians(-5), 0, 0), bevel=0.012)
    add_box(b, (0.0, -0.216, 0.706), (0.166, 0.032, 0.042), "GoldBright", rot=(math.radians(-5), 0, 0), bevel=0.008)
    add_box(b, (0.0, 0.196, 0.900), (0.158, 0.028, 0.410), "ClothCream", rot=(math.radians(5), 0, 0), bevel=0.012)
    add_box(b, (0.0, 0.216, 0.706), (0.166, 0.032, 0.042), "GoldBright", rot=(math.radians(5), 0, 0), bevel=0.008)

    # ---- cuirass, belt and pauldrons ----
    b.chain = ["hips", "spine", "chest"]
    torso_rings = [
        zring(1.015, 0.198, 0.144),
        zring(1.105, 0.214, 0.158),
        zring(1.230, 0.240, 0.172),
        zring(1.360, 0.274, 0.186),
        zring(1.470, 0.248, 0.162),
        zring(1.520, 0.130, 0.114),
    ]

    def torso_mat(c, n, f):
        if abs(n.z) > 0.8 or c.z > 1.492:
            return "GoldDark"
        if n.y < -0.35:
            return "GoldBright"
        return "GoldMid"

    add_loft(b, torso_rings, 10, "GoldMid", mat_fn=torso_mat, cap_start=True, cap_end=True)
    add_box(b, (0.0, -0.198, 1.255), (0.032, 0.050, 0.400), "GoldBright", bevel=0.010)
    for sx in (-1, 1):
        add_box(b, (sx * 0.152, -0.152, 1.300), (0.032, 0.040, 0.300), "GoldMid",
                rot=(0, 0, math.radians(-14 * sx)), bevel=0.008)
    _add_knight_star(b, (0.0, -0.226, 1.322), 0.030, 0.090, "GoldBright", "GemRed")
    # belt and buckle
    add_loft(b, [zring(1.020, 0.210, 0.154), zring(1.075, 0.210, 0.154)], 10, "LeatherDark",
             cap_start=True, cap_end=True)
    add_box(b, (0.0, -0.170, 1.048), (0.102, 0.040, 0.086), "GoldBright", bevel=0.014)
    add_box(b, (0.0, -0.193, 1.048), (0.054, 0.024, 0.044), "GemRed", bevel=0.008)
    # pauldrons: three stacked lames and a crimson stud
    b.chain = ["upperarm.L", "upperarm.R", "chest"]
    for sx in (-1, 1):
        sh = Vector((sx * 0.335, 0.0, 1.520))
        add_ico(b, sh, (0.158, 0.152, 0.108), "GoldBright", subdiv=1)
        add_ico(b, sh + Vector((sx * 0.032, 0.0, -0.078)), (0.152, 0.146, 0.060), "GoldMid", subdiv=1)
        add_ico(b, sh + Vector((sx * 0.048, 0.0, -0.142)), (0.142, 0.136, 0.054), "GoldBright", subdiv=1)
        add_box(b, sh + Vector((0.0, 0.0, 0.080)), (0.054, 0.244, 0.032), "GoldDark",
                rot=(0, 0, math.radians(-6 * sx)), bevel=0.008)
        add_ico(b, sh + Vector((sx * 0.078, -0.152, 0.012)), (0.028, 0.026, 0.028), "GemRed", subdiv=1)

    # ---- arms: rerebrace, couter, vambrace, gauntlet ----
    arms = {
        "R": (Vector((-0.315, 0.0, 1.500)), Vector((-0.430, -0.040, 1.285)), Vector((-0.405, -0.140, 1.125))),
        "L": (Vector((0.315, 0.0, 1.500)), Vector((0.432, -0.055, 1.290)), Vector((0.372, -0.152, 1.145))),
    }
    for side, sx in (("R", -1), ("L", 1)):
        b.chain = ["upperarm." + side, "forearm." + side, "hand." + side, "chest"]
        sh, el, wr = arms[side]
        add_cyl(b, sh, el, 0.094, 0.080, 8, "GoldMid")
        add_cyl(b, sh.lerp(el, 0.08), sh.lerp(el, 0.30), 0.086, 0.092, 8, "LeatherDark")
        add_ico(b, el, (0.084, 0.084, 0.084), "GoldBright", subdiv=1)
        add_box(b, el + Vector((sx * 0.040, -0.050, 0.0)), (0.032, 0.064, 0.088), "GoldDark", bevel=0.009)
        add_cyl(b, el, wr, 0.086, 0.066, 8, "GoldBright")
        d = (wr - el).normalized()
        for t in (0.34, 0.66):
            p = el.lerp(wr, t)
            add_cyl(b, p - d * 0.016, p + d * 0.016, 0.080, 0.076, 8, "GoldMid")
        # gauntlet: cuff, hand and fingers
        hand = wr + d * 0.062
        add_cyl(b, wr, hand, 0.070, 0.062, 8, "GoldDark")
        add_ico(b, hand + Vector((0.0, -0.030, -0.012)), (0.064, 0.062, 0.078), "GoldBright", subdiv=1)
        add_box(b, hand + Vector((0.0, -0.092, -0.028)), (0.086, 0.078, 0.048), "GoldMid",
                rot=(math.radians(-24), 0, 0), bevel=0.010)

    # ---- gorget ----
    b.chain = ["neck", "chest"]
    add_loft(b, [zring(1.492, 0.122, 0.114), zring(1.556, 0.134, 0.128), zring(1.606, 0.110, 0.106)],
             10, "GoldBright", cap_start=True, cap_end=True)

    # ---- helm: skull, comb crest, crown points and closed visor ----
    b.chain = ["head", "neck"]
    add_ico(b, (0.0, -0.024, 1.760), (0.150, 0.154, 0.126), "GoldBright", subdiv=2)
    add_loft(b, [
        yring(-0.150, 1.845, 0.028, 0.052),
        yring(-0.020, 1.900, 0.034, 0.070),
        yring(0.120, 1.880, 0.030, 0.058),
        yring(0.190, 1.820, 0.022, 0.036),
    ], 8, "GoldMid", cap_start=True, cap_end=True)
    for yy, top, hh in ((-0.115, 1.915, 0.046), (-0.025, 1.965, 0.058), (0.060, 1.950, 0.052),
                        (0.140, 1.912, 0.040)):
        add_pyramid(b, (0.0, yy, top - 0.012), Vector((0.026, 0.0, 0.0)), Vector((0.0, 0.032, 0.0)),
                    (0.0, yy, top + hh), "GoldDark")
    add_box(b, (0.0, -0.150, 1.742), (0.192, 0.072, 0.202), "GoldMid", bevel=0.024)
    add_box(b, (0.0, -0.184, 1.812), (0.152, 0.030, 0.028), "GoldBright", bevel=0.008)
    add_box(b, (0.0, -0.188, 1.742), (0.028, 0.036, 0.152), "GoldBright", bevel=0.008)
    for sx in (-1, 1):
        add_box(b, (sx * 0.054, -0.192, 1.766), (0.074, 0.026, 0.030), "EyeDark",
                rot=(0, 0, math.radians(-7 * sx)), bevel=0.005)
        for row in range(3):
            add_ico(b, (sx * 0.050, -0.188, 1.706 - row * 0.020), (0.012, 0.010, 0.010), "EyeDark", subdiv=1)
        # cheek plate and plume socket
        add_box(b, (sx * 0.142, -0.008, 1.702), (0.040, 0.134, 0.154), "GoldMid",
                rot=(0, math.radians(-7 * sx), 0), bevel=0.014)
        add_ico(b, (sx * 0.152, 0.014, 1.796), (0.034, 0.044, 0.042), "GoldDark", subdiv=1)
    add_loft(b, [zring(1.658, 0.152, 0.148), zring(1.616, 0.172, 0.170), zring(1.586, 0.170, 0.174)],
             10, "GoldMid", cap_start=True, cap_end=True)
    add_ico(b, (0.0, -0.010, 1.640), (0.124, 0.120, 0.072), "GoldDark", subdiv=1)

    # ---- cloak ----
    b.chain = ["chest", "spine"]
    _add_knight_cloak(b)


def build_knight_sword_geometry(b):
    """Ceremonial longsword, authored in (X across the guard, Y along the blade,
    Z thickness) and remapped to Blender-local (X, thickness, blade) at the end,
    so the blade ends up along Blender +Z and the resting pose can be baked in."""
    start = len(b.verts)
    # grip with gold wire wrap
    add_cyl(b, (0, -0.135, 0), (0, 0.115, 0), 0.026, 0.026, 8, "LeatherDark")
    for y0 in (-0.115, -0.075, -0.035, 0.005, 0.045, 0.082):
        add_cyl(b, (0, y0, 0), (0, y0 + 0.016, 0), 0.031, 0.031, 8, "GoldBright")
    # pommel with a ring and a crimson jewel
    add_ico(b, (0, -0.175, 0), (0.048, 0.048, 0.044), "GoldBright", subdiv=1)
    add_cyl(b, (0, -0.174, 0), (0, -0.150, 0), 0.036, 0.036, 8, "GoldDark")
    add_ico(b, (0, -0.222, 0), (0.024, 0.020, 0.024), "GemRed", subdiv=1)
    # long flared crossguard
    add_box(b, (0, 0.135, 0), (0.300, 0.046, 0.052), "GoldBright", bevel=0.014)
    for sx in (-1, 1):
        add_box(b, (sx * 0.152, 0.135, 0), (0.036, 0.054, 0.062), "GoldMid", bevel=0.010)
        add_ico(b, (sx * 0.182, 0.135, 0), (0.020, 0.024, 0.024), "GoldDark", subdiv=1)
    add_box(b, (0, 0.135, 0), (0.070, 0.056, 0.064), "GoldMid", bevel=0.012)
    add_ico(b, (0, 0.096, 0), (0.036, 0.024, 0.034), "GemRed", subdiv=1)
    # blade: a silver edge around a slightly darker fuller
    rings = [(0.170, 0.112, 0.032), (0.600, 0.094, 0.026), (0.980, 0.068, 0.020)]
    verts = []
    idxs = []
    for y, w, t in rings:
        pts = [
            Vector((-w / 2, y, 0.0)),
            Vector((-w / 4, y, t / 2)),
            Vector((w / 4, y, t / 2)),
            Vector((w / 2, y, 0.0)),
            Vector((w / 4, y, -t / 2)),
            Vector((-w / 4, y, -t / 2)),
        ]
        ids = []
        for p in pts:
            ids.append(len(verts))
            verts.append(p)
        idxs.append(ids)
    faces = []
    mats = []

    def edge_mat(i):
        return "SilverDark" if i in (1, 4) else "SilverLight"

    for k in range(len(idxs) - 1):
        A = idxs[k]
        B = idxs[k + 1]
        for i in range(6):
            j = (i + 1) % 6
            faces.append((A[i], A[j], B[j], B[i]))
            mats.append(edge_mat(i))
    faces.append(tuple(idxs[0]))
    mats.append("SilverDark")
    tip_idx = len(verts)
    verts.append(Vector((0.0, 1.062, 0.0)))
    A = idxs[-1]
    for i in range(6):
        j = (i + 1) % 6
        faces.append((A[i], A[j], tip_idx))
        mats.append(edge_mat(i))
    b.add(verts, faces, mats)
    for i in range(start, len(b.verts)):
        v = b.verts[i]
        b.verts[i] = Vector((v.x, v.z, v.y))


def build_knight(coll):
    root = new_root("Knight", coll, 0.25)

    body_builder = Builder()
    build_knight_geometry(body_builder)

    sword_builder = Builder()
    build_knight_sword_geometry(sword_builder)
    pivot_matrix = (
        Matrix.Translation(KNIGHT_SWORD_PIVOT_LOCATION)
        @ Euler(KNIGHT_SWORD_PIVOT_ROTATION, "XYZ").to_matrix().to_4x4()
    )
    sword_builder.verts = [pivot_matrix @ v for v in sword_builder.verts]
    sword_builder.chains = [["hand.R"]] * len(sword_builder.verts)

    objects = build_rigged(
        coll, root, "Knight", body_builder, KNIGHT_BONES, _knight_clips(),
        extra_meshes=[("KnightSword", sword_builder)],
    )
    return root, objects


# ---------------------------------------------------------------------------
# Rigging: skeleton, deterministic skin weights and animation clips
# ---------------------------------------------------------------------------
#
# Warrior and wolf are rigged and exported with skins; the other three assets
# stay static.  The rig lives in the same space as the geometry (metres, +Z up,
# the model faces -Y).  Pose values are rotations about the armature axes, so
# one field means the same thing everywhere:
#
#   pitch > 0 - the bone tip swings to the model front (-Y): a knee or hand
#               moves forward, a torso leans forward, a horizontal bone
#               (wolf neck, head) dips down;
#   yaw   > 0 - the tip turns to the model left (+X) on horizontal bones and
#               twists vertical ones (torso turn, head turn);
#   roll  > 0 - the tip drops to the model right and the whole body rolls.
#
# Skinning never solves a heat map: every vertex carries the list of bones it
# may belong to (Builder.chain) and gets the two closest ones, normalised.

FPS = 30
SWORD_PIVOT_LOCATION = Vector((-0.35, -0.155, 1.00))
SWORD_PIVOT_ROTATION = (math.radians(22.0), math.radians(-8.0), 0.0)


def new_armature(name, coll, bones):
    """bones: [(bone, head, tail, parent)] in armature space."""
    arm_data = bpy.data.armatures.new(name + "Data")
    arm = bpy.data.objects.new(name, arm_data)
    coll.objects.link(arm)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    edit_bones = {}
    for bone_name, head, tail, parent in bones:
        eb = arm_data.edit_bones.new(bone_name)
        eb.head = Vector(head)
        eb.tail = Vector(tail)
        eb.roll = 0.0
        eb.use_connect = False
        if parent is not None:
            eb.parent = edit_bones[parent]
        edit_bones[bone_name] = eb
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    return arm


def bone_segments(arm):
    return {b.name: (b.head_local.copy(), b.tail_local.copy()) for b in arm.data.bones}


def _distance_to_bone(point, head, tail):
    segment = tail - head
    length_sq = segment.length_squared
    if length_sq <= 1e-12:
        return (point - head).length
    t = max(0.0, min(1.0, (point - head).dot(segment) / length_sq))
    return (point - (head + segment * t)).length


def bind_skin(mesh_obj, arm, chains, power=4.0, eps=0.02):
    """Two closest bones of every vertex chain, weights normalised to 1."""
    mesh = mesh_obj.data
    assert len(chains) == len(mesh.vertices), (len(chains), len(mesh.vertices))
    bones = bone_segments(arm)
    collected = {name: [] for name in bones}
    for index, vertex in enumerate(mesh.vertices):
        chain = chains[index]
        assert chain, "vertex %d has no bone chain" % index
        scored = []
        for bone_name in chain:
            head, tail = bones[bone_name]
            distance = _distance_to_bone(vertex.co, head, tail)
            scored.append((1.0 / ((distance + eps) ** power), bone_name))
        scored.sort(key=lambda item: item[0], reverse=True)
        scored = scored[:2]
        total = sum(weight for weight, _ in scored)
        for weight, bone_name in scored:
            collected[bone_name].append((index, weight / total))
    groups = {}
    for bone in arm.data.bones:
        groups[bone.name] = mesh_obj.vertex_groups.new(name=bone.name)
    weighted = 0
    for bone_name, entries in collected.items():
        for index, weight in entries:
            groups[bone_name].add([index], weight, "REPLACE")
            weighted += 1
    modifier = mesh_obj.modifiers.new("Armature", "ARMATURE")
    modifier.object = arm
    mesh_obj.parent = arm
    mesh_obj.matrix_parent_inverse = Matrix.Identity(4)
    mesh_obj.location = (0.0, 0.0, 0.0)
    mesh_obj.rotation_euler = (0.0, 0.0, 0.0)
    mesh_obj.scale = (1.0, 1.0, 1.0)
    return weighted


def _rest_basis(pb, rotation):
    """Basis quaternion that rotates the bone about the armature axes."""
    head = pb.bone.head_local
    about_head = Matrix.Translation(head) @ rotation @ Matrix.Translation(-head)
    rest = pb.bone.matrix_local
    return (rest.inverted() @ about_head @ rest).to_quaternion()


def pose_rotation(pb, pitch=0.0, yaw=0.0, roll=0.0):
    direction = pb.bone.tail_local - pb.bone.head_local
    sign = -1.0 if direction.length_squared > 1e-9 and direction.normalized().z < -0.5 else 1.0
    rotation = Euler(
        (math.radians(pitch * sign), math.radians(roll), math.radians(yaw)), "XYZ"
    ).to_matrix().to_4x4()
    return _rest_basis(pb, rotation)


def pose_location(pb, up=0.0, forward=0.0, side=0.0):
    """Bone-local translation of an offset given in armature axes."""
    offset = Vector((side, -forward, up))
    return pb.bone.matrix_local.to_3x3().inverted() @ offset


def make_clip(arm, clip_name, keys):
    """keys: [(frame, {bone: {"pitch"|"yaw"|"roll"|"up"|"forward"|"side": value}})]

    Every clip keys all of its bones on every key, so a clip never depends on
    the pose it was reached from.
    """
    fields = {}
    for _, pose in keys:
        for bone_name, values in pose.items():
            fields.setdefault(bone_name, set()).update(values.keys())
    arm.animation_data_create()
    action = bpy.data.actions.new(clip_name)
    action.use_fake_user = True
    arm.animation_data.action = action
    for frame, pose in keys:
        for bone_name, used in fields.items():
            pb = arm.pose.bones[bone_name]
            values = pose.get(bone_name, {})
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = pose_rotation(
                pb, values.get("pitch", 0.0), values.get("yaw", 0.0), values.get("roll", 0.0)
            )
            pb.keyframe_insert("rotation_quaternion", frame=frame)
            if used & {"up", "forward", "side"}:
                pb.location = pose_location(
                    pb, values.get("up", 0.0), values.get("forward", 0.0), values.get("side", 0.0)
                )
                pb.keyframe_insert("location", frame=frame)
    arm.animation_data.action = None
    # Push every clip into its own NLA track: the exporter then writes exactly
    # the tracks of this armature and never borrows the other character's
    # actions (which share bone names such as "head").
    track = arm.animation_data.nla_tracks.new()
    track.name = clip_name
    strip = track.strips.new(clip_name, int(keys[0][0]), action)
    strip.name = clip_name
    return action


def reset_pose(arm):
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
        pb.location = (0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)


def mirror_pose(pose):
    """Swap left/right bones and negate the rotations that flip with them."""
    out = {}
    for bone_name, values in pose.items():
        if bone_name.endswith(".L"):
            bone_name = bone_name[:-2] + ".R"
        elif bone_name.endswith(".R"):
            bone_name = bone_name[:-2] + ".L"
        out[bone_name] = {
            key: (-value if key in ("yaw", "roll", "side") else value)
            for key, value in values.items()
        }
    return out


def build_rigged(coll, root, name, body_builder, bones, clips, extra_meshes=()):
    """Shared path for warrior and wolf: mesh -> skeleton -> weights -> clips."""
    arm = new_armature(name + "Skeleton", coll, bones)
    parent_identity(arm, root)
    body = body_builder.to_object(name + "Body", coll)
    assert len(body.data.vertices) == len(body_builder.verts), "mesh vertex order changed"
    bind_skin(body, arm, body_builder.chains)
    objects = [root, arm, body]
    for mesh_name, builder in extra_meshes:
        mesh = builder.to_object(mesh_name, coll)
        bind_skin(mesh, arm, builder.chains)
        objects.append(mesh)
    for clip_name, keys in clips:
        make_clip(arm, clip_name, keys)
    reset_pose(arm)
    return objects


# ---------------------------------------------------------------------------
# Warrior skeleton and clips
# ---------------------------------------------------------------------------

# 21 bones: the 17 of the first rig plus a toe per foot (heel-toe roll) and a
# clavicle per side (chest -> upperarm, as in the Unreal mannequin). Feet keep
# the warrior's names so the same Godot code drives warrior, knight and hero.
WARRIOR_BONES = [
    ("hips", (0.0, 0.0, 0.92), (0.0, 0.0, 1.10), None),
    ("spine", (0.0, 0.0, 1.10), (0.0, 0.0, 1.30), "hips"),
    ("chest", (0.0, 0.0, 1.30), (0.0, -0.010, 1.44), "spine"),
    ("neck", (0.0, -0.010, 1.44), (0.0, -0.020, 1.55), "chest"),
    ("head", (0.0, -0.020, 1.55), (0.0, -0.030, 1.76), "neck"),
    ("thigh.L", (0.105, 0.0, 0.94), (0.142, -0.055, 0.53), "hips"),
    ("shin.L", (0.142, -0.055, 0.53), (0.152, -0.075, 0.155), "thigh.L"),
    ("foot.L", (0.152, -0.075, 0.155), (0.158, -0.190, 0.065), "shin.L"),
    ("toe.L", (0.158, -0.190, 0.065), (0.160, -0.255, 0.048), "foot.L"),
    ("thigh.R", (-0.105, 0.0, 0.94), (-0.145, 0.015, 0.53), "hips"),
    ("shin.R", (-0.145, 0.015, 0.53), (-0.155, 0.035, 0.155), "thigh.R"),
    ("foot.R", (-0.155, 0.035, 0.155), (-0.161, -0.080, 0.065), "shin.R"),
    ("toe.R", (-0.161, -0.080, 0.065), (-0.163, -0.145, 0.048), "foot.R"),
    ("clavicle.L", (0.045, 0.0, 1.40), (0.275, 0.0, 1.395), "chest"),
    ("upperarm.L", (0.275, 0.0, 1.395), (0.390, -0.060, 1.20), "clavicle.L"),
    ("forearm.L", (0.390, -0.060, 1.20), (0.330, -0.140, 1.015), "upperarm.L"),
    ("hand.L", (0.330, -0.140, 1.015), (0.325, -0.200, 0.985), "forearm.L"),
    ("clavicle.R", (-0.045, 0.0, 1.40), (-0.275, 0.0, 1.395), "chest"),
    ("upperarm.R", (-0.275, 0.0, 1.395), (-0.385, -0.035, 1.19), "clavicle.R"),
    ("forearm.R", (-0.385, -0.035, 1.19), (-0.360, -0.125, 1.045), "upperarm.R"),
    ("hand.R", (-0.360, -0.125, 1.045), (-0.355, -0.190, 1.015), "forearm.R"),
]


def _warrior_walk_contact():
    return {
        "thigh.L": {"pitch": 26.0}, "shin.L": {"pitch": -6.0}, "foot.L": {"pitch": 6.0},
        "toe.L": {"pitch": -8.0},
        "thigh.R": {"pitch": -20.0}, "shin.R": {"pitch": -18.0}, "foot.R": {"pitch": 10.0},
        "toe.R": {"pitch": 16.0},
        "upperarm.L": {"pitch": -15.0, "roll": -5.0}, "forearm.L": {"pitch": -14.0},
        "upperarm.R": {"pitch": 13.0}, "forearm.R": {"pitch": -18.0},
        "clavicle.L": {"yaw": -4.0}, "clavicle.R": {"yaw": 4.0},
        "hips": {"up": -0.022, "yaw": -5.0}, "spine": {"pitch": 2.0},
        "chest": {"pitch": 1.0, "yaw": 6.0}, "head": {"yaw": -3.0, "pitch": 1.0},
    }


def _warrior_walk_pass():
    return {
        "thigh.L": {"pitch": 6.0}, "shin.L": {"pitch": -4.0}, "foot.L": {"pitch": 0.0},
        "toe.L": {"pitch": 2.0},
        "thigh.R": {"pitch": -2.0}, "shin.R": {"pitch": -46.0}, "foot.R": {"pitch": -12.0},
        "toe.R": {"pitch": -6.0},
        "upperarm.L": {"pitch": 0.0, "roll": -3.0}, "forearm.L": {"pitch": -16.0},
        "upperarm.R": {"pitch": 0.0}, "forearm.R": {"pitch": -14.0},
        "clavicle.L": {"yaw": 0.0}, "clavicle.R": {"yaw": 0.0},
        "hips": {"up": 0.016}, "spine": {"pitch": 2.0}, "chest": {"pitch": 1.0},
        "head": {"pitch": -1.0},
    }


def _warrior_run_contact():
    return {
        "thigh.L": {"pitch": 38.0}, "shin.L": {"pitch": -16.0}, "foot.L": {"pitch": 8.0},
        "toe.L": {"pitch": -12.0},
        "thigh.R": {"pitch": -30.0}, "shin.R": {"pitch": -48.0}, "foot.R": {"pitch": 14.0},
        "toe.R": {"pitch": 20.0},
        "upperarm.L": {"pitch": -42.0, "roll": -8.0}, "forearm.L": {"pitch": -62.0},
        "upperarm.R": {"pitch": 36.0}, "forearm.R": {"pitch": -70.0},
        "clavicle.L": {"yaw": -7.0}, "clavicle.R": {"yaw": 7.0},
        "hips": {"up": -0.036, "yaw": -7.0, "pitch": -3.0}, "spine": {"pitch": 9.0},
        "chest": {"pitch": 3.0, "yaw": 8.0}, "head": {"pitch": -5.0},
    }


def _warrior_run_flight():
    return {
        "thigh.L": {"pitch": 10.0}, "shin.L": {"pitch": -26.0}, "foot.L": {"pitch": -8.0},
        "toe.L": {"pitch": -4.0},
        "thigh.R": {"pitch": -8.0}, "shin.R": {"pitch": -84.0}, "foot.R": {"pitch": -18.0},
        "toe.R": {"pitch": -10.0},
        "upperarm.L": {"pitch": -8.0, "roll": -6.0}, "forearm.L": {"pitch": -56.0},
        "upperarm.R": {"pitch": 6.0}, "forearm.R": {"pitch": -62.0},
        "clavicle.L": {"yaw": -2.0}, "clavicle.R": {"yaw": 2.0},
        "hips": {"up": 0.048}, "spine": {"pitch": 10.0}, "chest": {"pitch": 3.0},
        "head": {"pitch": -3.0},
    }


def _with_stance(keys):
    """Key the clavicle/toe bones at the clip's first frame.

    A clip only keys the bones it names; anything else holds its rest pose. To
    stop a shoulder or toe angle leaking in from the previous stance, each clip
    states them once at frame 0 (walk and run already carry real values).
    """
    stance = {
        "clavicle.L": {"yaw": 0.0}, "clavicle.R": {"yaw": 0.0},
        "toe.L": {"pitch": 0.0}, "toe.R": {"pitch": 0.0},
    }
    out = []
    for index, (frame, pose) in enumerate(keys):
        merged = {bone: dict(values) for bone, values in pose.items()}
        if index == 0:
            for bone, values in stance.items():
                merged.setdefault(bone, dict(values))
        out.append((frame, merged))
    return out


def _warrior_clips():
    clips = [
        ("Idle", [
            (0, {
                "spine": {"pitch": 1.0}, "chest": {"pitch": 1.5}, "neck": {"pitch": -1.0},
                "head": {"pitch": -1.0}, "upperarm.L": {"pitch": 2.0}, "forearm.L": {"pitch": -4.0},
                "upperarm.R": {"pitch": 2.0}, "forearm.R": {"pitch": -3.0},
                "thigh.L": {"pitch": 0.0}, "thigh.R": {"pitch": 0.0}, "hips": {"up": 0.0},
            }),
            (20, {
                "spine": {"pitch": 2.5}, "chest": {"pitch": 3.0}, "neck": {"pitch": 0.5},
                "head": {"pitch": 1.5, "yaw": 4.0}, "upperarm.L": {"pitch": 4.0, "roll": 2.0},
                "forearm.L": {"pitch": -7.0}, "upperarm.R": {"pitch": 4.0},
                "forearm.R": {"pitch": -5.0}, "thigh.L": {"pitch": 1.0}, "thigh.R": {"pitch": 1.0},
                "hips": {"up": 0.012},
            }),
            (40, {
                "spine": {"pitch": 0.5}, "chest": {"pitch": 1.0}, "neck": {"pitch": -1.5},
                "head": {"pitch": -2.0, "yaw": -3.0}, "upperarm.L": {"pitch": 1.0},
                "forearm.L": {"pitch": -4.0}, "upperarm.R": {"pitch": 1.0},
                "forearm.R": {"pitch": -3.0}, "thigh.L": {"pitch": -1.0}, "thigh.R": {"pitch": -1.0},
                "hips": {"up": -0.004},
            }),
            (60, {
                "spine": {"pitch": 1.0}, "chest": {"pitch": 1.5}, "neck": {"pitch": -1.0},
                "head": {"pitch": -1.0}, "upperarm.L": {"pitch": 2.0}, "forearm.L": {"pitch": -4.0},
                "upperarm.R": {"pitch": 2.0}, "forearm.R": {"pitch": -3.0},
                "thigh.L": {"pitch": 0.0}, "thigh.R": {"pitch": 0.0}, "hips": {"up": 0.0},
            }),
        ]),
        ("Walk", [
            (0, _warrior_walk_contact()),
            (6, _warrior_walk_pass()),
            (12, mirror_pose(_warrior_walk_contact())),
            (18, mirror_pose(_warrior_walk_pass())),
            (24, _warrior_walk_contact()),
        ]),
        ("Run", [
            (0, _warrior_run_contact()),
            (4, _warrior_run_flight()),
            (8, mirror_pose(_warrior_run_contact())),
            (12, mirror_pose(_warrior_run_flight())),
            (16, _warrior_run_contact()),
        ]),
        ("Attack", [
            (0, {
                "upperarm.R": {"pitch": 0.0}, "forearm.R": {"pitch": 0.0}, "upperarm.L": {"pitch": 0.0},
                "forearm.L": {"pitch": 0.0}, "chest": {"yaw": 0.0, "pitch": 0.0}, "spine": {"pitch": 0.0},
                "hips": {"yaw": 0.0, "pitch": 0.0}, "head": {"pitch": 0.0}, "thigh.L": {"pitch": 0.0},
                "thigh.R": {"pitch": 0.0},
            }),
            (3, {
                "upperarm.R": {"pitch": -44.0, "roll": -14.0}, "forearm.R": {"pitch": -28.0},
                "upperarm.L": {"pitch": -12.0}, "forearm.L": {"pitch": -10.0},
                "chest": {"yaw": -12.0, "pitch": -3.0}, "spine": {"pitch": -4.0},
                "hips": {"yaw": -6.0, "pitch": -1.0}, "head": {"pitch": -3.0},
                "thigh.L": {"pitch": -4.0}, "thigh.R": {"pitch": 4.0},
            }),
            (8, {
                "upperarm.R": {"pitch": 38.0, "roll": 10.0}, "forearm.R": {"pitch": -8.0},
                "upperarm.L": {"pitch": 8.0}, "forearm.L": {"pitch": -6.0},
                "chest": {"yaw": 14.0, "pitch": 4.0}, "spine": {"pitch": 6.0},
                "hips": {"yaw": 7.0, "pitch": 1.0}, "head": {"pitch": 4.0},
                "thigh.L": {"pitch": 6.0}, "thigh.R": {"pitch": -6.0},
            }),
            (12, {
                "upperarm.R": {"pitch": 54.0, "roll": 14.0}, "forearm.R": {"pitch": 4.0},
                "upperarm.L": {"pitch": 6.0}, "forearm.L": {"pitch": -8.0},
                "chest": {"yaw": 16.0, "pitch": 6.0}, "spine": {"pitch": 7.0},
                "hips": {"yaw": 6.0, "pitch": 1.0}, "head": {"pitch": 3.0},
                "thigh.L": {"pitch": 5.0}, "thigh.R": {"pitch": -5.0},
            }),
            (18, {
                "upperarm.R": {"pitch": 0.0}, "forearm.R": {"pitch": 0.0}, "upperarm.L": {"pitch": 0.0},
                "forearm.L": {"pitch": 0.0}, "chest": {"yaw": 0.0, "pitch": 0.0}, "spine": {"pitch": 0.0},
                "hips": {"yaw": 0.0, "pitch": 0.0}, "head": {"pitch": 0.0}, "thigh.L": {"pitch": 0.0},
                "thigh.R": {"pitch": 0.0},
            }),
        ]),
        ("Hurt", [
            (0, {
                "spine": {"pitch": -8.0}, "chest": {"pitch": -6.0}, "head": {"pitch": -10.0},
                "upperarm.L": {"pitch": -16.0}, "upperarm.R": {"pitch": -14.0},
                "forearm.L": {"pitch": -8.0}, "forearm.R": {"pitch": -8.0},
                "hips": {"up": -0.02, "forward": -0.03}, "thigh.L": {"pitch": -6.0},
                "thigh.R": {"pitch": -4.0},
            }),
            (4, {
                "spine": {"pitch": -14.0}, "chest": {"pitch": -10.0}, "head": {"pitch": -16.0},
                "upperarm.L": {"pitch": -24.0}, "upperarm.R": {"pitch": -20.0},
                "forearm.L": {"pitch": -12.0}, "forearm.R": {"pitch": -12.0},
                "hips": {"up": -0.03, "forward": -0.05}, "thigh.L": {"pitch": -10.0},
                "thigh.R": {"pitch": -7.0},
            }),
            (12, {
                "spine": {"pitch": 0.0}, "chest": {"pitch": 0.0}, "head": {"pitch": 0.0},
                "upperarm.L": {"pitch": 0.0}, "upperarm.R": {"pitch": 0.0},
                "forearm.L": {"pitch": 0.0}, "forearm.R": {"pitch": 0.0},
                "hips": {"up": 0.0, "forward": 0.0}, "thigh.L": {"pitch": 0.0},
                "thigh.R": {"pitch": 0.0},
            }),
        ]),
        ("Death", [
            (0, {
                "spine": {"pitch": -10.0}, "head": {"pitch": -12.0}, "chest": {"pitch": -6.0},
                "upperarm.L": {"pitch": -18.0}, "upperarm.R": {"pitch": -16.0},
                "thigh.L": {"pitch": -6.0}, "thigh.R": {"pitch": -4.0}, "shin.L": {"pitch": -10.0},
                "shin.R": {"pitch": -8.0}, "hips": {"up": -0.02, "pitch": 0.0, "forward": 0.0},
                "forearm.L": {"pitch": -10.0}, "forearm.R": {"pitch": -10.0},
            }),
            (6, {
                "spine": {"pitch": -6.0}, "head": {"pitch": -6.0}, "chest": {"pitch": -2.0},
                "upperarm.L": {"pitch": -30.0, "roll": -10.0}, "upperarm.R": {"pitch": -26.0, "roll": 10.0},
                "thigh.L": {"pitch": -12.0}, "thigh.R": {"pitch": -10.0}, "shin.L": {"pitch": -22.0},
                "shin.R": {"pitch": -20.0}, "hips": {"up": -0.10, "pitch": 6.0, "forward": -0.05},
                "forearm.L": {"pitch": -18.0}, "forearm.R": {"pitch": -18.0},
            }),
            (16, {
                "spine": {"pitch": -14.0}, "head": {"pitch": -8.0}, "chest": {"pitch": -6.0},
                "upperarm.L": {"pitch": -40.0, "roll": -14.0}, "upperarm.R": {"pitch": -34.0, "roll": 12.0},
                "thigh.L": {"pitch": -48.0}, "thigh.R": {"pitch": -42.0}, "shin.L": {"pitch": -80.0},
                "shin.R": {"pitch": -76.0}, "hips": {"up": -0.40, "pitch": 16.0, "forward": -0.10},
                "forearm.L": {"pitch": -26.0}, "forearm.R": {"pitch": -26.0}, "foot.L": {"pitch": 20.0},
                "foot.R": {"pitch": 20.0},
            }),
            (30, {
                "spine": {"pitch": -6.0}, "head": {"pitch": -14.0}, "chest": {"pitch": -4.0},
                "upperarm.L": {"pitch": -52.0, "roll": -26.0}, "upperarm.R": {"pitch": -46.0, "roll": 22.0},
                "thigh.L": {"pitch": 12.0}, "thigh.R": {"pitch": 12.0}, "shin.L": {"pitch": -26.0},
                "shin.R": {"pitch": -26.0}, "hips": {"up": -0.78, "pitch": 76.0, "forward": -0.18},
                "forearm.L": {"pitch": -30.0}, "forearm.R": {"pitch": -28.0}, "foot.L": {"pitch": 12.0},
                "foot.R": {"pitch": 12.0},
            }),
            (45, {
                "spine": {"pitch": -5.0}, "head": {"pitch": -15.0}, "chest": {"pitch": -4.0},
                "upperarm.L": {"pitch": -52.0, "roll": -26.0}, "upperarm.R": {"pitch": -46.0, "roll": 22.0},
                "thigh.L": {"pitch": 12.0}, "thigh.R": {"pitch": 12.0}, "shin.L": {"pitch": -26.0},
                "shin.R": {"pitch": -26.0}, "hips": {"up": -0.80, "pitch": 78.0, "forward": -0.19},
                "forearm.L": {"pitch": -30.0}, "forearm.R": {"pitch": -28.0}, "foot.L": {"pitch": 12.0},
                "foot.R": {"pitch": 12.0},
            }),
        ]),
    ]
    return [(name, _with_stance(keys)) for name, keys in clips]


# ---------------------------------------------------------------------------
# Wolf skeleton and clips
# ---------------------------------------------------------------------------

WOLF_BONES = [
    ("hips", (0.0, 0.300, 0.575), (0.0, 0.050, 0.585), None),
    ("spine", (0.0, 0.050, 0.585), (0.0, -0.200, 0.595), "hips"),
    ("chest", (0.0, -0.200, 0.595), (0.0, -0.330, 0.635), "spine"),
    ("neck", (0.0, -0.330, 0.635), (0.0, -0.500, 0.685), "chest"),
    ("head", (0.0, -0.500, 0.685), (0.0, -0.730, 0.660), "neck"),
    ("tail", (0.0, 0.400, 0.600), (0.0, 0.620, 0.505), "hips"),
    ("tail.tip", (0.0, 0.620, 0.505), (0.0, 0.795, 0.355), "tail"),
    ("frontleg.L", (0.135, -0.225, 0.590), (0.150, -0.215, 0.415), "chest"),
    ("frontshin.L", (0.150, -0.215, 0.415), (0.145, -0.250, 0.150), "frontleg.L"),
    ("frontfoot.L", (0.145, -0.250, 0.150), (0.145, -0.340, 0.050), "frontshin.L"),
    ("frontleg.R", (-0.135, -0.225, 0.590), (-0.150, -0.215, 0.415), "chest"),
    ("frontshin.R", (-0.150, -0.215, 0.415), (-0.145, -0.250, 0.150), "frontleg.R"),
    ("frontfoot.R", (-0.145, -0.250, 0.150), (-0.145, -0.340, 0.050), "frontshin.R"),
    ("hindthigh.L", (0.150, 0.290, 0.570), (0.165, 0.240, 0.400), "hips"),
    ("hindshin.L", (0.165, 0.240, 0.400), (0.160, 0.350, 0.225), "hindthigh.L"),
    ("hindfoot.L", (0.160, 0.350, 0.225), (0.155, 0.190, 0.045), "hindshin.L"),
    ("hindthigh.R", (-0.150, 0.290, 0.570), (-0.165, 0.240, 0.400), "hips"),
    ("hindshin.R", (-0.165, 0.240, 0.400), (-0.160, 0.350, 0.225), "hindthigh.R"),
    ("hindfoot.R", (-0.160, 0.350, 0.225), (-0.155, 0.190, 0.045), "hindshin.R"),
]


def _wolf_walk_contact():
    return {
        "frontleg.L": {"pitch": 26.0}, "frontshin.L": {"pitch": -12.0}, "frontfoot.L": {"pitch": 8.0},
        "frontleg.R": {"pitch": -22.0}, "frontshin.R": {"pitch": -20.0}, "frontfoot.R": {"pitch": 12.0},
        "hindthigh.L": {"pitch": -16.0}, "hindshin.L": {"pitch": -22.0}, "hindfoot.L": {"pitch": 8.0},
        "hindthigh.R": {"pitch": 22.0}, "hindshin.R": {"pitch": -16.0}, "hindfoot.R": {"pitch": 4.0},
        "hips": {"up": -0.014, "yaw": 6.0}, "spine": {"pitch": 2.0}, "chest": {"yaw": -4.0},
        "neck": {"pitch": -3.0}, "head": {"pitch": 2.0}, "tail": {"yaw": 7.0, "pitch": 3.0},
        "tail.tip": {"yaw": 6.0},
    }


def _wolf_walk_pass():
    return {
        "frontleg.L": {"pitch": 6.0}, "frontshin.L": {"pitch": -32.0}, "frontfoot.L": {"pitch": -12.0},
        "frontleg.R": {"pitch": -4.0}, "frontshin.R": {"pitch": -8.0}, "frontfoot.R": {"pitch": 4.0},
        "hindthigh.L": {"pitch": 0.0}, "hindshin.L": {"pitch": -18.0}, "hindfoot.L": {"pitch": -4.0},
        "hindthigh.R": {"pitch": 2.0}, "hindshin.R": {"pitch": -12.0}, "hindfoot.R": {"pitch": 0.0},
        "hips": {"up": 0.010, "yaw": 0.0}, "spine": {"pitch": 2.0}, "chest": {"yaw": 0.0},
        "neck": {"pitch": -2.0}, "head": {"pitch": 1.0}, "tail": {"yaw": 0.0, "pitch": 3.0},
        "tail.tip": {"yaw": 0.0},
    }


def _wolf_run_gather():
    return {
        "frontleg.L": {"pitch": 12.0}, "frontshin.L": {"pitch": -58.0}, "frontfoot.L": {"pitch": -16.0},
        "frontleg.R": {"pitch": 10.0}, "frontshin.R": {"pitch": -54.0}, "frontfoot.R": {"pitch": -16.0},
        "hindthigh.L": {"pitch": 22.0}, "hindshin.L": {"pitch": -62.0}, "hindfoot.L": {"pitch": 10.0},
        "hindthigh.R": {"pitch": 20.0}, "hindshin.R": {"pitch": -58.0}, "hindfoot.R": {"pitch": 10.0},
        "hips": {"up": -0.040, "pitch": -4.0}, "spine": {"pitch": 11.0}, "chest": {"pitch": 3.0},
        "neck": {"pitch": -6.0}, "head": {"pitch": -2.0}, "tail": {"pitch": 10.0, "yaw": 0.0},
        "tail.tip": {"yaw": 0.0},
    }


def _wolf_run_extend():
    return {
        "frontleg.L": {"pitch": -34.0}, "frontshin.L": {"pitch": -22.0}, "frontfoot.L": {"pitch": 14.0},
        "frontleg.R": {"pitch": -30.0}, "frontshin.R": {"pitch": -18.0}, "frontfoot.R": {"pitch": 14.0},
        "hindthigh.L": {"pitch": -34.0}, "hindshin.L": {"pitch": -30.0}, "hindfoot.L": {"pitch": 6.0},
        "hindthigh.R": {"pitch": -30.0}, "hindshin.R": {"pitch": -26.0}, "hindfoot.R": {"pitch": 6.0},
        "hips": {"up": 0.048, "pitch": -2.0}, "spine": {"pitch": 4.0}, "chest": {"pitch": 1.0},
        "neck": {"pitch": -4.0}, "head": {"pitch": -2.0}, "tail": {"pitch": 4.0, "yaw": 0.0},
        "tail.tip": {"yaw": 0.0},
    }


def _wolf_clips():
    return [
        ("Idle", [
            (0, {
                "spine": {"pitch": 0.5}, "chest": {"pitch": 1.0}, "neck": {"pitch": 0.0},
                "head": {"pitch": 0.0, "yaw": 0.0}, "tail": {"yaw": 0.0, "pitch": 0.0},
                "tail.tip": {"yaw": 0.0}, "hips": {"up": 0.0},
            }),
            (20, {
                "spine": {"pitch": 2.0}, "chest": {"pitch": 2.0}, "neck": {"pitch": -3.0},
                "head": {"pitch": -3.0, "yaw": 7.0}, "tail": {"yaw": 9.0, "pitch": 4.0},
                "tail.tip": {"yaw": 8.0}, "hips": {"up": 0.006},
            }),
            (40, {
                "spine": {"pitch": 0.0}, "chest": {"pitch": 0.5}, "neck": {"pitch": 1.5},
                "head": {"pitch": 2.0, "yaw": -6.0}, "tail": {"yaw": -8.0, "pitch": -2.0},
                "tail.tip": {"yaw": -7.0}, "hips": {"up": -0.004},
            }),
            (60, {
                "spine": {"pitch": 0.5}, "chest": {"pitch": 1.0}, "neck": {"pitch": 0.0},
                "head": {"pitch": 0.0, "yaw": 0.0}, "tail": {"yaw": 0.0, "pitch": 0.0},
                "tail.tip": {"yaw": 0.0}, "hips": {"up": 0.0},
            }),
        ]),
        ("Walk", [
            (0, _wolf_walk_contact()),
            (6, _wolf_walk_pass()),
            (12, mirror_pose(_wolf_walk_contact())),
            (18, mirror_pose(_wolf_walk_pass())),
            (24, _wolf_walk_contact()),
        ]),
        ("Run", [
            (0, mirror_pose(_wolf_run_gather())),
            (4, mirror_pose(_wolf_run_extend())),
            (8, _wolf_run_gather()),
            (12, _wolf_run_extend()),
            (16, mirror_pose(_wolf_run_gather())),
        ]),
        ("Attack", [
            (0, {
                "spine": {"pitch": 0.0}, "neck": {"pitch": 0.0}, "head": {"pitch": 0.0},
                "hips": {"up": 0.0, "forward": 0.0, "pitch": 0.0}, "chest": {"pitch": 0.0},
                "frontleg.L": {"pitch": 0.0}, "frontleg.R": {"pitch": 0.0},
                "frontshin.L": {"pitch": 0.0}, "frontshin.R": {"pitch": 0.0},
                "hindthigh.L": {"pitch": 0.0}, "hindthigh.R": {"pitch": 0.0},
                "hindshin.L": {"pitch": 0.0}, "hindshin.R": {"pitch": 0.0},
                "tail": {"pitch": 0.0},
            }),
            (11, {
                "spine": {"pitch": -7.0}, "neck": {"pitch": -12.0}, "head": {"pitch": -8.0},
                "hips": {"up": -0.055, "forward": -0.04, "pitch": -7.0}, "chest": {"pitch": -3.0},
                "frontleg.L": {"pitch": -12.0}, "frontleg.R": {"pitch": -12.0},
                "frontshin.L": {"pitch": -26.0}, "frontshin.R": {"pitch": -26.0},
                "hindthigh.L": {"pitch": 16.0}, "hindthigh.R": {"pitch": 16.0},
                "hindshin.L": {"pitch": -34.0}, "hindshin.R": {"pitch": -34.0},
                "tail": {"pitch": 14.0},
            }),
            (15, {
                "spine": {"pitch": 10.0}, "neck": {"pitch": 12.0}, "head": {"pitch": 14.0},
                "hips": {"up": 0.015, "forward": 0.12, "pitch": 2.0}, "chest": {"pitch": 3.0},
                "frontleg.L": {"pitch": 16.0}, "frontleg.R": {"pitch": 16.0},
                "frontshin.L": {"pitch": -10.0}, "frontshin.R": {"pitch": -10.0},
                "hindthigh.L": {"pitch": -18.0}, "hindthigh.R": {"pitch": -18.0},
                "hindshin.L": {"pitch": -14.0}, "hindshin.R": {"pitch": -14.0},
                "tail": {"pitch": -4.0},
            }),
            (20, {
                "spine": {"pitch": 3.0}, "neck": {"pitch": 0.0}, "head": {"pitch": -4.0},
                "hips": {"up": -0.01, "forward": 0.02, "pitch": 0.0}, "chest": {"pitch": 0.0},
                "frontleg.L": {"pitch": 4.0}, "frontleg.R": {"pitch": 4.0},
                "frontshin.L": {"pitch": -6.0}, "frontshin.R": {"pitch": -6.0},
                "hindthigh.L": {"pitch": -4.0}, "hindthigh.R": {"pitch": -4.0},
                "hindshin.L": {"pitch": -6.0}, "hindshin.R": {"pitch": -6.0},
                "tail": {"pitch": 0.0},
            }),
            (30, {
                "spine": {"pitch": 0.0}, "neck": {"pitch": 0.0}, "head": {"pitch": 0.0},
                "hips": {"up": 0.0, "forward": 0.0, "pitch": 0.0}, "chest": {"pitch": 0.0},
                "frontleg.L": {"pitch": 0.0}, "frontleg.R": {"pitch": 0.0},
                "frontshin.L": {"pitch": 0.0}, "frontshin.R": {"pitch": 0.0},
                "hindthigh.L": {"pitch": 0.0}, "hindthigh.R": {"pitch": 0.0},
                "hindshin.L": {"pitch": 0.0}, "hindshin.R": {"pitch": 0.0},
                "tail": {"pitch": 0.0},
            }),
        ]),
        ("Hurt", [
            (0, {
                "spine": {"pitch": -8.0}, "neck": {"pitch": -10.0}, "head": {"pitch": -12.0},
                "hips": {"up": -0.025, "forward": -0.06}, "chest": {"pitch": -4.0},
                "frontleg.L": {"pitch": -10.0}, "frontleg.R": {"pitch": -10.0},
                "frontshin.L": {"pitch": -16.0}, "frontshin.R": {"pitch": -16.0},
                "hindthigh.L": {"pitch": 8.0}, "hindthigh.R": {"pitch": 8.0},
                "hindshin.L": {"pitch": -20.0}, "hindshin.R": {"pitch": -20.0},
                "tail": {"pitch": -6.0},
            }),
            (4, {
                "spine": {"pitch": -13.0}, "neck": {"pitch": -14.0}, "head": {"pitch": -18.0},
                "hips": {"up": -0.04, "forward": -0.09}, "chest": {"pitch": -7.0},
                "frontleg.L": {"pitch": -16.0}, "frontleg.R": {"pitch": -16.0},
                "frontshin.L": {"pitch": -24.0}, "frontshin.R": {"pitch": -24.0},
                "hindthigh.L": {"pitch": 12.0}, "hindthigh.R": {"pitch": 12.0},
                "hindshin.L": {"pitch": -28.0}, "hindshin.R": {"pitch": -28.0},
                "tail": {"pitch": -10.0},
            }),
            (12, {
                "spine": {"pitch": 0.0}, "neck": {"pitch": 0.0}, "head": {"pitch": 0.0},
                "hips": {"up": 0.0, "forward": 0.0}, "chest": {"pitch": 0.0},
                "frontleg.L": {"pitch": 0.0}, "frontleg.R": {"pitch": 0.0},
                "frontshin.L": {"pitch": 0.0}, "frontshin.R": {"pitch": 0.0},
                "hindthigh.L": {"pitch": 0.0}, "hindthigh.R": {"pitch": 0.0},
                "hindshin.L": {"pitch": 0.0}, "hindshin.R": {"pitch": 0.0},
                "tail": {"pitch": 0.0},
            }),
        ]),
        ("Death", [
            (0, {
                "spine": {"pitch": -6.0}, "neck": {"pitch": -8.0}, "head": {"pitch": -10.0},
                "hips": {"up": -0.02, "roll": 0.0}, "chest": {"pitch": -3.0},
                "frontleg.L": {"pitch": -8.0, "roll": 0.0}, "frontleg.R": {"pitch": -8.0, "roll": 0.0},
                "frontshin.L": {"pitch": -14.0}, "frontshin.R": {"pitch": -14.0},
                "hindthigh.L": {"pitch": 8.0, "roll": 0.0}, "hindthigh.R": {"pitch": 8.0, "roll": 0.0},
                "hindshin.L": {"pitch": -18.0}, "hindshin.R": {"pitch": -18.0},
                "tail": {"roll": 0.0, "pitch": -6.0},
            }),
            (7, {
                "spine": {"pitch": -3.0}, "neck": {"pitch": -6.0}, "head": {"pitch": -8.0},
                "hips": {"up": -0.10, "roll": 22.0}, "chest": {"pitch": -2.0},
                "frontleg.L": {"pitch": -14.0, "roll": -12.0}, "frontleg.R": {"pitch": -10.0, "roll": -8.0},
                "frontshin.L": {"pitch": -20.0}, "frontshin.R": {"pitch": -18.0},
                "hindthigh.L": {"pitch": 14.0, "roll": -8.0}, "hindthigh.R": {"pitch": 12.0, "roll": -6.0},
                "hindshin.L": {"pitch": -26.0}, "hindshin.R": {"pitch": -24.0},
                "tail": {"roll": 10.0, "pitch": -4.0},
            }),
            (18, {
                "spine": {"pitch": 5.0}, "neck": {"pitch": 6.0}, "head": {"pitch": 4.0},
                "hips": {"up": -0.32, "roll": 72.0}, "chest": {"pitch": 2.0},
                "frontleg.L": {"pitch": -20.0, "roll": -18.0}, "frontleg.R": {"pitch": -16.0, "roll": -14.0},
                "frontshin.L": {"pitch": -26.0}, "frontshin.R": {"pitch": -24.0},
                "hindthigh.L": {"pitch": 18.0, "roll": -12.0}, "hindthigh.R": {"pitch": 16.0, "roll": -10.0},
                "hindshin.L": {"pitch": -34.0}, "hindshin.R": {"pitch": -32.0},
                "tail": {"roll": 16.0, "pitch": -2.0},
            }),
            (36, {
                "spine": {"pitch": 4.0}, "neck": {"pitch": 4.0}, "head": {"pitch": 2.0},
                "hips": {"up": -0.36, "roll": 80.0}, "chest": {"pitch": 2.0},
                "frontleg.L": {"pitch": -22.0, "roll": -20.0}, "frontleg.R": {"pitch": -18.0, "roll": -16.0},
                "frontshin.L": {"pitch": -28.0}, "frontshin.R": {"pitch": -26.0},
                "hindthigh.L": {"pitch": 20.0, "roll": -14.0}, "hindthigh.R": {"pitch": 18.0, "roll": -12.0},
                "hindshin.L": {"pitch": -36.0}, "hindshin.R": {"pitch": -34.0},
                "tail": {"roll": 18.0, "pitch": -2.0},
            }),
        ]),
    ]


# ---------------------------------------------------------------------------
# Knight skeleton and clips
# ---------------------------------------------------------------------------

# The knight is a hand taller than the warrior and carries a longer blade, but
# the 21 bones keep the warrior's names so the same Godot code can drive both.
KNIGHT_BONES = [
    ("hips", (0.0, 0.0, 0.985), (0.0, 0.0, 1.175), None),
    ("spine", (0.0, 0.0, 1.175), (0.0, 0.0, 1.380), "hips"),
    ("chest", (0.0, 0.0, 1.380), (0.0, -0.010, 1.530), "spine"),
    ("neck", (0.0, -0.010, 1.530), (0.0, -0.020, 1.645), "chest"),
    ("head", (0.0, -0.020, 1.645), (0.0, -0.030, 1.870), "neck"),
    ("thigh.L", (0.118, 0.0, 1.005), (0.152, -0.050, 0.575), "hips"),
    ("shin.L", (0.152, -0.050, 0.575), (0.158, -0.072, 0.170), "thigh.L"),
    ("foot.L", (0.158, -0.072, 0.170), (0.164, -0.195, 0.062), "shin.L"),
    ("toe.L", (0.164, -0.195, 0.062), (0.166, -0.268, 0.044), "foot.L"),
    ("thigh.R", (-0.118, 0.0, 1.005), (-0.154, 0.020, 0.575), "hips"),
    ("shin.R", (-0.154, 0.020, 0.575), (-0.160, 0.042, 0.170), "thigh.R"),
    ("foot.R", (-0.160, 0.042, 0.170), (-0.166, -0.080, 0.062), "shin.R"),
    ("toe.R", (-0.166, -0.080, 0.062), (-0.168, -0.153, 0.044), "foot.R"),
    ("clavicle.L", (0.050, -0.005, 1.480), (0.315, 0.0, 1.500), "chest"),
    ("upperarm.L", (0.315, 0.0, 1.500), (0.432, -0.055, 1.290), "clavicle.L"),
    ("forearm.L", (0.432, -0.055, 1.290), (0.372, -0.152, 1.145), "upperarm.L"),
    ("hand.L", (0.372, -0.152, 1.145), (0.366, -0.215, 1.115), "forearm.L"),
    ("clavicle.R", (-0.050, -0.005, 1.480), (-0.315, 0.0, 1.500), "chest"),
    ("upperarm.R", (-0.315, 0.0, 1.500), (-0.430, -0.040, 1.285), "clavicle.R"),
    ("forearm.R", (-0.430, -0.040, 1.285), (-0.405, -0.140, 1.125), "upperarm.R"),
    ("hand.R", (-0.405, -0.140, 1.125), (-0.400, -0.205, 1.095), "forearm.R"),
]

# The grip sits in the right hand; the blade stands up and leans forward, the
# same resting pose contract the warrior's sword is verified against.
KNIGHT_SWORD_PIVOT_LOCATION = Vector((-0.395, -0.175, 1.090))
KNIGHT_SWORD_PIVOT_ROTATION = (math.radians(20.0), math.radians(-8.0), 0.0)


def _knight_clips():
    """Warrior locomotion with a slower, heavier two-handed-style cut.

    The six clip names and their lengths for Idle/Walk/Run/Hurt/Death are the
    warrior's, so both characters can be driven by the same state machine; only
    Attack differs (24 frames = 0.8 s instead of 18 frames = 0.6 s).
    """
    clips = dict(_warrior_clips())
    rest = {
        "upperarm.R": {"pitch": 0.0}, "forearm.R": {"pitch": 0.0},
        "upperarm.L": {"pitch": 0.0}, "forearm.L": {"pitch": 0.0},
        "chest": {"yaw": 0.0, "pitch": 0.0}, "spine": {"pitch": 0.0},
        "hips": {"yaw": 0.0, "pitch": 0.0, "forward": 0.0}, "head": {"pitch": 0.0},
        "thigh.L": {"pitch": 0.0}, "thigh.R": {"pitch": 0.0},
        "shin.L": {"pitch": 0.0}, "shin.R": {"pitch": 0.0},
        "clavicle.L": {"yaw": 0.0}, "clavicle.R": {"yaw": 0.0},
        "toe.L": {"pitch": 0.0}, "toe.R": {"pitch": 0.0},
    }
    clips["Attack"] = [
        (0, dict(rest)),
        (5, {
            "upperarm.R": {"pitch": -62.0, "roll": -18.0}, "forearm.R": {"pitch": -34.0},
            "upperarm.L": {"pitch": -16.0, "roll": 6.0}, "forearm.L": {"pitch": -30.0},
            "chest": {"yaw": -18.0, "pitch": -5.0}, "spine": {"pitch": -5.0},
            "hips": {"yaw": -8.0, "pitch": -1.0, "forward": -0.030}, "head": {"pitch": -4.0},
            "thigh.L": {"pitch": -6.0}, "thigh.R": {"pitch": 7.0},
            "shin.L": {"pitch": -4.0}, "shin.R": {"pitch": -8.0},
        }),
        (11, {
            "upperarm.R": {"pitch": -72.0, "roll": -23.0}, "forearm.R": {"pitch": -30.0},
            "upperarm.L": {"pitch": -18.0, "roll": 8.0}, "forearm.L": {"pitch": -34.0},
            "chest": {"yaw": -22.0, "pitch": -6.0}, "spine": {"pitch": -6.0},
            "hips": {"yaw": -10.0, "pitch": -2.0, "forward": -0.040}, "head": {"pitch": -5.0},
            "thigh.L": {"pitch": -8.0}, "thigh.R": {"pitch": 9.0},
            "shin.L": {"pitch": -4.0}, "shin.R": {"pitch": -10.0},
        }),
        (16, {
            "upperarm.R": {"pitch": 62.0, "roll": 16.0}, "forearm.R": {"pitch": 6.0},
            "upperarm.L": {"pitch": 10.0, "roll": -4.0}, "forearm.L": {"pitch": -8.0},
            "chest": {"yaw": 20.0, "pitch": 8.0}, "spine": {"pitch": 10.0},
            "hips": {"yaw": 10.0, "pitch": 2.0, "forward": 0.060}, "head": {"pitch": 5.0},
            "thigh.L": {"pitch": 10.0}, "thigh.R": {"pitch": -8.0},
            "shin.L": {"pitch": -6.0}, "shin.R": {"pitch": -14.0},
        }),
        (20, {
            "upperarm.R": {"pitch": 42.0, "roll": 12.0}, "forearm.R": {"pitch": -6.0},
            "upperarm.L": {"pitch": 6.0, "roll": 0.0}, "forearm.L": {"pitch": -10.0},
            "chest": {"yaw": 14.0, "pitch": 5.0}, "spine": {"pitch": 7.0},
            "hips": {"yaw": 7.0, "pitch": 1.0, "forward": 0.030}, "head": {"pitch": 3.0},
            "thigh.L": {"pitch": 7.0}, "thigh.R": {"pitch": -5.0},
            "shin.L": {"pitch": -5.0}, "shin.R": {"pitch": -10.0},
        }),
        (24, dict(rest)),
    ]
    order = ("Idle", "Walk", "Run", "Attack", "Hurt", "Death")
    return [(name, clips[name]) for name in order]


# ---------------------------------------------------------------------------
# Scene, export and save helpers
# ---------------------------------------------------------------------------

def new_collection(name):
    coll = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(coll)
    return coll


def new_root(name, coll, size=0.25):
    root = bpy.data.objects.new(name, None)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = size
    coll.objects.link(root)
    return root


def parent_identity(child, parent):
    child.parent = parent
    child.matrix_parent_inverse = Matrix.Identity(4)
    child.location = (0.0, 0.0, 0.0)
    child.rotation_euler = (0.0, 0.0, 0.0)
    child.scale = (1.0, 1.0, 1.0)


def export_asset(root, path, skinned=False):
    bpy.ops.object.select_all(action="DESELECT")
    objects = [root] + list(root.children_recursive)
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = root
    options = dict(
        filepath=str(path),
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_yup=True,
        export_texcoords=False,
        export_normals=True,
        export_tangents=False,
        export_materials="EXPORT",
        export_image_format="NONE",
        export_cameras=False,
        export_lights=False,
        export_animations=skinned,
        export_skins=skinned,
        export_morph=False,
        export_extras=False,
        export_attributes=False,
    )
    if skinned:
        # One glTF animation per Blender action, sampled every frame so the
        # playback in Godot is exactly the authored curve.
        options.update(
            export_animation_mode="NLA_TRACKS",
            export_frame_range=False,
            export_force_sampling=True,
            export_anim_single_armature=True,
            export_optimize_animation_size=False,
            export_bake_animation=False,
            export_reset_pose_bones=True,
        )
    supported = bpy.ops.export_scene.gltf.get_rna_type().properties.keys()
    bpy.ops.export_scene.gltf(**{k: v for k, v in options.items() if k in supported})
    bpy.ops.object.select_all(action="DESELECT")


def find_layer_collection(layer_coll, name):
    if layer_coll.collection.name == name:
        return layer_coll
    for child in layer_coll.children:
        found = find_layer_collection(child, name)
        if found is not None:
            return found
    return None


def aim_object(obj, target):
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def add_showcase(asset_colls):
    """Arrange collection instances in a row so the saved .blend opens tidily.

    The six source collections stay at the origin and are only excluded from
    the view layer; enable them in the Outliner to edit the actual geometry.
    """
    sc = bpy.data.collections.new("Showcase")
    bpy.context.scene.collection.children.link(sc)
    layout = [("Warrior", 0.0), ("Knight", 2.20), ("Wolf", 4.50), ("Campfire", 6.30),
              ("Rock", 8.00), ("Pine", 10.35)]
    for name, x in layout:
        inst = bpy.data.objects.new("View_" + name, None)
        inst.instance_type = "COLLECTION"
        inst.instance_collection = asset_colls[name]
        inst.location = (x, 0.0, 0.0)
        sc.objects.link(inst)

    ground_mat = bpy.data.materials.new("ShowcaseGround")
    ground_mat.use_nodes = True
    bsdf = ground_mat.node_tree.nodes.get("Principled BSDF")
    col = (*hex_to_linear("#39454B"), 1.0)
    bsdf.inputs["Base Color"].default_value = col
    bsdf.inputs["Roughness"].default_value = 0.95
    ground_mat.diffuse_color = col
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=18.0)
    ground_mesh = bpy.data.meshes.new("ShowcaseGroundMesh")
    bm.to_mesh(ground_mesh)
    bm.free()
    ground_mesh.materials.append(ground_mat)
    ground = bpy.data.objects.new("ShowcaseGround", ground_mesh)
    ground.location = (6.2, 0.0, -0.004)
    sc.objects.link(ground)

    cam_data = bpy.data.cameras.new("ShowcaseCamera")
    cam_data.lens = 48.0
    cam = bpy.data.objects.new("ShowcaseCamera", cam_data)
    cam.location = (6.2, -22.5, 5.6)
    sc.objects.link(cam)
    aim_object(cam, (6.2, 0.0, 2.60))
    bpy.context.scene.camera = cam

    sun_data = bpy.data.lights.new("ShowcaseSun", "SUN")
    sun_data.energy = 2.5
    sun = bpy.data.objects.new("ShowcaseSun", sun_data)
    sun.location = (4.0, -6.0, 9.0)
    aim_object(sun, (6.0, 0.0, 0.0))
    sc.objects.link(sun)

    area_data = bpy.data.lights.new("ShowcaseFill", "AREA")
    area_data.energy = 600.0
    area_data.size = 8.0
    area = bpy.data.objects.new("ShowcaseFill", area_data)
    area.location = (-4.0, -7.0, 6.0)
    aim_object(area, (6.0, 0.0, 2.0))
    sc.objects.link(area)

    layer_root = bpy.context.view_layer.layer_collection
    for name in asset_colls:
        lc = find_layer_collection(layer_root, name)
        if lc is not None:
            lc.exclude = True
    bpy.context.view_layer.update()
    return sc


def configure_scene():
    scene = bpy.context.scene
    scene.name = "NorthTractAssets"
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 900
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.fps = FPS
    scene.frame_start = 1
    scene.frame_end = 1
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.show_shadows = True
    scene.display.shading.show_cavity = True
    scene.display.shading.show_object_outline = True
    if scene.world is None:
        scene.world = bpy.data.worlds.new("World")
    scene.world.color = (0.018, 0.024, 0.028)


def write_readme_text():
    txt = bpy.data.texts.new("README_NORTH_TRACT")
    txt.use_fake_user = True
    txt.write(
        "NORTH TRACT - original low-poly asset source (Blender 5.3.1, metric, +Z up, front = -Y).\n"
        "Six editable collections at the origin: Warrior, Knight, Wolf, Pine, Rock, Campfire.\n"
        "Showcase contains instanced copies in a row and is what you see on opening.\n"
        "To edit: in the Outliner enable one source collection (and disable Showcase);\n"
        "the instance in Showcase updates automatically.\n"
        "Roots: Warrior (rigged), Knight (rigged), Wolf (rigged), Pine, Rock, Campfire.\n"
        "Warrior, Knight and Wolf carry an armature (WarriorSkeleton/KnightSkeleton/\n"
        "WolfSkeleton) with six actions each: Idle, Walk, Run, Attack, Hurt, Death.\n"
        "Warrior and Knight have 21 bones each (a toe and a clavicle per side); the\n"
        "Wolf has 19 (three segments per leg).\n"
        "Both swords are skinned to hand.R.\n"
        "GLB files are regenerated deterministically by build_assets.py next to this file;\n"
        "run: blender --background --factory-startup --python art-source/blender/build_assets.py\n"
        "The rig is skinned procedurally: every vertex belongs to the two closest bones of\n"
        "its part chain; the sword follows hand.R.\n"
        "Original project assets, MIT (see LICENSE in the repository root).\n"
    )


def main():
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    configure_scene()
    make_materials()

    asset_colls = {}
    exported = {}
    for coll_name, builder_fn in (
        ("Warrior", build_warrior),
        ("Knight", build_knight),
        ("Wolf", build_wolf),
        ("Pine", build_pine),
        ("Rock", build_rock),
        ("Campfire", build_campfire),
    ):
        coll = new_collection(coll_name)
        root, objects = builder_fn(coll)
        asset_colls[coll_name] = coll
        exported[coll_name] = (root, objects)
        export_asset(
            root,
            MODEL_DIR / (coll_name.lower() + ".glb"),
            skinned=coll_name in ("Warrior", "Knight", "Wolf"),
        )
        print("EXPORTED", coll_name, "objects=", [o.name for o in objects])

    # Turn the current world-space layout into the tidy .blend showcase.
    add_showcase(asset_colls)
    write_readme_text()
    bpy.context.scene.frame_start = 1
    bpy.context.scene.frame_end = 1
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH), check_existing=False)
    print("SAVED", BLEND_PATH)


if __name__ == "__main__":
    main()
