"""python learn.py save.sc4 x0 z0 x1 z1 [--write]

Reads the flat network tiles inside the rectangle and adds the pieces that are not in assets/pieces.json.gz yet.
Nothing is rotated: only the orientation found in the save is learned. Recorded traffic is zeroed."""
import sys, os, gzip, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sc4 import *
ASSET = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets', 'pieces.json.gz')

def extract(f, x0, z0, x1, z1):
    S = Save(f)
    n = S.position()[2] * 64
    L, rest = read_networks(S)
    R = {u('<I', r, 8)[0]: r for r in recs(S[T_NET])}
    k = u('<I', rest, 0)[0]
    C = {u('<I', rest, 4 + 81 * i)[0]: rest[12 + 81 * i:85 + 81 * i] for i in range(k)}
    o = {}
    for t, p, ty, B, _ in L:
        x, z = (t % n, t // n)
        if ty != T_NET or not (x0 <= x <= x1 and z0 <= z <= z1) or p not in R:
            continue
        r = bytearray(R[p])
        # extra property (20 bytes)
        if u('<I', r, 32)[0] == 1:
            del r[36:56]
            r[32:36] = p4(0)
        if u('<f', r, 49)[0] != x * 16 + 8:
            continue
        ch = ';'.join(('%d:%s' % (a, ''.join(map(str, e))) for a, e in [(r[170], r[171:175])] + [(r[175 + 5 * i], r[176 + 5 * i:180 + 5 * i]) for i in range(r[169])]))
        o[ch] = [bytes(r).hex(), [b''.join((b[i:i + 4] + p4(0) for i in range(0, len(b), 8))).hex() for b in B], C[p].hex() if p in C else None]
    return o
if __name__ == '__main__':
    D = json.load(gzip.open(ASSET, 'rt'))
    o = extract(sys.argv[1], *map(int, sys.argv[2:6]))
    new = [k for k in o if k not in D['networks']]
    print('new:', new, '/ already known:', [k for k in o if k in D['networks']])
    if '--write' in sys.argv:
        D['networks'].update({k: o[k] for k in new})
        gzip.open(ASSET, 'wt').write(json.dumps(D))
