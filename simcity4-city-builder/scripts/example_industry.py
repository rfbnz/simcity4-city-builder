"""python example_industry.py empty.sc4 output.sc4

High density industry on a small, medium or large tile: one highway, avenues and rails that cross the whole city."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from city import City
from layouts import grid, plateau


def build(base):
    c = City(base)
    plateau(c, ramp=8 if c.N == 64 else 16)
    N, last = c.N, c.N - 2
    blocks = range(0, N, 64)
    highway = N // 2 - 8
    avenues = [b + 12 for b in blocks if abs(b + 12 - highway) > 12]
    rails = [b + 45 for b in blocks if abs(b + 45 - highway) > 12]
    for i, j in c.dry_spans(True, highway, 1, last):        # lakes can remain next to the borders
        c.highway(True, highway, i, j)
    for b in blocks:
        c.diamond(True, highway, b + 18)
    for z in avenues:
        for i, j in c.dry_spans(True, z, 1, last):
            c.avenue(True, z, i, j)
    for b in blocks:
        for i, j in c.dry_spans(False, b + 28, 1, last):
            c.avenue(False, b + 28, i, j)
    for z in rails:
        c.rail(True, z, 1, last)
    for b in blocks:
        c.rail(False, b + 45, 1, last)
    for b in blocks:
        for z in rails:
            c.rail_junction(b + 45, z)
    for b in blocks:
        for x in (8, 18, 38, 54):
            c.road(False, b + x, 1, last)
    taken = {highway: 'highway', **{z: 'avenue' for z in avenues}, **{z: 'rail' for z in rails}}
    for z in grid(taken, 5, last - 1):
        c.road(True, z, 1, last)
    c.finish_networks()
    c.zone_industry(lambda x, z: 9, reach=3, margin=1)
    c.trees()
    return c


if __name__ == '__main__':
    print(build(sys.argv[1]).write(sys.argv[2]))
