"""Reads and writes .sc4 saves (DBPF + QFS + CRC). Needs only the standard library and numpy."""
import struct, collections
import numpy as np
G = 0x299B2D1B
TERR = 0xE98F9525
T_LOT, T_TEXTURE, T_FLORA = (0xC9BD5D4A, 0xC97F987C, 0xA9C05C85)
T_NET, T_NET3D, T_SUBWAY = (0xC9C05C6E, 0x49C1A034, 0xCA16374F)
T_INDEX, T_NET_INDEX, T_CLASS_COUNTS = (0x098F964D, 0x6A0F82B2, 0x499B23FE)
T_LOT_MAP, T_GRID8, T_ZONE_GRID, T_ZONE_COUNTS, T_POWER = (0x498F9B01, 0x49B9E602, 0x49B9E603, 0x298F9B2D, 0x0990C005)
K_DIR = (0xE86B1EEF, 0xE86B1EEF, 0x286B1F03)
K_REGION = (0xCA027EDB, 0xCA027EE1, 0)
K_NAME = (0x8990C372, G, 0)
K_HEIGHT = (0xA9DD6FF4, TERR, 1)
K_HEIGHT_RANGE = (0x8A91E7E3, TERR, 3)
u = struct.unpack_from
p4 = lambda *a: struct.pack('<%dI' % len(a), *a)
pf = lambda *a: struct.pack('<%df' % len(a), *a)
_T = []
for _i in range(256):
    _c = _i << 24
    for _ in range(8):
        _c = (_c << 1 ^ (0x04C11DB7 if _c >> 31 else 0)) & 0xffffffff
    _T.append(_c)

def crc(x):
    """CRC-32/MPEG-2; the game only considers the first 250,000 bytes."""
    c = 0xffffffff
    for y in x[:250000]:
        c = c << 8 & 0xffffffff ^ _T[c >> 24 ^ y]
    return c

def seal(r):
    """Refresh size and CRC of a record."""
    r = bytes(r)
    return p4(len(r), crc(r[8:])) + r[8:]

def recs(d):
    o = 0
    while o < len(d):
        s = u('<I', d, o)[0]
        yield d[o:o + s]
        o += s

def qfs(d):
    n = int.from_bytes(d[2:5], 'big')
    i = 5 if d[0] == 0x10 else 8
    o = bytearray()
    while i < len(d):
        c = d[i]
        if c < 0x80:
            p = c & 3
            l = ((c & 0x1c) >> 2) + 3
            f = ((c & 0x60) << 3) + d[i + 1] + 1
            i += 2
        elif c < 0xc0:
            p = d[i + 1] >> 6
            l = (c & 0x3f) + 4
            f = ((d[i + 1] & 0x3f) << 8) + d[i + 2] + 1
            i += 3
        elif c < 0xe0:
            p = c & 3
            l = ((c & 0x0c) << 6) + d[i + 3] + 5
            f = ((c & 0x10) << 12) + (d[i + 1] << 8) + d[i + 2] + 1
            i += 4
        elif c < 0xfc:
            p = ((c & 0x1f) << 2) + 4
            l = f = 0
            i += 1
        else:
            p = c & 3
            l = f = 0
            i += 1
        o += d[i:i + p]
        i += p
        for _ in range(l):
            o.append(o[-f])
        if c >= 0xfc:
            break
    if len(o) != n:
        raise ValueError('QFS: unexpected size')
    return bytes(o)

