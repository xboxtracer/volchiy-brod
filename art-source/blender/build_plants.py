"""Small opaque silhouettes for High MultiMeshes; Z up, rooted at zero."""
from math import cos, sin, tau
from pathlib import Path
from random import Random
import sys

import bpy
from mathutils import Vector

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
import build_assets as art

rng = Random(412)
up = Vector((0, 0, 1))
out = art.MODEL_DIR.parent / 'high'
out.mkdir(exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
art.make_materials()


def blade(b, p, q, tip, side):
    b.add([p-side, p+side, q-side*.65, q+side*.65, tip],
          [(0, 1, 3, 2), (2, 3, 4)], 'NeedleMid')


def tuft(b, d, s):
    p = d*rng.uniform(.01, .16) - up*.016
    h = rng.uniform(.12, .38)
    q = p + up*h*.63 + d*.04
    blade(b, p, q, p + up*h + d*rng.uniform(.08, .2), s*rng.uniform(.009, .019))


def frond(b, d, s):
    reach = rng.uniform(.35, .66)
    height = .8 - reach*.7

    def stem(t):
        return d*(reach*t**1.25) + up*(height*(1.4*t-.63*t*t*t)-.018)

    for i in range(10):
        t = i/10
        a, c = stem(t), stem(t+.1)
        b.add([a-s*.006, a+s*.006, c+s*.006, c-s*.006], [(0, 1, 2, 3)], 'NeedleMid')
        if i < 2:
            continue
        for sign in [-1, 1]:
            w = .105*(1-t*t)*sign
            tip = c + s*w + up*.022
            b.add([a, c, tip, a.lerp(tip, .65)-d*.024], [(0, 1, 2, 3)], 'NeedleMid')


for name, count, generate in [('grass', 12, tuft), ('fern', 8, frond)]:
    b = art.Builder()
    for k in range(count):
        angle = tau*(k+rng.random()*.7)/count
        generate(b, Vector((cos(angle), sin(angle), 0)), Vector((-sin(angle), cos(angle), 0)))
    obj = b.to_object(name, bpy.context.scene.collection)
    art.export_asset(obj, out / (name+'.glb'))
