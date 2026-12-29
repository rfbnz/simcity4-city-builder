"""python unlock.py save.sc4 [output.sc4]

Fills the available-land grids used by the zone developer. Without an output file it only measures.
Works on played saves: buildings, networks, money and zones are untouched.
49B9E602 key 0100TTTT = zoned tiles per 4x4 cell for demand type TTTT; 49B9E604 key 0600TTTT = the same times capacity.
The game only refreshes those cells when something is edited there; at zero, the block never develops.
This happens in saves written by tools. No zeroed cell was seen in cities zoned inside the game."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sc4 import *
CAPACITY = {0x1010: {1: 15, 2: 112, 3: 509}, 0x1020: {1: 11, 2: 84, 3: 419}, 0x1030: {1: 5, 2: 73, 3: 315}, 0x3110: {4: 26, 5: 52, 6: 87}, 0x3120: {4: 25, 5: 34, 6: 59}, 0x3130: {4: 6, 5: 20, 6: 39}, 0x3320: {4: 23, 5: 69, 6: 425}, 0x3330: {4: 11, 5: 190, 6: 447}, 0x4100: {7: 4}, 0x4200: {8: 21, 9: 37}, 0x4300: {8: 12, 9: 12}, 0x4400: {8: 16, 9: 16}}

def expected_grids(S, zones=None):
    """{(subfile type, key): expected grid [z][x]}"""
    Z = zone_grid(S) if zones is None else zones
    m = len(Z) // 4
    C = {z: (Z == z).reshape(m, 4, m, 4).sum((1, 3)) for z in range(1, 10)}
    o = {}
    for t, d in CAPACITY.items():
        o[0x49B9E602, 0x01000000 | t] = sum((C[z] for z in d)).astype('u1')
        o[0x49B9E604, 0x06000000 | t] = sum((C[z] * v for z, v in d.items())).astype('<u2')
    return o

def read_grid(S, k):
    for r in recs(S[k[0]]):
        if r[19:23] == p4(k[1]):
            n = len(r) - 55
            return np.frombuffer(r[55:], 'u1' if k[0] == 0x49B9E602 else '<u2').reshape(*[int(round((n // (1 if k[0] == 0x49B9E602 else 2)) ** 0.5))] * 2).T

def locked_cells(S):
    """(zoned 4x4 cells, how many are zeroed, how many differ from the expected value)"""
    M = expected_grids(S)
    total = zeroed = different = 0
    e = sum((M[0x49B9E602, 0x01000000 | t].astype(int) for t in (0x1010, 0x3110, 0x4100, 0x4200)))
    a = sum((read_grid(S, (0x49B9E602, 0x01000000 | t)).astype(int) for t in (0x1010, 0x3110, 0x4100, 0x4200)))
    return (int((e > 0).sum()), int(((e > 0) & (a == 0)).sum()), int(((a > 0) & (a != e)).sum()))

def unlock_zones(S, zones=None):
    M = expected_grids(S, zones)
    for t in (0x49B9E602, 0x49B9E604):
        R = list(recs(S[t]))
        n = 0
        for i, r in enumerate(R):
            k = (t, u('<I', r, 19)[0])
            if k in M:
                b = M[k].T.tobytes()
                assert len(r) == 55 + len(b)
                R[i] = seal(r[:55] + b)
                n += 1
        assert n == 12, (hex(t), n)
        S[t] = b''.join(R)
if __name__ == '__main__':
    S = Save(sys.argv[1])
    print('zoned %d, locked %d, different %d' % locked_cells(S))
    if len(sys.argv) > 2:
        unlock_zones(S)
        S.write(sys.argv[2])
        print('after: zoned %d, locked %d, different %d' % locked_cells(Save(sys.argv[2])))
