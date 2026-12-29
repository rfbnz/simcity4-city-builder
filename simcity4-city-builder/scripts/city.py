"""Generates small (64), medium (128) and large (256) cities on top of an EMPTY save. See example_*.py.

Coordinates are tiles: x grows east, z grows south. Directions: 0=W 1=N 2=E 3=S.
Call order: terrain, highway / cloverleaf / tee / diamond, avenue, rail, rail_junction, road, street, reserve,
finish_networks, fill_lots / zone_industry, trees, write. Each network only sees the ones drawn before it."""
import gzip, json, os, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy import ndimage as nd
from sc4 import *
import highway_pieces
from unlock import unlock_zones
DX = ((-1, 0), (0, -1), (1, 0), (0, 1))
NET_ID = {'R': 0, 'S': 3, 'A': 6, 'F': 1}
_M = json.load(gzip.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets', 'pieces.json.gz'), 'rt'))
_c4 = lambda H: np.stack([H[:-1, :-1], H[1:, :-1], H[:-1, 1:], H[1:, 1:]])

class City:

    def __init__(s, base):
        s.S = Save(base)
        s.H = s.S.heights()
        s.N = N = s.H.shape[0] - 1
        if N not in (64, 128, 256):
            raise ValueError('unknown city size')
        for t in (T_NET, T_LOT, T_FLORA, T_NET3D):
            if s.S[t]:
                raise ValueError('the base save must be empty (no networks, lots or trees)')
        s.net = {k: np.zeros((N, N, 4), int) for k in NET_ID}
        s.occ = np.full((N, N), '', '<U1')
        s.flat = np.zeros((N, N), bool)
        s.level_ew = np.zeros((N, N), bool)
        s.level_ns = np.zeros((N, N), bool)
        s.fixed = np.zeros((N, N), bool)
        s.blocked = np.zeros((N, N), bool)
        s.lots = []
        s.zone_map = np.zeros((N, N), 'u1')
        s.elevated = {}
        s.straights = []
        s.crossings = []
        s._measure()

    def _measure(s):
        c = _c4(s.H)
        s.slope = c.max(0) - c.min(0)
        s.low = c.min(0)
        # where networks and lots fit
        s.ok = nd.binary_opening((s.slope < 4.4) & (s.low > 251.5), iterations=2)

    def soften(s, factor=0.45, free=''):
        """Flatten hills inside the city (0 = flat, 1 = unchanged) without touching the borders. free: sides on the region edge, e.g. 'W'."""
        N = s.N
        y, x = np.mgrid[0:N + 1, 0:N + 1]
        b = [v for l, v in zip('WNES', (x, y, N - x, N - y)) if l not in free]
        k = np.clip(np.minimum.reduce(b) / 22, 0, 1)
        k = k * k * (3 - 2 * k)
        H = s.H
        t = np.percentile(H, 55) + 6
        base = nd.gaussian_filter(np.minimum(H, t), 14)
        h = np.maximum(base + (nd.gaussian_filter(H, 3.0) - base) * factor, base)
        H = np.where(H > base + 6, H * (1 - k) + h * k, H)
        s.H = nd.gaussian_filter(H, 1.2) * k + H * (1 - k)
        s._measure()
    # networks (order: highways, avenues, rails, roads, streets)
    # elevated highway (two tiles: p and p+1). Draw it before the other networks, on level ground.

    def _group(s, name, k, cx, cz, mark=True):
        for dx, dz, a in s._pieces[name]:
            for _ in range(k % 4):
                dx, dz = (-dz, dx)
            x, z = (int(round(cx + dx - 0.5)), int(round(cz + dz - 0.5)))
            s.elevated[x, z] = (a, k)
            s.occ[z, x] = '#'
            if mark:
                s.flat[z, x] = 1

    def highway(s, horiz, p, a, b, caps=(True, True)):
        """Two-tile elevated highway from a to b. caps=(start, end): close it with an end piece."""
        s._pieces = getattr(s, '_pieces', None) or highway_pieces.load_pieces()
        s.straights.append((horiz, p, a, b, caps))
        for t in range(a, b + 1):
            for w in (0, 1):
                s.occ[(p + w, t) if horiz else (t, p + w)] = '#'
    # crosses the N-S highway (x, x+1) with the W-E one (z, z+1); takes 14x14

    def cloverleaf(s, x, z):
        s._group('cloverleaf', 0, x + 1, z + 1)

    def tee(s, x, z, stem):
        """T interchange: the stem ('E', 'S', 'W' or 'N') leaves the through highway. x, z = first tile of each pair. Takes about 14x14."""
        s._group('tee', 'ESWN'.index(stem), x + 1, z + 1)

    def diamond(s, horiz, p, t):
        """Diamond interchange with the road at position t; takes t-3..t+3 and one tile on each side of the highway."""
        s._group('diamond', 0 if horiz else 3, *((t + 0.5, p + 1) if horiz else (p + 1, t + 0.5)))

    def dry_spans(s, horiz, p, a, b, minimum=8):
        """Dry stretches of a two-tile network (avenue or highway): it stops at one river bank and starts again on the other."""
        o = []
        start = None
        for t in range(a, b + 2):
            good = t <= b and all((s.ok[(p + w, t) if horiz else (t, p + w)] for w in (0, 1)))
            if good and start is None:
                start = t
            if not good and start is not None:
                if t - start >= minimum:
                    o.append((start, t - 1))
                start = None
        return o

    def _finish_highways(s):
        """Pass roads, rails and avenues under the highways and fill in the straight pieces."""
        N = s.N
        for horiz, p, a, b, caps in s.straights:
            # (z, x) of the tile at position t along the highway, row q
            at = lambda t, q: (q, t) if horiz else (t, q)
            # avenue underneath: two tiles wide, straight on both sides
            for t in range(a, b):
                A = s.net['A']
                straight_avenue = ((2, 0, 2, 4), (2, 4, 2, 0)) if not horiz else ((0, 2, 4, 2), (4, 2, 0, 2))
                if all((0 <= q < N and all((tuple(A[at(t + w, q)]) == straight_avenue[w] for w in (0, 1))) for q in (p - 1, p + 2))) and (not any((at(t + w, p + v)[::-1] in s.elevated for w in (0, 1) for v in (0, 1)))):
                    s._group('avenue', 0 if horiz else 3, *((t + 1, p + 1) if horiz else (p + 1, t + 1)), mark=False)
                    s.crossings.append(('A', horiz, p, t, False))
            for t in range(a, b + 1):
                section = (s.elevated.get(at(t, p)[::-1]), s.elevated.get(at(t, p + 1)[::-1]))
                is_diamond = section[0] is not None and any((section[0][0] is g[2] for g in s._pieces['diamond'] if g[0] == 0))
                if section[0] is not None and (not is_diamond):
                    continue
                for k in 'RF':
                    c = s.net[k]
                    side = []
                    for d, q in ((-1, p - 1), (1, p + 2)):
                        clear = []
                        for _ in range(5):
                            if not 0 <= q < N:
                                clear = None
                                break
                            y = at(t, q)
                            # only networks coming from outside, not a parallel one
                            if s.occ[y] == k and c[y][(1 if d < 0 else 3) if horiz else 0 if d < 0 else 2]:
                                break
                            if s.occ[y] == '#' and is_diamond and (not clear):
                                q += d
                                continue
                            if s.occ[y]:
                                clear = None
                                break
                            clear.append(q)
                            q += d
                        else:
                            clear = None
                        side.append((clear, q))
                    if any((v[0] is None for v in side)):
                        continue
                    if k == 'F' and is_diamond:
                        raise ValueError('rail under a diamond at %s' % ((t, p),))
                    r = [0, 2, 0, 2] if horiz else [2, 0, 2, 0]
                    i, f = (1, 3) if horiz else (0, 2)
                    for (clear, q), link in zip(side, (f, i)):
                        for v in clear:
                            c[at(t, v)] = r
                            s.occ[at(t, v)] = k
                        c[at(t, q)][link] = 2
                    if not is_diamond:
                        s._group('road' if k == 'R' else 'rail', 0 if horiz else 3, *((t + 0.5, p + 1) if horiz else (p + 1, t + 0.5)), mark=False)
                    s.crossings.append((k, horiz, p, t, is_diamond))
                    break
                else:
                    if is_diamond:
                        raise ValueError('diamond without a road at %s' % ((horiz, p, t),))
            free = [t for t in range(a, b + 1) if at(t, p)[::-1] not in s.elevated]
            for t in free:
                c = (t + 0.5, p + 1) if horiz else (p + 1, t + 0.5)
                if t == a and caps[0]:
                    s._group('end_south' if horiz else 'end_east', 1 if horiz else 3, *c, mark=False)
                elif t == b and caps[1]:
                    s._group('end_east' if horiz else 'end_south', 0, *c, mark=False)
                else:
                    s._group('pillar' if t % 2 == 0 and t - 1 in free and (t + 1 in free) else 'straight', 0 if horiz else 3, *c, mark=False)
                for w in (0, 1):
                    (s.level_ew if horiz else s.level_ns)[at(t, p + w)] = 1

    def avenue(s, horiz, p, a, b):
        """Two tiles wide (p and p+1). Where two avenues cross, a full intersection is written."""
        for t in range(a, b + 1):
            for w in (0, 1):
                x, z = (t, p + w) if horiz else (p + w, t)
                e = s.net['A'][z, x]
                # under the highway: the piece is added by _finish_highways
                if e.any() or s.occ[z, x] == '#':
                    continue
                i, f = (0 if t == a else 2, 0 if t == b else 2)
                s.net['A'][z, x] = [i, 4 * w, f, 4 * (1 - w)] if horiz else [4 * w, i, 4 * (1 - w), f]
                s.occ[z, x] = 'A'
        A = s.net['A']
        for q in range(a + 2, b - 2):
            z, x = (p, q) if horiz else (q, p)
            # avenue glued to the border: there is no other side to cross
            if p < 1 or p + 2 >= s.N:
                break
            o = A[z - 1 if horiz else z, x if horiz else x - 1]
            d = A[z + 2 if horiz else z, x if horiz else x + 2]
            if horiz and tuple(o) == tuple(d) == (0, 2, 4, 2) or (not horiz and tuple(o) == tuple(d) == (2, 0, 2, 4)):
                for zz, xx, e in ((z, x, (2, 2, 4, 4)), (z, x + 1, (4, 2, 2, 4)), (z + 1, x, (2, 4, 4, 2)), (z + 1, x + 1, (4, 4, 2, 2))):
                    A[zz, xx] = e

    def _is_straight(s, k, z, x, horiz):
        e = tuple(s.net[k][z, x])
        if k == 'A':
            return e in (((0, 2, 4, 2), (4, 2, 0, 2)) if horiz else ((2, 0, 2, 4), (2, 4, 2, 0)))
        return e == ((0, 2, 0, 2) if horiz else (2, 0, 2, 0))

    def _line(s, k, horiz, p, a, b):
        pts = [(t, p) if horiz else (p, t) for t in range(a, b + 1)]
        st = []
        for x, z in pts:
            c = s.occ[z, x]
            st.append('x' if not s.ok[z, x] or c == '#' or (c and c in 'AF' and (c != k) and (k == 'S' or not s._is_straight(c, z, x, horiz))) else 'c' if c and c in 'AF' and (c != k) else 'l')
        # only cross where there is free network on both sides
        for i in range(len(st)):
            if st[i] == 'c' and (i == 0 or st[i - 1] != 'c'):
                j = i
                while j < len(st) and st[j] == 'c':
                    j += 1
                if not (i > 1 and j < len(st) and (j < len(st) - 1 or b == s.N - 1) and (st[i - 2:i] == ['l', 'l']) and (st[j] == 'l')):
                    st[i:j] = ['x'] * (j - i)
        end = list(st)
        # stop one tile before a network that cannot be crossed
        for i, c in enumerate(st):
            if c == 'x' and s.occ[pts[i][1], pts[i][0]]:
                for d in (-1, 1):
                    if 0 <= i + d < len(st):
                        end[i + d] = 'x'
        run = []
        for q, l in zip(pts + [None], end + ['x']):
            if l != 'x':
                run.append(q)
                continue
            if len(run) >= 3:
                for i, (x, z) in enumerate(run):
                    e = s.net[k][z, x]
                    if i:
                        e[0 if horiz else 1] = 2
                    if i < len(run) - 1:
                        e[2 if horiz else 3] = 2
                    if not s.occ[z, x]:
                        s.occ[z, x] = k
            run = []

    def rail(s, horiz, p, a, b):
        s._line('F', horiz, p, a, b)

    def rail_junction(s, x, z):
        """Turn a crossing of two rail lines into a junction with all four turns. Call right after the rails; takes 7x7 tiles, 3 straight ones on each arm."""
        F = s.net['F']
        q = (tuple(F[z, x]), *(tuple(F[z, x + i]) for i in (-3, -2, -1, 1, 2, 3)), *(tuple(F[z + i, x]) for i in (-3, -2, -1, 1, 2, 3)))
        if q != ((2, 2, 2, 2),) + ((2, 0, 2, 0),) * 6 + ((0, 2, 0, 2),) * 6:
            raise ValueError('rail junction at (%d,%d) needs 3 straight rails on each arm' % (x, z))
        # arms W N E S and corners, rotating the same piece
        for r in range(4):
            g = lambda e: tuple((e[(i - r) % 4] for i in range(4)))
            a, b = DX[(1 + r) % 4]
            c, d = DX[r % 4]
            F[z + b, x + a] = g((17, 58, 19, 2))
            F[z + 2 * b, x + 2 * a] = g((0, 2, 0, 58))
            F[z + b + d, x + a + c] = g((0, 0, 17, 19))
            s.occ[z + b + d, x + a + c] = 'F'
        s.fixed[z - 2:z + 3, x - 1:x + 2] = 1
        s.fixed[z - 1:z + 2, x - 2:x + 3] = 1

    def road(s, horiz, p, a, b):
        s._line('R', horiz, p, a, b)

    def street(s, horiz, p, a, b):
        s._line('S', horiz, p, a, b)
    # area left free

    def reserve(s, x0, x1, z0, z1):
        s.blocked[z0:z1 + 1, x0:x1 + 1] = 1

    def finish_networks(s, keep_banks=False):
        """Call after every network and before zoning. keep_banks=True also keeps large networks isolated by a river, so the player can bridge them."""
        if s.straights:
            s._finish_highways()
        rs = lambda: s.net['R'].any(2) | s.net['S'].any(2) | s.net['A'].any(2)
        # drop loose networks
        lb, n = nd.label(rs() | (s.occ == '#'))
        if n > 1:
            sizes = nd.sum(lb > 0, lb, range(1, n + 1))
            keep = np.isin(lb, [i + 1 for i, v in enumerate(sizes) if v == sizes.max() or (keep_banks and v >= 100)])
            for k in 'RS':
                s.net[k][~keep] = 0
            s.occ[~keep & np.isin(s.occ, ['R', 'S'])] = ''
        # combination with no known piece: road end meeting a street end at an angle
        for _ in range(4):
            for z, x in np.argwhere(s.net['R'].any(2) & s.net['S'].any(2)):
                a, b = (s.net['R'][z, x], s.net['S'][z, x])
                if (a > 0).sum() == 1 and (b > 0).sum() == 1 and ((int(a.argmax()) + 2) % 4 != int(b.argmax())):
                    d = int(b.argmax())
                    s.net['S'][z, x] = 0
                    s.net['S'][z + DX[d][1], x + DX[d][0]][(d + 2) % 4] = 0
        s.way = np.any([v.any(2) for v in s.net.values()], 0)
        s.access = rs()
        s._level()
        s.blocked |= s.way | (s.occ != '')
        c = _c4(s.H)
        s.d2 = c.max(0) - c.min(0)
        s.b2 = c.min(0)

    def _level(s):
        """Vertices of every cross-section share one height; interchanges are completely flat."""
        N = s.N
        P = np.arange((N + 1) ** 2)

        def f(a):
            while P[a] != a:
                P[a] = P[P[a]]
                a = P[a]
            return a
        at = lambda z, x: z * (N + 1) + x
        for z, x in np.argwhere(s.way | s.flat | s.level_ew | s.level_ns):
            E = sum((v[z, x] for v in s.net.values()))
            A = s.net['A'][z, x]
            pl = s.flat[z, x]
            ew = pl or s.level_ew[z, x] or 2 in (E[0], E[2])
            ns = pl or s.level_ns[z, x] or 2 in (E[1], E[3])
            if A.any():
                ew |= 2 in (A[0], A[2])
                ns |= 2 in (A[1], A[3])
            if s.fixed[z, x]:
                ew = ns = True
            for q in ([(at(z, x), at(z + 1, x)), (at(z, x + 1), at(z + 1, x + 1))] if ew else []) + ([(at(z, x), at(z, x + 1)), (at(z + 1, x), at(z + 1, x + 1))] if ns else []):
                P[f(q[0])] = f(q[1])
        r = np.array([f(i) for i in range(len(P))])
        total = np.bincount(r, s.H.ravel(), len(r))
        n = np.bincount(r, minlength=len(r))
        H = (total[r] / n[r]).reshape(N + 1, N + 1)
        s.H = H.astype('<f4').astype(float)
    # zoning

    def _is_clear(s, x0, z0, x1, z1):
        q = np.s_[z0:z1 + 1, x0:x1 + 1]
        return x0 > 1 and z0 > 1 and (x1 < s.N - 2) and (z1 < s.N - 2) and (not s.blocked[q].any()) and (s.d2[q] < 6).all() and (s.b2[q] > 251.5).all()

    def _place(s, x0, z0, x1, z1, zone, o):
        s.lots.append((x0, z0, x1, z1, zone, o))
        s.blocked[z0:z1 + 1, x0:x1 + 1] = 1
        s.zone_map[z0:z1 + 1, x0:x1 + 1] = zone

    def fill_lots(s, kind, depth=(3, 3), margin=0):
        """Residential / commercial without leftovers: splits every free strip between networks into lots up to 3 tiles deep, always facing a road.

kind(x, z, orientation) -> zone 1..6 or 0. W-E networks are served first, then N-S ones with what is left.
Use 6 free tiles between parallel roads (two rows of lots back to back)."""
        N = s.N
        ac = np.zeros((2, N, N), bool)
        E = sum((s.net[k] for k in 'RSA'))
        ac[0] = s.access & ((E[..., 0] == 2) | (E[..., 2] == 2))
        ac[1] = s.access & ((E[..., 1] == 2) | (E[..., 3] == 2))

        def clear(x, z):
            return 1 <= x < N - 1 and margin <= z < N - margin and (not s.blocked[z, x]) and (s.d2[z, x] < 6) and (s.b2[z, x] > 251.5)
        # 0: columns (lots face N/S), 1: rows (lots face W/E)
        for axis in (0, 1):
            for c in range(N):
                t = 0
                while t < N:
                    P = (lambda t: (c, t)) if axis == 0 else lambda t: (t, c)
                    if not clear(*P(t)):
                        t += 1
                        continue
                    a = t
                    while t < N and clear(*P(t)):
                        t += 1
                    b = t - 1
                    L = t - a
                    way = lambda q: 0 <= q < N and ac[axis][P(q)[::-1]]
                    start, end = (way(a - 1), way(b + 1))
                    if start and end:
                        cuts = [(a, b, 0)] if L <= 3 else [(a, a + min(depth[1], (L + 1) // 2) - 1, 0), (b - min(depth[1], L // 2) + 1, b, 1)]
                    elif start:
                        cuts = [(a, min(b, a + depth[1] - 1), 0)]
                    elif end:
                        cuts = [(max(a, b - depth[1] + 1), b, 1)]
                    else:
                        continue
                    for i, f, side in cuts:
                        r = (*P(i), *P(f))
                        o = (0, 2)[side] if axis == 0 else (3, 1)[side]
                        z = kind((r[0] + r[2]) / 2, (r[1] + r[3]) / 2, o)
                        if z:
                            s._place(*r, z, o)

    def zone_industry(s, kind, reach=3, next_to_rail=True, margin=2):
        """Industry and farms: 1x1 tiles connected in a straight line to a road, street or avenue at most `reach` tiles away.

kind(x, z) -> 9 (high density), 8 (medium), 7 (farm) or 0 (nothing). Industry touching only rail also develops;
next_to_rail=False leaves that strip empty. margin=0 zones up to the city border."""
        N = s.N
        T = np.isin(s.occ, ('F', '#'))
        near = nd.binary_dilation(T) & ~T
        allowed = np.array([[margin <= x < N - margin and margin <= z < N - margin and (not s.blocked[z, x]) and (s.d2[z, x] < 6) and (s.b2[z, x] > 251.5) and (next_to_rail or not near[z, x]) for x in range(N)] for z in range(N)])
        for z in range(N):
            for x in range(N):
                if not allowed[z, x] or not kind(x, z):
                    continue

                def d(k):
                    a, b = DX[(k + 1) % 4]
                    for i in range(1, reach + 1):
                        if not (0 <= z + b * i < N and 0 <= x + a * i < N):
                            break
                        if s.access[z + b * i, x + a * i]:
                            return i
                        if not allowed[z + b * i, x + a * i]:
                            break
                    return 9
                k = min(range(4), key=d)
                if d(k) < 9:
                    s._place(x, z, x, z, kind(x, z), k)
    # trees

    def _y(s, X, Z):
        x, z = (X / 16, Z / 16)
        i, j = (int(x), int(z))
        a, c = (x - i, z - j)
        A, B, C, D = (s.H[j, i], s.H[j, i + 1], s.H[j + 1, i], s.H[j + 1, i + 1])
        return A + (B - A) * a + (D - B) * c if a > c else A + (C - A) * c + (D - C) * a

    def trees(s, seed=3, forest_density=1.2, field_density=0.45):
        r = np.random.default_rng(seed)
        no = nd.binary_dilation(s.zone_map > 0) | s.blocked | (s.occ != '')
        g = r.random((s.N // 4 + 2,) * 2)
        s.tree_list = []
        for z in range(1, s.N - 1):
            for x in range(1, s.N - 1):
                if no[z, x] or s.b2[z, x] < 254.5:
                    continue
                n = r.poisson(forest_density) if s.d2[z, x] > 2 else int(r.random() < (field_density * 1.6 if g[z // 4, x // 4] > 0.5 else field_density * 0.25))
                for _ in range(min(n, 3)):
                    s.tree_list.append(((x + r.uniform(0.08, 0.92)) * 16, (z + r.uniform(0.08, 0.92)) * 16, int(r.integers(3)), int(r.integers(20)), int(r.integers(4))))
    # output

    def write(s, target):
        S = s.S
        N = s.N
        S.set_heights(s.H)
        H = s.H
        IX = []
        HX = bytes.fromhex
        tr = lambda *a: bytes((64 + v // 4 for v in a))
        L = []
        X = []
        V = []
        V3 = []
        m = 0x31000018
        missing = collections.Counter()
        tail = HX(_M['tail'])
        for z, x in np.argwhere(s.way):
            ks = [k for k in 'AFRS' if s.net[k][z, x].any()]
            k = ['%d:%s' % (NET_ID[q], ''.join(map(str, s.net[q][z, x]))) for q in ks]
            M = _M['networks'].get(';'.join(k)) or _M['networks'].get(';'.join(k[::-1]))
            if not M:
                missing[';'.join(k)] += 1
                continue
            r = bytearray(HX(M[0]))
            q = [(x, z), (x, z + 1), (x + 1, z + 1), (x + 1, z)]
            y = [H[c, a] for a, c in q]
            t = tr(x, z)
            r[8:12] = p4(m)
            r[24:28] = t * 2
            r[49:61] = pf(x * 16 + 8, max(y), z * 16 + 8)
            for i, (a, c) in enumerate(q):
                r[61 + 24 * i:73 + 24 * i] = pf(a * 16, y[i], c * 16)
            o = 179 + 5 * r[169]
            r[o:o + 24] = pf(x * 16, x * 16 + 16, min(y), max(y), z * 16, z * 16 + 16)
            V.append(seal(r))
            L.append((z * N + x, m, T_NET, [HX(b) for b in M[1]]))
            IX.append((t * 2, m, T_NET))
            if M[2]:
                X.append(p4(m, T_NET) + HX(M[2]))
            m += 0x100
        if missing:
            raise ValueError('no piece for: %s' % dict(missing))
        for (x, z), (a, k) in s.elevated.items():
            ys = [H[c, d] for d, c in ((x, z), (x, z + 1), (x + 1, z + 1), (x + 1, z))]
            V3.append(highway_pieces.rotate(a, k, x, z, max(ys), m, ys))
            IX.append((tr(x, z) * 2, m, T_NET3D))
            L.append((z * N + x, m, T_NET3D, []))
            m += 0x200
        if L:
            networks, rest = read_networks(S)
            assert not networks
            o = S[T_NET_INDEX][:18] + p4(len(L)) + b''.join((p4(t, p, ty, len(B)) + b''.join((p4(i, len(b) // 8) + b for i, b in enumerate(B))) + (tail if B else bytes(71)) for t, p, ty, B in sorted(L, key=lambda a: a[:3])))
            S[T_NET_INDEX] = seal(o + p4(len(X)) + b''.join(X) + rest[4:])
            S[T_NET] = b''.join(V)
            S[T_NET3D] = b''.join(V3)
        lottery = np.random.default_rng(len(s.lots))
        lot_records = []
        textures = []
        mp = {}
        m = 0x32000010
        mt = 0x38000018
        for x0, z0, x1, z1, zone, o in s.lots:
            w, d = (x1 - x0 + 1, z1 - z0 + 1) if o % 2 == 0 else (z1 - z0 + 1, x1 - x0 + 1)
            q = H[z0:z1 + 2, x0:x1 + 2]
            fr = {0: (x0, z0), 2: (x0, z1), 3: (x0, z0), 1: (x1, z0)}[o]
            r = bytearray(HX(_M['lot']))
            r[8:12] = p4(m)
            r[19:25] = bytes([x0, z0, x1, z1, *fr])
            r[25:37] = pf(s._y((x0 + x1 + 1) * 8, (z0 + z1 + 1) * 8), q.max() - q.min(), q.max() - q.min())
            r[37:44] = bytes([w, d, o, 1, 0, zone, 0])
            r[44:48] = p4(2451545)
            # empty farm: the game does not write field 008A0B41
            if zone == 7:
                i = r.find(HX('410b8a00410b8a00'))
                j = r.find(HX('749c4f2a749c4f2a'))
                assert i > j > 0 and r[j - 4:j] == p4(2)
                del r[i:i + 44]
                r[j - 4:j] = p4(1)
            # 0-99 number the game draws for each lot; do not write the same one everywhere
            r[-1] = int(lottery.integers(100))
            # flag 0 in r[41] = lot still empty
            lot_records.append(seal(r))
            Q = [(x, z) for x in range(x0, x1 + 1) for z in range(z0, z1 + 1)]
            t = bytearray(HX(_M['texture']))
            t[8:12] = p4(mt)
            t[24:28] = tr(x0, z0, x1, z1)
            t[48:72] = pf(x0 * 16 + 0.1, q.min(), z0 * 16 + 0.1, x1 * 16 + 15.9, q.max(), z1 * 16 + 15.9)
            t += b'\x02' + p4(len(Q))
            for x, z in Q:
                mp[x * N + z] = m
                k = {0: z - z0, 2: z1 - z, 3: x - x0, 1: x1 - x}[o]
                i, g = (0x3000, 0) if zone >= 7 else (0x2300, o) if len(Q) == 1 else (0x2800, o) if k == 0 else (0x2200, (o + 2) % 4) if k == len(Q) - 1 else (0x2500, 1 - o % 2)
                t += p4(i) + bytes([x, z, g, 0]) + HX(_M['colors'][str(zone)]) + b'\x03\x00'
            textures.append(seal(t))
            IX.append((tr(x0, z0, x1, z1), mt, T_TEXTURE))
            m += 0x200
            mt += 0x100
        if s.lots:
            S[T_LOT] = b''.join(lot_records)
            S[T_TEXTURE] = b''.join(textures)
            S[T_LOT_MAP] = seal(S[T_LOT_MAP][:22] + b''.join((p4(mp[i], T_LOT) if i in mp else p4(0) for i in range(N * N))))
            # power reach: zone + 2 tiles
            P = np.pad(s.zone_map > 0, 2)
            v2 = np.max([P[a:a + N, b:b + N] for a in range(5) for b in range(5)], 0).astype('u1')
            S[T_ZONE_GRID] = b''.join((seal(r[:55] + s.zone_map.T.tobytes()) if r[19:23].hex() == '00008041' else r for r in recs(S[T_ZONE_GRID])))
            S[T_GRID8] = b''.join((seal(r[:55] + v2.T.tobytes()) if r[19:23].hex() == '86bcd549' else r for r in recs(S[T_GRID8])))
            e = bytearray(S[T_POWER])
            k = 670 + N * N * 2 + N * N // 8 + 4
            assert len(e) == 686 + N * N * 5 // 2 and u('<I', e, k - 4 - N * N // 8)[0] == N * N // 32
            e[k:k + N * N // 8] = np.packbits(v2.ravel(), bitorder='little').tobytes()
            e[22:26] = p4(int(nd.label(v2)[1]))
            S[T_POWER] = seal(e)
            g = bytearray(S[T_ZONE_COUNTS])
            for q in range(16):
                g[22 + 4 * q:26 + 4 * q] = p4(int((s.zone_map == q).sum()))
            S[T_ZONE_COUNTS] = seal(g)
        m = 0x3c000018
        ar = []
        for X_, Z_, sp, i, rot in getattr(s, 'tree_list', []):
            r = bytearray(HX(_M['trees'][sp][i % len(_M['trees'][sp])]))
            t = tr(int(X_ // 16), int(Z_ // 16))
            r[8:12] = p4(m)
            r[24:28] = t * 2
            r[52:64] = pf(X_, s._y(X_, Z_), Z_)
            r[73] = rot
            ar.append(seal(r))
            IX.append((t * 2, m, T_FLORA))
            m += 0x80
        S[T_FLORA] = b''.join(ar)
        C = read_index(S[T_INDEX])
        for (x0, z0, x1, z1), p, t in IX:
            for x in range(x0, x1 + 1):
                for z in range(z0, z1 + 1):
                    C[x][z].append((p, t))
        # without this the game sees no available land and the blocks never develop
        S[T_INDEX] = build_index(S[T_INDEX], C)
        unlock_zones(S, s.zone_map)
        S.write(target)
        return dict(networks=len(V), highways=len(V3), intersections=len(X), lots=len(s.lots), trees=len(ar), zones=dict(collections.Counter(s.zone_map.ravel().tolist())))
