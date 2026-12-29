"""Regional terrain: one heightmap cut into every EMPTY save of a region, thumbnails included.

python terrain.py heights.npy input_folder output_folder
heights.npy: (64*rows+1, 64*cols+1) in metres, axis 0 = z (south), axis 1 = x (east). Water < 250; default ground 270."""
import sys, io, os, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from sc4 import *
from PIL import Image
AX, AY, BX, BY, HV = (1.4115, 0.2924, -0.5847, 0.706, 0.0827)
WS = np.array([[104, 97, 97], [109, 109, 114], [90, 91, 90], [126, 124, 126], [108, 99, 102], [115, 104, 107], [111, 101, 103], [115, 102, 100], [112, 104, 104], [112, 102, 108], [109, 102, 107], [106, 111, 111], [101, 104, 105], [99, 102, 102], [95, 98, 98], [92, 95, 95], [88, 92, 92], [85, 88, 88], [82, 84, 84], [78, 80, 81], [74, 76, 76], [71, 74, 73]], float)
WE = np.array([[49, 49, 50]] * 5 + [[54, 49, 51]] * 3 + [[49, 51, 51], [47, 49, 49], [45, 47, 47], [43, 45, 45], [41, 43, 43], [39, 41, 41], [38, 39, 39], [36, 37, 37], [34, 35, 35], [32, 33, 33], [30, 31, 31], [28, 29, 29], [26, 27, 27], [24, 25, 25]], float)
# distance to the border (tiles) -> outline mask colour
TB = (np.array([0, 0.6, 1.2, 1.8, 2.4]), np.array([[255, 255, 255], [255, 255, 255], [60, 255, 255], [0, 170, 255], [0, 0, 255]], float))

def render(H, seed=0):
    n = H.shape[0] - 1
    SS = 3
    st = 0.125 if n == 256 else 0.1
    g = np.arange(st / 2, n, st)
    z, x = np.meshgrid(g, g, indexing='ij')
    i = x.astype(int)
    j = z.astype(int)
    a = x - i
    c = z - j
    h = H[j, i] * (1 - a) * (1 - c) + H[j, i + 1] * a * (1 - c) + H[j + 1, i] * (1 - a) * c + H[j + 1, i + 1] * a * c
    gz, gx = np.gradient(H)
    sx = gx[j, i]
    sz = gz[j, i]
    wet = h < 250
    s = np.maximum(h, 250.0)
    X0 = -BX * n
    px = AX * x + BX * z + X0
    gy = AY * x + BY * z
    py = gy - s * HV
    y0 = py.min()
    W = int(258 * n / 128) - (2 if n == 256 else -1 if n == 64 else 0)
    bot = (AY + BY) * n - y0
    Hh = int(np.floor(bot)) + 2
    rng = np.random.default_rng(seed)
    k = n * 2 + 2
    nz = rng.normal(0, 1, (k, k))[(z * 2).astype(int), (x * 2).astype(int)]
    sh = np.clip(1 + (-sx * 0.022 - sz * 0.03), 0.45, 1.45)[..., None]
    col = np.array([73.0, 84, 50]) * (1 + 0.05 * nz[..., None])
    r = np.clip((np.hypot(sx, sz) - 14) / 14, 0, 1) * 0.8
    r = np.maximum(r, np.clip((s - 390) / 90, 0, 0.85))[..., None]
    col = col * (1 - r) + np.array([118, 104, 80]) * r
    b = np.clip((254.4 - h) / 2.2, 0, 1)[..., None]
    col = (col * (1 - b) + np.array([203, 186, 152]) * b) * sh
    w = np.clip((250 - h) / 1.5, 0, 1)[..., None]
    col = col * (1 - w) + np.array([73, 90, 143]) * w
    e = np.minimum.reduce([x, z, n - x, n - z])
    mc = np.stack([np.interp(e, TB[0], TB[1][:, q], right=TB[1][-1, q]) for q in range(3)], -1)
    A = np.zeros((Hh * SS, W * SS, 3), 'f4')
    M = np.zeros_like(A)
    O = np.zeros(A.shape[:2], bool)

    def put(X, Y, C, K):
        u = np.clip((X * SS).astype(int), 0, W * SS - 1)
        v = np.clip((Y * SS).astype(int), 0, Hh * SS - 1)
        A[v, u] = C
        M[v, u] = K
        O[v, u] = 1
    o = np.argsort(gy.ravel(), kind='stable')
    put(px.ravel()[o], (py - y0).ravel()[o], col.reshape(-1, 3)[o], mc.reshape(-1, 3)[o])
    t = np.arange(0, n, 0.1)
    q = np.minimum(t.astype(int), n - 1)
    f = t - q
    for edge, WC, P in ((H[n], WS, lambda t: (AX * t + BX * n + X0, AY * t + BY * n)), (H[:, n], WE, lambda t: (AX * n + BX * t + X0, AY * n + BY * t))):
        hh = np.maximum(edge[q] * (1 - f) + edge[q + 1] * f, 250.0)
        X, Y = P(t)
        L = hh * HV
        for d in np.arange(0, L.max() + 0.9, 0.25):
            m = d < L + 0.6
            cc = np.stack([np.interp(np.minimum(d / L[m], 1) * 22 - 0.5, np.arange(22), WC[:, k_]) for k_ in range(3)], -1)
            cc = np.where((d > L[m] - 0.4)[:, None], cc * 0.3, cc)
            put(X[m], Y[m] - hh[m] * HV - y0 + d, cc, np.array([0, 0, 255.0]))

    def ds(Z):
        return Z.reshape(Hh, SS, W, SS, -1).sum((1, 3))
    cnt = ds(O[..., None].astype('f4'))
    al = cnt[..., 0] >= 4
    R = ds(A * O[..., None]) / np.maximum(cnt, 1)
    K = ds(M * O[..., None]) / np.maximum(cnt, 1)
    im = np.zeros((Hh, W, 4), 'u1')
    im[..., :3] = np.clip(R, 0, 255) * al[..., None]
    im[..., 3] = al * 255
    mk = np.zeros((Hh, W, 4), 'u1')
    mk[..., :3] = np.clip(K, 0, 255) * al[..., None]
    return (im, mk)

def png(a):
    o = io.BytesIO()
    Image.fromarray(a).save(o, 'PNG')
    return o.getvalue()

def apply(HG, source, output):
    os.makedirs(output, exist_ok=True)
    used = {}
    for f in sorted(glob.glob(os.path.join(source, '*.sc4'))):
        S = Save(f)
        x, z, s, _ = S.position()
        h = HG[z * 64:z * 64 + s * 64 + 1, x * 64:x * 64 + s * 64 + 1]
        if h.shape != (s * 64 + 1,) * 2:
            raise ValueError('heightmap smaller than the region: ' + f)
        if S[T_FLORA] or S[T_LOT] or S[T_NET]:
            print('skipped (not empty):', f)
            continue
        if (x, z) in used:
            raise ValueError('two saves on the same tile: %s and %s' % (used[x, z], f))
        used[x, z] = f
        S.set_heights(h)
        im, mk = render(np.asarray(h, float), len(used))
        i4 = im.copy()
        i4[..., 3] = 0
        for i, a in ((0, im), (4, i4), (2, mk), (6, mk)):
            S[0x8A2482B9, 0x4A2482BB, i] = png(a)
        S.write(os.path.join(output, os.path.basename(f)))
    return len(used)
if __name__ == '__main__':
    print(apply(np.load(sys.argv[1]), *sys.argv[2:4]), 'tiles')
