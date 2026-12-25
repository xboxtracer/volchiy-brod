"""Tileable scalar detail and slopes, packed as RGB. Uses Blender's bundled NumPy."""
from pathlib import Path
import bpy
import numpy as np

OUT = Path(__file__).resolve().parents[2] / 'godot/assets/high'
OUT.mkdir(parents=True, exist_ok=True)
N = 512
rng = np.random.default_rng(1337)
y, x = np.mgrid[:N, :N] / N


def noise(n):
    # Periodic value noise, including across both image seams.
    grid = rng.uniform(-1, 1, (n, n))
    i, j = (x*n).astype(int), (y*n).astype(int)
    u, v = x*n-i, y*n-j
    u, v = u*u*(3-2*u), v*v*(3-2*v)
    a = grid[j, i]*(1-u) + grid[j, (i+1)%n]*u
    b = grid[(j+1)%n, i]*(1-u) + grid[(j+1)%n, (i+1)%n]*u
    return a*(1-v) + b*v


def bake(name, gravel):
    grain = noise(128)*.35 + noise(256)*.22 + noise(512)*.12
    broad = noise(4)*.35 + noise(12)*.35 + noise(32)*.24
    detail = np.zeros_like(x)
    for _ in range(1300 if gravel else 3600):
        cx, cy = rng.integers(N, size=2)
        a = rng.uniform(0, np.pi)
        length = rng.uniform(2, 10 if gravel else 15)
        width = length*rng.uniform(.48, .95) if gravel else rng.uniform(.6, 1.8)
        r = int(length)+1
        dy, dx = np.mgrid[-r:r+1, -r:r+1]
        u = (dx*np.cos(a)+dy*np.sin(a))/length
        v = (dy*np.cos(a)-dx*np.sin(a))/width
        height = np.maximum(0, 1-u*u-v*v)**.55
        idx = ((cy+dy)%N, (cx+dx)%N)
        detail[idx] = np.maximum(detail[idx], height*rng.uniform(.25, 1))
    h = broad + grain*.55 + detail*(1.5 if gravel else .55)
    gx, gy = [(np.roll(h, 1, axis)-np.roll(h, -1, axis))*.42 for axis in (1, 0)]
    value = .45 + broad*.34 + grain*.33 + detail*.4
    rgba = np.stack([value, .5+gx, .5+gy, np.ones_like(x)], axis=-1)
    image = bpy.data.images.new(name, N, N, alpha=False)
    image.colorspace_settings.name = 'Non-Color'
    image.pixels.foreach_set(np.clip(rgba[::-1], 0, 1).astype('f').ravel())
    image.filepath_raw = str(OUT / (name+'.png'))
    image.file_format = 'PNG'
    image.save()


bake('gravel', True)
bake('moss', False)
