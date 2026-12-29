# SimCity 4 city builder

A Claude skill, and a set of plain Python scripts, that writes SimCity 4 cities straight into `.sc4` save files: terrain, rivers, roads, avenues, rail, elevated highways with interchanges, zones and trees. It also reads population, demand bars and demand caps back from a played save.

![Large city generated on an empty tile](docs/metropolis.png)

*Preview drawn by `preview.py` from a generated save. It is not a game screenshot.*

## Read this first
- **Back up your whole region folder.** These scripts write save files. A bad file can crash the game or spoil a city.
- **Try it on a throwaway region first.**
- Cities are generated only on **empty** tiles. The generator refuses a save that already has networks, lots or trees.
- Tested by one player on SimCity 4 Deluxe with NAM Lite 4. Other versions, full NAM and other mods are untested.
- Cities made by the same generator were opened and played. The example files in this package passed the automatic checks but have not been opened in the game yet.

## What it can do
| | |
|---|---|
| Build a city | `example_metropolis.py`, `example_industry.py`, `example_farms.py`, `example_river_city.py` |
| Continue a finished city into the empty tile next to it | `example_neighbour.py` |
| Compare networks on both sides of a border | `borders.py` |
| Shape a whole region from one heightmap, or carve a river across it | `terrain.py`, `river.py` |
| See why a city stopped growing | `demand.py` |
| Change the money of a city already founded | `money.py`, or open `money.html` in a browser (no Python needed) |
| Check and draw a save | `check.py`, `preview.py` |

It does not write buildings, pipes, power lines, subways, bridges or border connections. You place those in the game.

## Use with Claude
Add `simcity4-city-builder.skill` as a skill in Claude, where your plan or organisation allows it. Then send an empty save and describe the city, for example: *"Build an industrial city on this tile and connect it to the neighbour I am attaching."*

## Use without Claude
Python 3 with numpy, scipy and Pillow:

```bash
pip install numpy scipy pillow
cd simcity4-city-builder/scripts
python example_industry.py "City - New City (5).sc4" out.sc4
python check.py out.sc4
python preview.py out.sc4 out.png
```

If every line of `check.py` says `ok`, close the game, replace the original file in the region folder with `out.sc4` (keep the original name) and open it. Drag the networks to the border to create the neighbour connections, then add power and water. Medium and high density do not grow without water.

```bash
python demand.py "City - My City.sc4"      # reads only
```

![City split by a river](docs/river.png)

## How it was made
Built by a player together with Claude (Anthropic), by comparing saves before and after changes in the game. The container format was first documented by the SimCity 4 community, in particular the SC4 Devotion wiki and Simtropolis. Format notes are in `simcity4-city-builder/references/save-format.md`. Corrections are welcome.

## License
Code and documentation: MIT (see `LICENSE`). The files in `assets/` hold network, lot and tree records in the format the game writes; they belong to the game's owners and are not covered by that license.

Unofficial fan project. Not affiliated with or endorsed by Electronic Arts, Maxis or the NAM Team. SimCity is a trademark of Electronic Arts.
