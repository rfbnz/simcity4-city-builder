"""python example_farms.py empty.sc4 output.sc4

Farms on a small, medium or large tile: blocks of about 8 x 9 tiles, room for one farmhouse each. Gentle hills stay."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from city import City


def build(base):
    c = City(base)
    c.soften(.25)
    last = c.N - 2
    middle = c.N // 2 - 1
    for a, b in c.dry_spans(True, middle, 1, last):       # stops at rivers
        c.avenue(True, middle, a, b)
    for x in range(6, last, 10):
        c.road(False, x, 1, last)
    for z in range(5, last, 9):
        if abs(z - c.N // 2) > 4:
            c.road(True, z, 1, last)
    c.finish_networks(keep_banks=True)
    c.zone_industry(lambda x, z: 7, reach=6, margin=1)
    c.trees()
    return c


if __name__ == '__main__':
    print(build(sys.argv[1]).write(sys.argv[2]))
