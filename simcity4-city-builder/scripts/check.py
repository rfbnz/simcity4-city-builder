"""python check.py save.sc4 [...]

Invariants the game itself respects. If anything prints FAIL, do not use the file.
Passing means the file is coherent, not that the game was tested with it."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sc4 import *
import highway_pieces

def check(f):
    S = Save(f)
    R = {}
    mem = collections.Counter()
    bad = 0
    cl = collections.Counter()
    for k in S.R:
        if k[1] != G or k[0] == T_CLASS_COUNTS:
            continue
        for r in recs(S[k]):
            bad += crc(r[8:]) != u('<I', r, 4)[0]
            mem[u('<I', r, 8)[0]] += 1
            cl[k[0]] += 1
    c = S[T_CLASS_COUNTS]
    _, n, t = u('<III', c, 0)
    R['crc'] = bad == 0
    R['unique pointers'] = max(mem.values()) == 1
    R['class counts'] = dict((u('<II', c, 12 + 8 * i) for i in range(n))) == dict(cl) and t == sum(cl.values())
    d = S[K_DIR]
    R['DIR sizes'] = all((len(S[u('<3I', d, i)]) == u('<I', d, i + 12)[0] for i in range(0, len(d), 16)))
    I = collections.defaultdict(set)
    for x, col in enumerate(read_index(S[T_INDEX])):
        for z, q in enumerate(col):
            for a in q:
                I[a].add((x, z))
    R['index has no orphans'] = all((a[0] in mem for a in I))
    R['index covers everything'] = all((I[u('<I', r, 8)[0], t] == {(x, z) for x in range(r[24], r[26] + 1) for z in range(r[25], r[27] + 1)} for t in (T_FLORA, T_NET, T_TEXTURE) for r in recs(S[t])))
    H = S.heights()
    mx = 0
    for r in recs(S[T_NET]):
        if len(r) in (231, 236):
            for i in range(4):
                x, y, z = u('<3f', r, 61 + 24 * i)
                mx = max(mx, abs(H[int(z / 16), int(x / 16)] - y))
    R['networks on the ground'] = mx < 0.02
    L, _ = read_networks(S)
    P = {(u('<I', r, 8)[0], t) for t in (T_NET, T_NET3D, T_SUBWAY) for r in recs(S[t])}
    I2 = {(a[1], a[2]) for a in L}
    # elevated networks have a few pieces with no entry
    R['network index'] = I2 <= P | {a for a in I2 if a[1] == 0xCA15ED6B} and len(P - I2) <= 8
    Z = zone_grid(S)
    g = S[T_ZONE_COUNTS]
    R['zone counts'] = all((int((Z == i).sum()) == u('<I', g, 22 + 4 * i)[0] for i in range(16)))
    R['lots match zones'] = all(((Z[r[20]:r[22] + 1, r[19]:r[21] + 1] == r[42]).all() for r in recs(S[T_LOT])))
    q = [r[-1] for r in recs(S[T_LOT]) if r[40] == 1]
    R['lot lottery numbers'] = len(q) < 50 or max(collections.Counter(q).values()) < len(q) * 0.2
    import unlock
    q = unlock.locked_cells(S)
    R['zones unlocked'] = q[1] == 0 and q[2] == 0
    n = len(Z)
    # only cities without buildings yet
    if n in (64, 128, 256) and (not S[0xA9BD882D]) and Z.any():
        p = np.pad(Z > 0, 2)
        v = np.max([p[a:a + n, b:b + n] for a in range(5) for b in range(5)], 0)
        k = 674 + n * n * 2 + n * n // 8
        # the game drops a few under rails and highways
        R['power reach'] = bool(np.unpackbits(np.frombuffer(S[T_POWER][k:k + n * n // 8], 'u1'), bitorder='little').reshape(n, n)[v].mean() > 0.99)
    # networks per tile, for links and lot frontage
    V = {}
    for t in (T_NET, T_NET3D):
        for r in recs(S[t]):
            c = highway_pieces.centre(r) if t == T_NET3D else next((c for c in (49, 69) if u('<f', r, c)[0] % 16 == 8 == u('<f', r, c + 8)[0] % 16 and 0 < u('<f', r, c)[0] < 4096), None)
            if c is None:
                continue
            q = c - 49
            x, z = (int(u('<f', r, c)[0] // 16), int(u('<f', r, c + 8)[0] // 16))
            for ty, e in [(r[170 + q], r[171 + q:175 + q])] + [(r[175 + q + 5 * i], r[176 + q + 5 * i:180 + q + 5 * i]) for i in range(r[169 + q])]:
                V.setdefault((x, z), {})[ty] = e
    D = ((-1, 0), (0, -1), (1, 0), (0, 1))
    so = 0
    for (x, z), d in V.items():
        for ty, e in d.items():
            if ty in (0, 2, 3, 6):
                for i, (a, b) in enumerate(D):
                    w = V.get((x + a, z + b), {}).get(ty) or V.get((x + a, z + b), {}).get(3 if ty == 0 else 0 if ty == 3 else ty)
                    if e[i] and 0 <= x + a < n and (0 <= z + b < n) and (not (w and w[(i + 2) % 4])):
                        so += 1
                        print('     loose', (x, z), ty, tuple(e), w and tuple(w)) if so < 6 else 0
    R['networks linked on both sides'] = so == 0
    if not S[0xA9BD882D]:        # only cities without buildings: played cities have bridges
        R['networks on dry land'] = all(H[z:z + 2, x:x + 2].min() >= 250 for x, z in V if 0 <= x < n and 0 <= z < n)
    bad = 0
    for r in recs(S[T_LOT]):
        if r[42] in (1, 2, 3, 4, 5, 6) and r[41] == 0:
            x0, z0, x1, z1 = r[19:23]
            o = r[39]
            f = {0: [(x, z0 - 1) for x in range(x0, x1 + 1)], 1: [(x1 + 1, z) for z in range(z0, z1 + 1)], 2: [(x, z1 + 1) for x in range(x0, x1 + 1)], 3: [(x0 - 1, z) for z in range(z0, z1 + 1)]}[o]
            bad += not any((set(V.get(k, {})) & {0, 3, 6} for k in f))
    R['lots face a road'] = bad == 0
    return R
if __name__ == '__main__':
    e = 0
    for f in sys.argv[1:]:
        print(os.path.basename(f))
        for k, v in check(f).items():
            print('   ', 'ok  ' if v else 'FAIL', k)
            e += not v
    sys.exit(bool(e))
