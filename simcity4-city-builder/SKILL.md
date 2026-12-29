---
name: simcity4-city-builder
description: Builds and inspects SimCity 4 (Deluxe / Rush Hour) cities by writing .sc4 save files directly - terrain, rivers, roads, avenues, rail, elevated highways with interchanges, zones and trees - and helps plan regions, traffic and demand. Use whenever the user mentions SimCity 4, SC4, a .sc4 file, NAM, region or config.bmp planning, connecting neighbouring cities, demand caps, a city that stopped growing or changing the money of a city, or sends a save or screenshot of the game, even if they only want planning advice.
---

# SimCity 4 city builder

Only the game proves that a save works. The checks here show that a file is coherent, not that the game accepts it. Work in small steps, say what is untested, and ask the user to open, save and reopen.

Answer in the user's language and in game terms (tile, avenue, zone), not in bytes.

## Safety rules
1. Before the first file, ask the user to copy the whole region folder and to try a throwaway region.
2. `City` only accepts an **empty** save. Never replace a city that has been played with a generated one: it erases the user's work.
3. Never overwrite the input. Write to a new path, keep the original file name for delivery, and remember that two saves on the same tile conflict.
4. If `check.py` prints FAIL on a file you generated, do not deliver it. On played cities some checks can fail because of the player's own edits; compare with the original before blaming the tool.
5. If a network piece is missing (`no piece for: ...`), do not invent one: a wrong piece can crash the game. Learn it from a save (see `references/save-format.md`).

## Workflow
1. Get the latest saves of every finished neighbour. Run `borders.py` to list what arrives at each border.
2. Read `references/planning.md`, then draw: start from the neighbours' positions, not from a fixed grid.
3. Copy the closest example and adapt it. Generate, then run `check.py`, `borders.py` against every neighbour, and `preview.py`. Look at the picture.
4. Deliver the save and the picture. Say what is left to the player: dragging networks to the border to create the connection, bridges, power, water, services, budget.
5. Medium and high density need piped water. If only small houses grow, check water first.

```bash
python scripts/example_industry.py empty.sc4 out.sc4
python scripts/check.py out.sc4 && python scripts/preview.py out.sc4 out.png
```

Needs Python 3 with numpy, scipy and Pillow.

## Scripts
| Script | Use |
|---|---|
| `city.py` | `City`: builds a small, medium or large city on an empty save |
| `layouts.py` | `plateau` (level a city, borders fixed, **fills interior water**), `avenue_tee`, `grid` (road positions with 3+3 lots) |
| `example_metropolis.py` | Large mixed city: highways with cloverleaf and T, rail junctions, homes, offices, industry |
| `example_industry.py`, `example_farms.py` | Any tile size |
| `example_river_city.py` | River with networks aligned on both banks |
| `example_neighbour.py` | Continues every network of a finished city through the empty tile next to it |
| `borders.py` | Compares networks on both sides of a border |
| `check.py` | Coherence checks |
| `preview.py` | Draws what is stored in a save |
| `demand.py` | Population, demand bars, demand caps and empty lots of a played save |
| `money.py`, `money.html` | Reads or changes the money of a city already founded; the page does the same in a browser, for a player without Python |
| `unlock.py` | Repairs saves written by tools whose zones never develop |
| `terrain.py` | One heightmap cut into all empty saves of a region, with thumbnails |
| `river.py` | One continuous river across several empty saves |
| `learn.py` | Adds flat network pieces found in a save to `assets/pieces.json.gz` |
| `sc4.py`, `highway_pieces.py` | File format and highway piece rotation |

## Drawing order
terrain → `highway` / `cloverleaf` / `tee` / `diamond` → `avenue` → `rail` → `rail_junction` → `road` → `street` → `reserve` → `finish_networks` → `fill_lots` / `zone_industry` → `trees` → `write`

Each network only sees what was drawn before it; that is how it decides to cross or stop. Coordinates are tiles, x east, z south. Highways and avenues take two tiles (p and p+1). `highway` and `avenue` do not look for water: draw them over `dry_spans(...)`.

Zones: 1-3 residential, 4-6 commercial (low, medium, high), 7 farm, 8-9 industrial (medium, high).

Limits that raise errors or cut a line:
- A diamond needs a road on both sides; no rail inside it. It takes t-3..t+3.
- A T or cloverleaf takes about 14x14 tiles.
- A rail junction needs 3 straight rails on each arm, so keep roads 4 or more tiles away.
- Networks stop on slopes above 4.4 m per tile and below 251.5 m.

## What has been seen in the game
Tested by one player on SimCity 4 Deluxe with NAM Lite 4.
- **Opened and played:** terrain for a whole region; small, medium and large generated cities; roads, avenues, rail, highways with interchanges; residential, commercial, industrial and farm zones that develop; `unlock.py` on a city in progress.
- **Not opened in the game yet:** the exact example files of this package, `example_neighbour.py`, `river.py` in its general form.
- **Never tested:** other game versions, full NAM, other mods.
- **No pieces yet:** curves of avenues and rail, rail T, plain street across avenue or rail, pipes, power lines, subway, buildings, bridges, border connections.
- Starting money cannot be set: on founding, the game replaces it with the amount for the chosen difficulty. Found the city, save, then use `money.py`.
