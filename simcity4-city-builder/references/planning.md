# Planning notes

Items marked (seen) were observed by one player in one region with NAM Lite. Take them as experience, not as rules of the engine.

## Blocks
- Homes and shops need a road, street or avenue in front of the lot. Highways, rail and subway give no access. Industry also develops when it only touches rail (seen).
- Use **road, 3 lots, 3 lots, road**: 6 free tiles between parallel roads. Next to rail or a highway: road, 3 lots, rail, 3 lots, road. `layouts.grid` returns those positions.
- Lots 1 wide and 4 deep stayed empty: none of about 7,000 developed lots in two cities had that shape (seen). 2x4 lots did develop in one city, always high density and low wealth, and did not in another where water supply was not confirmed. Depth 3 is the safe choice.
- Farms: blocks of about 8x9 tiles, few roads, far from industry and busy roads.
- Prefer roads to plain streets for through traffic. Avoid parallel avenues a few tiles apart; 20 or more tiles between them is enough.

## Region
- Every network should meet the neighbour's at the same position, roads included. Run `borders.py` before drawing and again after writing.
- Every city is a passage to the next one: highways, avenues and rail should cross it from end to end.
- Draw the whole region's network before cutting it into cities.
- Commuter loops: three or more cities connected in a ring can keep workers travelling in circles without reaching a job. A sign is heavy traffic leaving by one border and returning by another. Check whether the user's NAM version includes a fix.
- Keep rivers; align the networks on both banks and let the player build the bridges.
- Use one heightmap for the region, so borders have no steps. Water level 250 m, default ground 270 m.

## When a city stops growing
Check in this order. `demand.py` answers most of it from the save.
1. **Water**: medium and high density do not grow without it.
2. **Demand**: it is regional and separate for each wealth and job type. Too many offices stop growing while industry is in demand, and the reverse (seen).
3. **Demand cap**: a limit per city and per type. Near the cap the bar shrinks to zero. Parks and rewards raise the residential cap; neighbour connections raise commercial and industrial caps.
4. **Desirability and travel time** for the wealth level that has demand.
5. **Building size**: large buildings appear as population grows; a new city starts with small ones.
6. **Empty lots of the wrong shape**, or zones locked by a tool (`unlock.py`).

High tech is not a zone: demand decides. Players favour it with higher taxes on dirty and manufacturing industry, education, and low pollution.
