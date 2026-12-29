"""python borders.py A.sc4 B.sc4 [reach]

Compares the networks that arrive at the border between two neighbouring cities (global tile coordinates).
A network arrives when it runs perpendicular to the border and ends at most `reach` tiles from it (default 8; use 2 for those touching it)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sc4 import *
import highway_pieces
NET_NAME = {0: 'road', 1: 'rail', 2: 'highway', 3: 'street', 6: 'avenue', 12: 'ground highway'}

def arrivals(f, side, reach=8):
    """{global position: network} of what arrives at side W, N, E or S."""
    S = Save(f)
    X, Z, t, _ = S.position()
    n = t * 64
    V = {}
    for ty in (T_NET, T_NET3D):
        for r in recs(S[ty]):
            c = highway_pieces.centre(r) if ty == T_NET3D else next((c for c in (49, 69) if u('<f', r, c)[0] % 16 == 8 == u('<f', r, c + 8)[0] % 16 and 0 < u('<f', r, c)[0] < 4096), None)
            if c is None:
                continue
            q = c - 49
            k = (int(u('<f', r, c)[0] // 16), int(u('<f', r, c + 8)[0] // 16))
            for a, e in [(r[170 + q], r[171 + q:175 + q])] + [(r[175 + q + 5 * i], r[176 + q + 5 * i:180 + q + 5 * i]) for i in range(r[169 + q])]:
                V.setdefault(k, {})[a] = e
    o = {}
    inward = {'W': 2, 'E': 0, 'N': 3, 'S': 1}[side]
    for p in range(n):
        for d in range(reach):
            k = {'W': (d, p), 'E': (n - 1 - d, p), 'N': (p, d), 'S': (p, n - 1 - d)}[side]
            if k in V:
                for a, e in V[k].items():
                    if e[inward] == 2:
                        o[p + (Z if side in 'WE' else X) * 64] = NET_NAME.get(a, a)
                break
    return o

def compare(a, b, reach=8):
    (xa, za, ta, _), (xb, zb, tb, _) = (Save(a).position(), Save(b).position())
    if xa + ta == xb:
        la, lb = ('E', 'W')
    elif xb + tb == xa:
        la, lb = ('W', 'E')
    elif za + ta == zb:
        la, lb = ('S', 'N')
    elif zb + tb == za:
        la, lb = ('N', 'S')
    else:
        raise ValueError('the two cities are not neighbours')
    i, f = (max(za, zb), min(za + ta, zb + tb)) if la in 'WE' else (max(xa, xb), min(xa + ta, xb + tb))
    A, B = ({p: v for p, v in arrivals(c, l, reach).items() if i * 64 <= p < f * 64} for c, l in ((a, la), (b, lb)))
    return ({p: A[p] for p in sorted(A) if B.get(p) == A[p]}, {p: v for p, v in sorted(A.items()) if B.get(p) != v}, {p: v for p, v in sorted(B.items()) if A.get(p) != v})
if __name__ == '__main__':
    for t, d in zip(('match', 'only in A', 'only in B'), compare(*sys.argv[1:3], *map(int, sys.argv[3:4]))):
        print(t, len(d), d)
