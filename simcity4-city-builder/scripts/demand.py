"""python demand.py save.sc4

Reads population, demand bars, demand caps and empty lots from a played save. Nothing is written.
Decoded by comparing played saves with what the game showed; treat it as a good reading, not as documentation."""
import collections
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sc4 import *

RESIDENTS = {'R$': (0x1010, 0x1810), 'R$$': (0x1020, 0x1820), 'R$$$': (0x1030, 0x1830)}
REGION = {'R$': 0x21010, 'R$$': 0x21020, 'R$$$': 0x21030, 'CS$': 0x23110, 'CS$$': 0x23120, 'CS$$$': 0x23130,
          'CO$$': 0x23320, 'CO$$$': 0x23330, 'I-R': 0x24100, 'I-D': 0x24200, 'I-M': 0x24300, 'I-HT': 0x24400}


def demand(S):
    """{index: 11 floats}: [0] is the current value, [8] is the demand bar (-6000 to 6000)."""
    d = S[0x2990BFF2]
    records = {u('<I', r, 8)[0]: r for r in recs(S[0x8990C12D])}
    mark = b'\x2d\xc1\x90\x89'
    if mark not in d:
        raise ValueError('no demand data: open, run and save the city in the game first')
    o = d.index(mark) - 8
    out = {}
    while d[o + 8:o + 12] == mark:
        key, pointer = u('<II', d, o)
        o += 12
        if pointer in records:
            out[key] = u('<11f', records[pointer], 18)
    return out


def lots(S):
    """Zoned lots as dicts: box, frontage, depth, zone, wealth (0 = empty) and capacity per demand type."""
    out = []
    for r in recs(S[T_LOT]):
        n = r[62]
        cap = dict(u('<IH', r, 63 + 6 * i) for i in range(n)) if n < 12 else {}
        out.append(dict(box=tuple(r[19:23]), frontage=r[37], depth=r[38], zone=r[42], wealth=r[43], capacity=cap))
    return out


def report(path):
    S = Save(path)
    D = demand(S)
    value = lambda k: D[k][0] if k in D else 0.0
    print('City population by wealth, and how much of the demand cap is used')
    for name, (now, cap) in RESIDENTS.items():
        a, b = value(now), value(cap)
        print('  %-5s %10.0f of %10.0f  %5.1f%%' % (name, a, b, 100 * a / b if b else 0))
    print('Regional demand bars (-6000 to 6000)')
    for name, k in REGION.items():
        if k in D:
            print('  %-6s %6.0f' % (name, D[k][8]))
    L = lots(S)
    for name, zones in (('Residential', (1, 2, 3)), ('Commercial', (4, 5, 6))):
        z = [l for l in L if l['zone'] in zones]
        empty = [l for l in z if not l['wealth']]
        shapes = collections.Counter('%dx%d' % (l['frontage'], l['depth']) for l in empty)
        print('%s lots: %d, empty: %d %s' % (name, len(z), len(empty), dict(shapes.most_common(5))))


if __name__ == '__main__':
    report(sys.argv[1])
