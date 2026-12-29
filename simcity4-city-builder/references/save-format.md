# Notes on the .sc4 format

What these scripts rely on. Much of the container format was first documented by the SimCity 4 community (SC4 Devotion wiki, Simtropolis). The rest comes from comparing saves before and after a change in the game. Unmarked items were checked in saves; items marked (guess) were not confirmed.

DBPF container; blocks compressed with QFS (4 size bytes before) are listed in the DIR block. City blocks use group 299B2D1B. Every record is `size u32, crc u32, pointer u32, ...`. CRC-32/MPEG-2 over the bytes from 8 on, only the first 250,000. The pointer is a unique identity used by other blocks.

## Blocks
| Type | Contents |
|---|---|
| A9DD6FF4 / E98F9525 / 1 | Heights: 2 bytes + (n+1)² floats, [z][x]. Instances 64 W, 65 N, 66 E, 67 S (hex) repeat the borders |
| 8A91E7E3 | Lowest and highest ground at bytes 14 and 18 |
| 499B23FE | Record count per type, plus the total. Must match |
| 098F964D | Spatial index, 192x192 cells, cell = 64 + tile//4, lists of (pointer, type) |
| A9C05C85 | Trees: cell at 24, x y z at 52, rotation at 73 |
| C9C05C6E / 49C1A034 / CA16374F | Flat networks / 3D networks (highways) / subway |
| 6A0F82B2 | Network index: tile, pointer, type, path blocks, tail; then intersection controllers (81 bytes) |
| E9A6CD3B | Network list, 14 bytes per item. Clean it too when removing a network from a played city |
| C9BD5D4A / C97F987C | Lots / ground textures |
| 498F9B01 | Tile to lot, [x][z] |
| 49B9E603, id 00008041 | Zone of each tile, [x][z], from byte 55 |
| 298F9B2D | Tiles per zone, from byte 22 |
| 49B9E602 id 86BCD549 and 0990C005 | Power reach: zones plus 2 tiles around |
| 49B9E602 key 0100TTTT, 49B9E604 key 0600TTTT | Available land per 4x4 cell and demand type, in tiles and in capacity. At zero the block never develops |
| CA027EDB | Region view: position (x, z) and size in blocks of 64 |
| 8A2482B9 | PNG thumbnails: 0 picture, 4 transport view, 2 and 6 outline |
| E990BE01 | Money: the same int64 at bytes 14 and 22 |
| 2990BFF2 | List (index, pointer) of the demand records in 8990C12D |

## Flat network (231 bytes, no extra property)
Centre at 49; 4 vertices of 24 bytes at 61 (x y z u v colour) in the order NW, SW, SE, NE; texture at 157; rotation at 166; number of extra networks at 169; network at 170; links W N E S at 171; extra networks, 5 bytes each, at 175; box x0 x1 y0 y1 z0 z1 at 179+5n. If the u32 at 32 is 1 there are 20 bytes of property before the centre.

Networks: 0 road, 1 rail, 2 elevated highway, 3 street, 6 avenue, 7 subway, 8 elevated rail, 9 monorail, 10 one-way, 12 ground highway. Links: 0 none, 2 straight, 4 other half of the avenue, 1 and 3 diagonal, 17, 19 and 58 rail junction curves.

Network vertices must match the terrain; level the cross-section first.

## Elevated highway
Rotating 90° clockwise: rotation +1; mirrored piece (bit 0x80) rotation -1; links [i] = old[i-1]; uv depends only on the rotation (table in `highway_pieces.py`). Checked against pairs written by the game.

## Lots
Box at 19..22, road tile at 23, frontage and depth at 37 and 38, orientation at 39 (0 N, 1 E, 2 S, 3 W), state at 41, zone at 42, wealth at 43 (0 = empty), Julian date at 44, number of capacities at 62 and pairs (type u32, amount u16) from 63. The last byte is a 0-99 number the game draws for each lot.

## Demand
In each 8990C12D record: index at 14, value at 18, demand bar at 50 (-6000 to 6000).
- 1010 / 1020 / 1030: city residents by wealth; 1810 / 1820 / 1830: their caps.
- 3b20 / 3b30: office caps; 4900 / 4a00 / 4b00 / 4c00: industrial caps (guess).
- Prefix 2 (21010, 23320...): the whole region.
- The bar cannot exceed 6000 x (1 - used / cap). This matched one city closely.

## Learning a new piece
1. Ask for a small paused save with the piece built.
2. `python scripts/learn.py save.sc4 x0 z0 x1 z1` lists the flat pieces in that rectangle; add `--write` to store them.
3. Generate a small city that uses the piece, check it, and open it in the game before relying on it.
