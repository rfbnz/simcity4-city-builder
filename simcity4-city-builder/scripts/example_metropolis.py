"""python example_metropolis.py empty_large.sc4 output.sc4

Large city (256x256): two W-E highways and one N-S, avenues, rail junctions, homes in the west, offices along the
avenues, industry in the east. Blocks are road, 3 lots, 3 lots, road."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from city import City
from layouts import plateau
AVENUES_WE, RAILS_WE, HIGHWAYS_WE = (39, 97, 171), (72, 160, 190, 228), (116, 212)
AVENUES_NS, RAILS_NS, HIGHWAY_NS = (41, 121, 196), (25, 73, 137, 180, 237), 109
ROADS_WE = (4, 11, 18, 25, 32, 47, 54, 61, 68, 76, 83, 90, 105, 112, 121, 128, 135, 142, 149, 156, 164, 179, 186,
            194, 201, 208, 217, 224, 232, 239, 246, 253)
ROADS_NS = (9, 33, 57, 65, 81, 97, 130, 144, 153, 168, 186, 206, 218, 230, 245)
INDUSTRY_FROM = 188


def zone(x, z, side):
    if x >= INDUSTRY_FROM:
        return 0
    if min(abs(x - a - .5) for a in AVENUES_NS) < 7.6 or min(abs(z - a - .5) for a in HIGHWAYS_WE) < 4:
        return 6        # offices and shops along avenues and highways
    return 3            # high density homes


def build(base):
    c = City(base)
    if c.N != 256:
        raise ValueError('this example needs a large (256x256) empty city')
    plateau(c)
    for z in HIGHWAYS_WE:
        for a, b in c.dry_spans(True, z, 1, 254):       # lakes can remain next to the borders
            c.highway(True, z, a, b)
        for x in (33, 65, 153, 218, 245):
            c.diamond(True, z, x)
    c.highway(False, HIGHWAY_NS, 7, 211)
    c.tee(HIGHWAY_NS, 212, 'N')
    c.cloverleaf(HIGHWAY_NS, 116)
    for z in (11, 25, 54, 83, 142):
        c.diamond(False, HIGHWAY_NS, z)
    for z in AVENUES_WE:
        for a, b in c.dry_spans(True, z, 1, 254):
            c.avenue(True, z, a, b)
    for x in AVENUES_NS:
        for a, b in c.dry_spans(False, x, 1, 255):
            c.avenue(False, x, a, b)
    for z in RAILS_WE:
        c.rail(True, z, 1, 254)
    for x in RAILS_NS:
        c.rail(False, x, 1, 255)
    for x in RAILS_NS:
        for z in RAILS_WE:
            c.rail_junction(x, z)
    for x in ROADS_NS:
        c.road(False, x, 1, 255)
    for z in ROADS_WE:
        c.road(True, z, 1, 254)
    c.finish_networks()
    c.fill_lots(zone)
    c.zone_industry(lambda x, z: 9 if x >= INDUSTRY_FROM else 0, reach=3, margin=1)
    c.trees()
    return c


if __name__ == '__main__':
    print(build(sys.argv[1]).write(sys.argv[2]))
