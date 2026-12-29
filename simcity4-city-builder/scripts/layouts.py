"""Helpers shared by the examples."""
import numpy as np


def plateau(c, target=270.0, ramp=20):
    """Level the inside of a city and spread the climb to its borders over `ramp` tiles. Borders never change.

    This also fills lakes and rivers inside the city. Use City.soften to keep them."""
    N = c.N
    y, x = np.mgrid[0:N + 1, 0:N + 1]
    d = np.minimum.reduce([x, y, N - x, N - y])
    free = (d > 0) & (d < ramp)
    H = np.where(d > 0, target, c.H)
    for _ in range(3000):
        mean = (H[:-2, 1:-1] + H[2:, 1:-1] + H[1:-1, :-2] + H[1:-1, 2:]) / 4
        H[1:-1, 1:-1] = np.where(free[1:-1, 1:-1], mean, H[1:-1, 1:-1])
    c.H = H
    c._measure()


def avenue_tee(c, x, z, missing):
    """Turn the crossing of two avenues at (x, z), its north-west tile, into a T. missing: side without exit, W N E S."""
    side = 'WNES'.index(missing)
    for zz, xx, e in ((z, x, (2, 2, 4, 4)), (z, x + 1, (4, 2, 2, 4)), (z + 1, x, (2, 4, 4, 2)), (z + 1, x + 1, (4, 4, 2, 2))):
        e = list(e)
        e[side] = 0 if e[side] == 2 else e[side]
        c.net['A'][zz, xx] = e


def grid(taken, first, last, step=7):
    """Positions for parallel roads: 6 free tiles between neighbours, 3 next to a rail or highway.

    taken: {position: 'avenue' | 'highway' | 'rail'} lines already decided (avenues and highways use 2 tiles)."""
    out = []
    cursor = first - step
    for p in sorted(taken) + [None]:
        if p is None:
            stop = last + step
        else:
            width = 2 if taken[p] in ('avenue', 'highway') else 1
            side = taken[p] in ('rail', 'highway')      # road, 3 lots, rail, 3 lots, road
            stop = p - 4 if side else p
        q = cursor + step
        while q <= min(last, stop - 4):
            out.append(q)
            q += step
        if p is not None:
            cursor = p + width - 1
            if side:
                out += [p - 4, p + width + 3]
                cursor = p + width + 3
    return sorted({q for q in out if first <= q <= last})
