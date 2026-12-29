"""python river.py input_folder output_folder half_width x,z x,z x,z ...

Carves one continuous river through the EMPTY saves of a region. Points are global tiles (x east, z south) along the
course; use a point outside the map to make the river leave through a border. Cities that are not empty are never
changed, and the river fades out before reaching them. Water level is 250 m."""
import glob
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy import ndimage as nd
from scipy.interpolate import splev, splprep
from sc4 import *


def load_region(folder):
    """({path: (x, z, size, is_empty)} in tiles, one heightmap for the whole region)."""
    tiles = {}
    parts = []
    for f in sorted(glob.glob(os.path.join(folder, '*.sc4'))):
        S = Save(f)
        x, z, t, _ = S.position()
        tiles[f] = (x * 64, z * 64, t * 64, not (S[T_NET] or S[T_LOT] or S[T_FLORA]))
        parts.append((x * 64, z * 64, S.heights()))
    if not parts:
        raise ValueError('no .sc4 files in ' + folder)
    H = np.full((max(z + len(h) for _, z, h in parts), max(x + len(h) for x, _, h in parts)), 270.0)
    for x, z, h in parts:
        H[z:z + len(h), x:x + len(h)] = h
    return tiles, H


def carve(H, course, half_width=6, bank=8, bed=241.0):
    """Lower the terrain along a smooth curve through `course` [(x, z), ...]. Never raises ground."""
    p = np.array(course, float)
    if len(p) < 2:
        raise ValueError('the course needs at least two points')
    curve, _ = splprep(p.T, s=0, k=min(3, len(p) - 1))
    length = np.hypot(*np.diff(p, axis=0).T).sum()
    x, z = splev(np.linspace(0, 1, 10 * int(length) + 10), curve)
    pad = 40
    line = np.zeros((H.shape[0] + 2 * pad, H.shape[1] + 2 * pad), bool)
    i, j = np.round(z).astype(int) + pad, np.round(x).astype(int) + pad
    ok = (i >= 0) & (j >= 0) & (i < line.shape[0]) & (j < line.shape[1])
    line[i[ok], j[ok]] = True
    d = nd.distance_transform_edt(~line)[pad:-pad, pad:-pad]
    profile = np.where(d < half_width, bed + 9 * (d / half_width) ** 2, 250 + 0.9 * (d - half_width))
    fade = np.clip((half_width + bank + 6 - d) / 6, 0, 1)
    return H * (1 - fade) + np.minimum(H, profile) * fade


if __name__ == '__main__':
    import terrain
    source, target, half = sys.argv[1], sys.argv[2], float(sys.argv[3])
    course = [tuple(map(float, a.split(','))) for a in sys.argv[4:]]
    tiles, H = load_region(source)
    N = carve(H, course, half)
    keep = np.zeros(H.shape, bool)
    for x, z, n, empty in tiles.values():
        if not empty:
            keep[z:z + n + 1, x:x + n + 1] = True
    if keep.any():
        w = np.clip(nd.distance_transform_edt(~keep) / 8, 0, 1)
        N = H + (N - H) * w
    print(terrain.apply(N, source, target), 'tiles written')
