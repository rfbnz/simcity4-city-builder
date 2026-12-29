"""Elevated highway in any direction: pieces recorded by the game (assets/highway.json.gz), rotated and moved.

Rotation rule (checked against W-E / N-S pairs written by the game): 90 degrees clockwise = rotation+1
(mirrored piece, bit 0x80: rotation-1), links [i] = old[i-1]."""
import sys, os, gzip, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sc4 import *
ASSET = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets', 'highway.json.gz')
_c = {6: (1.0, 1.0), 4: (1.0, 0.0), 2: (0.0, 1.0), 0: (0.0, 0.0)}
UV = {0: (0, 2, 6, 4), 1: (2, 6, 4, 0), 2: (6, 4, 0, 2), 3: (4, 0, 2, 6), 128: (4, 6, 2, 0), 129: (0, 4, 6, 2), 130: (2, 0, 4, 6), 131: (6, 2, 0, 4)}

def centre(a):
    for o in range(56, len(a) - 130):
        f = u('<3f', a, o)
        g = u('<3f', a, o + 12)
        if (f[0] - 8) % 16 == 0 == (f[2] - 8) % 16 and 0 < f[0] < 4096 and (0 < f[2] < 4096) and (200 < f[1] < 600) and (abs(g[0] - f[0]) == 8 == abs(g[2] - f[2])):
            return o

def rotate(a, k, x, z, y, mem, ys=None):
    """Record `a` rotated k clockwise quarter turns and placed on tile (x, z) at height y (ys = heights of vertices NW, SW, SE, NE)."""
    o = centre(a)
    q = o - 49
    r = bytearray(a)
    k %= 4
    f = u('<3f', a, o)
    X, Z = (f[0] - 8, f[2] - 8)
    r[8:12] = p4(mem)
    i = next((i for i in range(20, 30) if a[i:i + 4] == bytes([64 + int(X // 64), 64 + int(Z // 64)]) * 2))
    r[i:i + 4] = bytes([64 + x // 4, 64 + z // 4]) * 2
    struct.pack_into('<3f', r, o, x * 16 + 8, y, z * 16 + 8)
    rot = a[166 + q]
    rot = 0x80 | (rot - k) % 4 if rot & 0x80 else (rot + k) % 4
    r[166 + q] = rot
    for n, (dx, dz) in enumerate(((0, 0), (0, 1), (1, 1), (1, 0))):
        struct.pack_into('<5f', r, o + 12 + 24 * n, (x + dx) * 16, ys[n] if ys else y, (z + dz) * 16, *_c[UV[rot][n]])
    n = a[169 + q]
    g = lambda e: bytes((e[(j - k) % 4] for j in range(4)))
    r[171 + q:175 + q] = g(a[171 + q:175 + q])
    for j in range(n):
        p = 176 + q + 5 * j
        r[p:p + 4] = g(a[p:p + 4])
    c = 179 + q + 5 * n
    b = u('<6f', a, c)
    v = [(b[0] - X - 8, b[4] - Z - 8), (b[1] - X - 8, b[5] - Z - 8)]
    for _ in range(k):
        v = [(-dz, dx) for dx, dz in v]
    xs = sorted((t[0] for t in v))
    zs = sorted((t[1] for t in v))
    struct.pack_into('<6f', r, c, x * 16 + 8 + xs[0], x * 16 + 8 + xs[1], b[2] - f[1] + y, b[3] - f[1] + y, z * 16 + 8 + zs[0], z * 16 + 8 + zs[1])
    j = a.find(bytes.fromhex('be85252a'), c)
    # pillar: (x, y, z) offset inside the tile
    if j > 0:
        vx, vy, vz = u('<3f', a, j + 8)
        for _ in range(k):
            vx, vz = (-vz, vx)
        struct.pack_into('<3f', r, j + 8, vx + 0.0, vy, vz + 0.0)
    return seal(r)

def load_pieces():
    return {k: [(dx, dz, bytes.fromhex(h)) for dx, dz, h in v] for k, v in json.load(gzip.open(ASSET, 'rt')).items()}
