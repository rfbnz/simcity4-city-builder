"""python example_neighbour.py finished_city.sc4 empty_neighbour.sc4 output.sc4

Continues every network of a finished city through the empty tile next to it, at the same positions, and zones industry.
Terrain at the shared border is taken from the finished city, so there is no step."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from borders import arrivals
from city import City
from layouts import grid
from sc4 import Save


def shared_side(a, b):
    """(side of b touching a, side of a touching b, global start of that side of b, tile offset of a relative to b)."""
    (xa, za, ta, _), (xb, zb, tb, _) = Save(a).position(), Save(b).position()
    if xa + ta == xb:
        return 'W', 'E', zb * 64, (za - zb) * 64
    if xb + tb == xa:
        return 'E', 'W', zb * 64, (za - zb) * 64
    if za + ta == zb:
        return 'N', 'S', xb * 64, (xa - xb) * 64
    if zb + tb == za:
        return 'S', 'N', xb * 64, (xa - xb) * 64
    raise ValueError('the two cities are not neighbours')


def copy_border(c, a, mine, theirs, offset):
    """Give the shared border the finished city's heights, blended over 10 tiles."""
    H = Save(a).heights()
    edge = {'W': H[:, 0], 'E': H[:, -1], 'N': H[0], 'S': H[-1]}[theirs]
    for i, h in enumerate(edge):
        p = i + offset
        if 0 <= p <= c.N:
            line = {'W': c.H[p], 'E': c.H[p, ::-1], 'N': c.H[:, p], 'S': c.H[::-1, p]}[mine]
            step = h - line[0]
            for d in range(10):
                line[d] += step * (1 - d / 10)
    c._measure()


def build(finished, base):
    mine, theirs, origin, offset = shared_side(finished, base)
    c = City(base)
    last = c.N - 2
    c.soften(.12)
    copy_border(c, finished, mine, theirs, offset)
    lines = {p - origin: k for p, k in arrivals(finished, theirs, 2).items() if 1 <= p - origin <= last}
    along = mine in 'WE'        # do the continued networks run west-east?
    wide = {p for p, k in lines.items() if k in ('avenue', 'highway') and lines.get(p + 1) == k and lines.get(p - 1) != k}
    for name, draw in (('highway', c.highway), ('avenue', c.avenue)):
        for p in sorted(wide):
            if lines[p] == name:
                for a, b in c.dry_spans(along, p, 1, last):
                    draw(along, p, a, b)
    for p, k in sorted(lines.items()):
        if k == 'rail':
            c.rail(along, p, 1, last)
    for p, k in sorted(lines.items()):
        if k in ('road', 'street'):
            c.road(along, p, 1, last)
    for q in grid({}, 6, last - 1):
        c.road(not along, q, 1, last)
    c.finish_networks(keep_banks=True)
    c.zone_industry(lambda x, z: 9, reach=4, margin=1)
    c.trees()
    return c


if __name__ == '__main__':
    print(build(*sys.argv[1:3]).write(sys.argv[3]))
