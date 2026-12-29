"""python example_river_city.py empty.sc4 output.sc4

City split by a river: avenues and roads stop aligned on both banks so the player can drag the bridges.
Homes and offices west of the water, industry east of it."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from city import City
from layouts import grid, plateau
from river import carve


def build(base):
    c = City(base)
    N, last = c.N, c.N - 2
    plateau(c, ramp=8 if N == 64 else 16)
    course = [(N * .55, -20), (N * .55, 0), (N * .62, N * .3), (N * .52, N * .6), (N * .58, N), (N * .58, N + 20)]
    c.H = carve(c.H, course, half_width=4 if N == 64 else 6)
    c._measure()
    middle = [np.where(c.H[z] < 250)[0].mean() for z in range(N + 1)]
    avenues = {z: 'avenue' for z in range(11, last, 42)}
    for z in avenues:
        for a, b in c.dry_spans(True, z, 1, last):
            c.avenue(True, z, a, b)
    c.avenue(False, N // 4, 1, last)
    for x in range(6, last, 12):
        if not -4 < x - N // 4 < 5:
            c.road(False, x, 1, last)
    for z in grid(avenues, 4, last - 1):
        c.road(True, z, 1, last)
    c.finish_networks(keep_banks=True)
    c.fill_lots(lambda x, z, side: 0 if x > middle[int(z)] else 6 if abs(x - N // 4) < 7 else 3)
    c.zone_industry(lambda x, z: 9 if x > middle[z] else 0, reach=3, margin=1)
    c.trees()
    return c


if __name__ == '__main__':
    print(build(sys.argv[1]).write(sys.argv[2]))
