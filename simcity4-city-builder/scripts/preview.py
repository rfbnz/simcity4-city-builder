"""python preview.py save.sc4 output.png

Draws terrain, zones, networks and trees read back from the save."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sc4 import *
from PIL import Image, ImageDraw

def draw_map(f, output):
    S = Save(f)
    H = S.heights()
    n = len(H) - 1
    E = max(4, 1408 // n)
    h = np.asarray(Image.fromarray(H.astype('f4')).resize(((n + 1) * E,) * 2, 3))
    gy, gx = np.gradient(h)
    sh = np.clip(1 - (gx + gy) * 0.3, 0.5, 1.25)[..., None]
    a = np.where(h[..., None] < 250, (95, 155, 195), np.where(h[..., None] < 253.5, (222, 205, 155), (140, 168, 96))) * sh
    im = Image.fromarray(np.clip(a, 0, 255).astype('u1')).crop((0, 0, n * E, n * E))
    d = ImageDraw.Draw(im)
    Z = zone_grid(S)
    C = {1: (170, 225, 150), 2: (130, 205, 130), 3: (40, 135, 65), 4: (170, 195, 245), 5: (120, 160, 235), 6: (35, 80, 200), 7: (235, 215, 120), 8: (255, 178, 51), 9: (206, 144, 31)}
    for r in recs(S[T_LOT]):
        x0, z0, x1, z1 = r[19:23]
        d.rectangle([x0 * E, z0 * E, x1 * E + E - 1, z1 * E + E - 1], fill=C.get(int(Z[z0, x0]), (190, 190, 190)), outline=(235, 245, 235))
    for r in recs(S[T_FLORA]):
        x, _, z = u('<3f', r, 52)
        x *= E / 16
        z *= E / 16
        q = E * 0.27
        d.ellipse([x - q, z - q, x + q, z + q], fill=(28, 78, 38))
    CV = {0: (85, 85, 85), 1: (130, 60, 25), 3: (165, 165, 165), 6: (15, 15, 15)}
    for r in recs(S[T_NET]):
        p = next((p for p in range(0, 60) if len(r) > 185 + p and u('<f', r, 49 + p)[0] % 16 == 8 and (u('<f', r, 57 + p)[0] % 16 == 8) and (0 < u('<f', r, 49 + p)[0] < 4096) and (0 < u('<f', r, 57 + p)[0] < 4096)), None)
        if p is None:
            continue
        X, _, Zz = u('<3f', r, 49 + p)
        X = int(X // 16)
        Zz = int(Zz // 16)
        d.rectangle([X * E, Zz * E, X * E + E - 1, Zz * E + E - 1], fill=(206, 206, 196))
        cx, cz = (X * E + E / 2, Zz * E + E / 2)
        for ty, e in [(r[170 + p], r[171 + p:175 + p])] + [(r[175 + p + 5 * i], r[176 + p + 5 * i:180 + p + 5 * i]) for i in range(min(r[169 + p], 2))]:
            w = {3: 0.24, 0: 0.35, 6: 0.5}.get(ty, 0.2) * E
            for q, (a, b) in zip(e, ((-1, 0), (0, -1), (1, 0), (0, 1))):
                if q:
                    d.rectangle([min(cx, cx + a * E / 2) - (w if b else 0), min(cz, cz + b * E / 2) - (w if a else 0), max(cx, cx + a * E / 2) + (w if b else 0), max(cz, cz + b * E / 2) + (w if a else 0)], fill=CV.get(ty, (180, 60, 180)))
    for t, _, ty, _, _ in read_networks(S)[0]:
        if ty == T_NET3D:
            x, z = (t % n, t // n)
            d.rectangle([x * E, z * E, x * E + E - 1, z * E + E - 1], fill=(232, 137, 28))
    im.save(output)
if __name__ == '__main__':
    draw_map(*sys.argv[1:3])