def compress(d):
    d = bytes(d)
    o = bytearray(b'\x10\xfb' + len(d).to_bytes(3, 'big'))
    H = {}
    i = lit = 0
    while i < len(d):
        k = d[i:i + 4]
        j = H.get(k)
        H[k] = i
        l = 0
        if j is not None and i - j <= 16384:
            while l < 67 and i + l < len(d) and (d[j + l] == d[i + l]):
                l += 1
        if l >= 4:
            while i - lit >= 4:
                n = min(112, (i - lit) // 4 * 4)
                o.append(0xE0 + (n >> 2) - 1)
                o += d[lit:lit + n]
                lit += n
            p = i - lit
            f = i - j - 1
            o += bytes([0x80 | l - 4, p << 6 | f >> 8, f & 255]) + d[lit:i]
            i += l
            lit = i
        else:
            i += 1
    while len(d) - lit >= 4:
        n = min(112, (len(d) - lit) // 4 * 4)
        o.append(0xE0 + (n >> 2) - 1)
        o += d[lit:lit + n]
        lit += n
    o.append(0xFC | len(d) - lit)
    o += d[lit:]
    return p4(len(o) + 4) + bytes(o)

class Save:

    def __init__(s, path):
        s.b = open(path, 'rb').read()
        if s.b[:4] != b'DBPF':
            raise ValueError('not a DBPF save')
        n, off, _ = u('<III', s.b, 36)
        E = [u('<5I', s.b, off + 20 * i) for i in range(n)]
        comp = set()
        for t, g, i, o, sz in E:
            if (t, g, i) == K_DIR:
                comp = {u('<3I', s.b, o + 16 * k) for k in range(sz // 16)}
        s.R = {}
        for t, g, i, o, sz in E:
            r = s.b[o:o + sz]
            c = (t, g, i) in comp
            s.R[t, g, i] = (qfs(r[4:]) if c else r, c, o, sz)
        s.changed = {}
        s.extra = {}

    def __getitem__(s, k):
        k = k if isinstance(k, tuple) else (k, G, 0)
        return s.changed[k] if k in s.changed else s.R[k][0] if k in s.R else s.extra.get(k, b'')

    def __setitem__(s, k, v):
        k = k if isinstance(k, tuple) else (k, G, 0)
        (s.changed if k in s.R else s.extra)[k] = bytes(v)
    # x, z, width, height (in 64-tile blocks)

    def position(s):
        return u('<4I', s[K_REGION], 4)

    def heights(s):
        t = np.frombuffer(s[K_HEIGHT], '<f4', offset=2)
        n = int(round(len(t) ** 0.5))
        return t.reshape(n, n).astype(float)

    def set_heights(s, H):
        h = np.asarray(H).astype('<f4')
        d = s[K_HEIGHT]
        assert len(d) == 2 + 4 * h.size
        s[K_HEIGHT] = d[:2] + h.tobytes()
        for i, e in ((0x64, h[:, 0]), (0x65, h[0]), (0x66, h[:, -1]), (0x67, h[-1])):
            k = (0xA9DD6FF4, TERR, i)
            s[k] = s[k][:6] + e.tobytes()
        f = bytearray(s[K_HEIGHT_RANGE])
        struct.pack_into('<2f', f, 14, float(h.min()), float(h.max()))
        s[K_HEIGHT_RANGE] = f

    def count_classes(s):
        """Class record: type -> number of records. It must match the contents."""
        c = collections.Counter()
        for k in list(s.R) + list(s.extra):
            if k[1] == G and k[0] != T_CLASS_COUNTS:
                n = sum((1 for _ in recs(s[k])))
                if n:
                    c[k[0]] = n
        s[T_CLASS_COUNTS] = p4(1, len(c), sum(c.values())) + b''.join((p4(*a) for a in sorted(c.items())))

    def write(s, target):
        s.extra = {k: v for k, v in s.extra.items() if v}
        s.count_classes()
        dr = b''.join((p4(*k, len(s[k])) for k, v in s.R.items() if v[1]))
        out = bytearray(s.b[:96])
        idx = bytearray()
        n = 0
        for k, (d, c, o, sz) in s.R.items():
            raw = dr if k == K_DIR else s.b[o:o + sz] if k not in s.changed else compress(s.changed[k]) if c else s.changed[k]
            idx += p4(*k, len(out), len(raw))
            out += raw
            n += 1
        for k, raw in s.extra.items():
            idx += p4(*k, len(out), len(raw))
            out += raw
            n += 1
        struct.pack_into('<III', out, 36, n, len(out), len(idx))
        struct.pack_into('<III', out, 48, 0, 0, 0)
        out += idx
        open(target, 'wb').write(out)

def read_index(d):
    """Spatial index: 192x192 cells; cell = 64 + tile//4."""
    o = 38
    n = u('<I', d, o)[0]
    o += 4
    C = []
    for _ in range(n):
        m = u('<I', d, o)[0]
        o += 4
        col = []
        for _ in range(m):
            c = u('<I', d, o)[0]
            o += 4
            col.append([u('<II', d, o + 8 * q) for q in range(c)])
            o += 8 * c
        C.append(col)
    return C

def build_index(d, C):
    r = bytearray(d[:42])
    for col in C:
        r += p4(len(col))
        for q in col:
            r += p4(len(q)) + b''.join((p4(*a) for a in q))
    return seal(r)

def read_networks(S):
    """Network index: [(tile, pointer, type, blocks, tail)], rest (intersection controllers)."""
    I = S[T_NET_INDEX]
    n = u('<I', I, 18)[0]
    o = 22
    L = []
    P = {(u('<I', r, 8)[0], t) for t in (T_NET, T_NET3D, T_SUBWAY, 0xCA15ED6B) for r in recs(S[t])}
    # loose upper bound for the tile number
    nq = len(S[K_HEIGHT])
    ok = lambda o: o + 16 <= len(I) and u('<II', I, o + 4) in P and (u('<I', I, o)[0] < nq) and (u('<I', I, o + 12)[0] <= 40)
    for q in range(n):
        t, p, ty, k = u('<4I', I, o)
        o += 16
        B = []
        for _ in range(k):
            m = u('<I', I, o + 4)[0]
            B.append(I[o + 8:o + 8 + 8 * m])
            o += 8 + 8 * m
        a = o
        if q < n - 1:
            o += 8
            while not (ok(o) and u('<I', I, o)[0] >= t):
                o += 1
        else:
            o += 4 + 8 * u('<I', I, o)[0] + 87 if k else 71
        L.append((t, p, ty, B, I[a:o]))
    return (L, I[o:])

def zone_grid(S):
    """Zone grid [z][x]. 1-3 residential, 4-6 commercial, 7 farm, 8-9 industrial, 14 landfill, 15 civic."""
    r = [r for r in recs(S[T_ZONE_GRID]) if r[19:23].hex() == '00008041'][0]
    n = int(round((len(r) - 55) ** 0.5))
    return np.frombuffer(r[55:], 'u1').reshape(n, n).T
