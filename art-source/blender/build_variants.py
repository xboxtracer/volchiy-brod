"""Bake deterministic alternate pine and rock silhouettes from original geometry."""
from pathlib import Path
import random
import sys

import bpy
from mathutils import Vector

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
import build_assets as art

out = art.MODEL_DIR.parent / 'high'
out.mkdir(exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
art.make_materials()


def export(name, build):
    collection = bpy.context.scene.collection
    root = art.new_root(name, collection)
    builder = art.Builder()
    build(builder)
    art.parent_identity(builder.to_object(name+'Body', collection), root)
    art.export_asset(root, out/(name+'.glb'))


for variant in range(1, 3):
    export('pine_variant%d' % variant,
           lambda b, v=variant: art.build_pine_geometry(b, v))

for variant, seed in enumerate((211, 307), 1):
    def rock(builder, s=seed):
        rng = random.Random(s)
        art._add_rock(builder, s, (0, 0, .51), (.71*rng.uniform(.9, 1.1),
                     .61*rng.uniform(.9, 1.1), .61*rng.uniform(.92, 1.08)),
                     subdiv=3, noise=.17, moss=.30)
        art._add_rock(builder, s+1, (.51, -.29, .10), (.18, .17, .14), subdiv=2, noise=.19)
        art._add_rock(builder, s+2, (-.55, .22, .08), (.16, .18, .12), subdiv=2, noise=.18)
    export('rock_variant%d' % variant, rock)
