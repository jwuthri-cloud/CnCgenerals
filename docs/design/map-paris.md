# Map: Paris

Date: 2026-12-11, phase 2 on 2026-12-12. Status: phase 1 (layout, data, greybox) approved; phase 2 (art, look, city placer) done, waiting for review.

Files: `maps/paris/` (made by `tools/make-paris.mjs`, baked by `tools/bake-map.mjs`), the Unity copy under `unity/Assets/StreamingAssets/Maps/paris/`, the greybox `unity/Assets/Rts/Editor/MapGreybox.cs`, the check `test/map-paris.test.ts`.

## 1. Concept

A compressed, recognisable central Paris as a two-player battlefield. The Seine crosses the map from west to east and splits around Île de la Cité and Île Saint-Louis. Stone bridges are the only crossings. Haussmann blocks are solid masses; the boulevards, avenues and quays between them are the lanes. The big open places are the base sites and the resource fields. Each player holds one bank.

The city is damaged and empty: no civilians, no gore, no real brand names or signs. This map does not change the setting of [milestone-1.md](milestone-1.md) section 1 (Kolvara, 2041); see open question 1.

## 2. Scale

| | Paris | spike-crossing |
|---|---|---|
| Size | 160 × 160 tiles | 128 × 128 |
| Passable | 60.3% | 83.7% |
| Path between the two headquarters | 144.8 tiles | 147.4 tiles |
| Resources in the map | 144,000 | 112,000 |
| AI-vs-AI match length (TS build) | mean 13,250 ticks (about 7.4 min), 24 seeds | about 6,500 ticks |

160 tiles is the smallest size that fits a readable street grid: a block is 10 × 8 tiles, a street 3 tiles, a boulevard 5 to 6 tiles. The tools take any size up to 1024; nothing in the game is tuned to 128. One tile stands for about 40 m, so the city is squeezed: Étoile to Île Saint-Louis is about 4.5 km real and 120 tiles here.

**Orientation.** The game camera looks along +z, so tile y grows to the north. Rows 0 to 79 are the left bank (south), rows 80 to 159 the right bank (north). East is +x. The Unity top-down picture is therefore a true north-up map of Paris, not a mirror image.

## 3. Layout sketch

North is up. One character = 2 × 4 tiles. `#` blocks and set pieces, `~` Seine, `=` bridge decks, `.` open places, blank = streets. `0` and `1` the headquarters, `$` resource nodes, `A` Arc de Triomphe, `O` obelisk and fountains, `N` Notre-Dame, `I` Invalides dome, `E` Eiffel Tower.

```text
#####  ##### #####  ##### #####  ##### #####  ##### #####  ##### #####  ##### ##
##......................  #####  ##### #####  ##### #####  ##### #####  ##### ##
  ......................
##......1...$.......$...  #####  ##### #####  ##### #####  ##### #####  ##### ##
##......................
##......................
##.....$................  #####  ##### #####  ##### #####  ......#####  ##### ##
  .......................                                  ......
#####  ####  ##....#A#... ####    ###  #####  ####  ####   ......####   ####  ##
#####  ##### ###......... ####    #### #####  ##### #####  ##### #####  ##### ##
                 .......
#####  ##### ####   ##### ##       ...............  ####   ####  ####   ####  ##
#####  ##### ####    #### ####     ...............  #####  ##### #####  ##### ##
                                   ..##......$....
#####  ##### ####    #### ####    #..#O...........  #####  ##### #####  ##### ##
#####  ####  ####    ###  ####    #........
                                                ====                 ===
                 ===          ====         ~~~~~====~~~~~~~~~~~~~~~~~===~~~~~~~~
~~~~~~~~~~~~~~~~~===~~~~~~~~~~====~~~~~~~~~~~~..====$........~~~.....===....~~~~
~~~~~~~~~~~~~~~~~===~~~~~~~~~~====~~~~~~~~~~~~.........##N#.=====..########.~~~~
~~~~~~~~~~~~~~~~~===~~~~~~~~~~====~~~~~~~~~~~~.........####.=====..########.~~~~
~~~~~~~~~~~~~~~~~===~~~~~~~~~~====~~~~~~~~~~~~..====$........~~~.....===....~~~~
                 ===          ====         ~~~~~====~~~~~~~~~~~~~~~~~===~~~~~~~~
                                   ........     ====                 ===
#####  ####  ####    ###  ####    #...............  ####   ####  ####   ####  ##
#####  ##### ####    #### ####    #..#I...........  #####  ##### #####  ##### ##
                                   ..........$....
#####  ##### ####    #### ####     ...............  #####  ##### #####  ##### ##
#####  ##### ####   ##### ##      #                 ####   ####  ####   ####  ##
                 .......
#####  ##### ###......... ####    #### #####  ##### #####  ##### #####  ##### ##
#####  ####  ##....#E#... ####    ###  #####  ####  ####   ......####   ####  ##
##....................... #####  ####  #####  ####  ####   ......####   ####  ##
##.....$................  #####  ##### #####  ##### #####  ......#####  ##### ##
  ......................
##......0...............  #####  ####  #####  ####  ####   ####  #####  ####  ##
##..........$.......$...  #####  ##### #####  ##### #####  ##### #####  ##### ##
  ......................
##......................  #####  ##### #####  ##### #####  ##### #####  ##### ##
#####  ##### #####  ##### #####  ##### #####  ##### #####  ##### #####  ##### ##
```

Pictures (Unity greybox, made by `MapGreybox.Paris`): [top-down](map-paris/greybox-top-down.png), [game camera over Île de la Cité](map-paris/greybox-game-cite.png), [high overview](map-paris/greybox-game-overview.png), and the [browser build watching a match](map-paris/browser-watch.jpg).

### Named places

| Left bank (player 0) | Right bank (player 1, its mirror) | Role |
|---|---|---|
| Champ de Mars | Place de l'Étoile and the 16e edge | Base site |
| Eiffel Tower, at the river end of the base site | Arc de Triomphe, in Place de l'Étoile | Home set piece |
| Avenue Gustave-Eiffel, base to Pont d'Iéna | Avenue d'Iéna | West lane |
| Avenue de la Motte-Picquet (diagonal) | Champs-Élysées (diagonal) | Base to forward field |
| Esplanade des Invalides, with the dome | Place de la Concorde and the Tuileries, with the obelisk | Forward field |
| Avenue Bosquet, to Pont Alexandre III | Avenue Montaigne | Centre lane |
| Boulevard du Montparnasse | Grands Boulevards | Back lane, east-west |
| Boulevard Saint-Germain | Rue de Rivoli | Front lane, east-west |
| Boulevard Saint-Michel, to Pont Neuf | Boulevard de Sébastopol | East lane to Île de la Cité |
| Rue du Cardinal-Lemoine, to Pont Marie | Rue Saint-Antoine | Far-east lane to Île Saint-Louis |
| Luxembourg gardens | Palais-Royal gardens | Open ground, no resource |
| Quai (south) | Quai (north) | Riverside lane, 5 tiles |

Île de la Cité (Notre-Dame at its east end, an open parvis to the west) and Île Saint-Louis (one block ringed by a street) lie across the axis and belong to both.

## 4. Player starts

Player 0: headquarters at tile (14, 14), Champ de Mars. Player 1: (14, 142), Étoile. Each base site is a flat open area of 44 × 28 tiles plus the round place with the home set piece, enough for a full base. Both start in the west; the shared ground is the river and the east half.

## 5. Resources

Per player, the same as spike-crossing at home, plus two contested fields:

| Node | Player 0 tile | Amount | Path from own HQ |
|---|---|---|---|
| Near 1 | (25, 14) | 12,000 | 10.8 |
| Near 2 | (14, 25) | 12,000 | 9.4 |
| Far, in the base site | (41, 12) | 12,000 | 27.6 |
| Forward field (Esplanade / Tuileries) | (90, 52) | 16,000 | 89.4 |
| Île de la Cité, own side of the parvis | (104, 75) | 20,000 | 114.4 |

Player 1 has the mirror of each (y → 159 − y). The enemy's Cité node is 122.8 from your HQ, 8.4 more than your own: the island is truly contested.

## 6. Chokepoints

Five bridges, the only ways over the Seine. Two tiles of each deck are parapets (impassable), so the passable width is the deck minus 2.

| Bridge | Passable width | From | Path from own HQ to its near end | Role |
|---|---|---|---|---|
| Pont d'Iéna | 4 | Eiffel Tower ↔ Avenue d'Iéna | 64.8 | Shortest crossing, base to base. Narrow: a rush lane that a few defences hold |
| Pont Alexandre III | 6 | Esplanade des Invalides ↔ Concorde | 80.4 | The main battle bridge between the two forward fields |
| Pont Neuf (two decks) | 4 | Bd Saint-Michel ↔ Île de la Cité ↔ Bd de Sébastopol | 105.8 | The way to the island nodes; the island is a stepping stone |
| Pont Marie (two decks) | 4 | Rue du Cardinal-Lemoine ↔ Île Saint-Louis ↔ Rue Saint-Antoine | 146.8 | The long flank |
| Pont Saint-Louis | 4 | Île de la Cité ↔ Île Saint-Louis | 136.6 | Joins the two island routes |

On the islands the passages beside Notre-Dame and around the Saint-Louis block are 3 to 4 tiles wide: more chokepoints inside the middle.

On the banks the street grid is porous (3-tile streets every 13 tiles), so an army can always flank on land; the river is the real wall. This is the reverse of spike-crossing, where ridges shape the land and the river has three wide fords.

## 7. Landmarks and capture points

Every set piece is impassable, so nothing can be built on it (the simulation only builds on passable tiles). The two banks get equal footprints, so the set pieces do not break the symmetry.

| Set piece | Footprint | Tiles (x, y, w, h) | Architecture |
|---|---|---|---|
| Eiffel Tower | 5 × 5 | 38, 32, 5, 5 | 1889, Gustave Eiffel (died 1923): public domain. **No night lighting show** |
| Arc de Triomphe | 5 × 5 | 38, 123, 5, 5 | 1836: public domain |
| Invalides dome | 5 × 5 | 74, 54, 5, 5 | 1706, Hardouin-Mansart: public domain |
| Obelisk and fountains (Place de la Concorde) | 5 × 5 | 74, 101, 5, 5 | Obelisk about 1250 BC, fountains 1840: public domain. Added as the dome's mirror |
| Notre-Dame | 9 × 6 | 110, 77, 9, 6 | Medieval, spire to the 1859 design: public domain |

Not in the map: the Louvre pyramid, Centre Pompidou, Grande Arche, Palais de Chaillot (1937, its architects' rights still run) and any lighting show. The Louvre palace itself is old enough, but it is not a set piece here; on the right bank it is ordinary blocks.

**Capture points (design section 3.7).** `entities.json` (and so `map.json`) has them as `points`; `layout.json` lists them too, for the greybox. A point sits at the foot of its landmark, because the landmark itself is impassable:

| Point | Player 0 side | Player 1 side | Rule of 3.7 |
|---|---|---|---|
| Pump Station | (36, 28), foot of the Eiffel Tower | (36, 131), foot of the Arc | 1 near each base: 22.6 tiles from the headquarters' centre, inside the computer player's 25-tile reach for its first capture (`CAPTURE_REACH`, src/ai/brain.ts); the first plan, (44, 30), was 31 tiles out and no AI took it |
| Radar Mast | (82, 56), Invalides dome | (82, 103), obelisk | 1 in the middle of each half. A dome and an obelisk are the high points; 14 tiles of sight there cover Pont Alexandre III |
| Pump Station | (114, 75), Notre-Dame south | (114, 84), Notre-Dame north | 1 in the middle of each half, both on Île de la Cité |

Notre-Dame itself is the map's centrepiece and not a point.

**Oil seeps (design section 3.10).** 2 per side and 2 on the islands, mirrored like the points:

| Seep | Player 0 side | Player 1 side |
|---|---|---|
| Base site | (22, 18) and (18, 22), 8 and 4 tiles off the headquarters' corner, as on spike-crossing | (22, 141) and (18, 137) |
| Île Saint-Louis | (131, 74), south of its block | (131, 85), north of it |

## 8. Fairness

- **Mirror symmetry.** Only the left bank is drawn; the right bank is its exact mirror across the river (row y equals row 159 − y). This holds for heights, passable tiles, starts, nodes, set pieces and planned capture points. `make-paris.mjs` throws when a tile breaks it, and `test/map-paris.test.ts` checks the baked map.
- **Bent geography.** Real Paris is not symmetric; the map gives each bank the same thing. The Seine runs straight east-west; Champ de Mars mirrors Étoile, the Esplanade mirrors Concorde, the Eiffel Tower is moved inland to mirror the Arc, the obelisk gets the dome's footprint.
- **Equal distances.** Every node, bridge and set piece is the same path length from each headquarters (sections 5 and 6, measured with the bake's own path costs from mirrored tiles of the two footprints).
- **Matches.** 24 AI-vs-AI matches in the TypeScript build (seeds 1 to 4 and 10 to 29): player 0 won 11, player 1 won 13, all by elimination. Seed 4 gives the same result in the Unity C# port: winner 0, elimination, 12,082 ticks, hash 1247910024.
- **What mirror symmetry does not settle.** The simulation steps players in order, and a mirror swaps turning directions; the match results show no lean. A second check after the AI learns capture points is worth doing.

## 9. Heights and the passable rule

Streets, squares, bridge decks and island ground are at height 100, the river bed at 32 (water level 48). A block rises in rings: its edge ring at 107 (7 above the street, so the street beside it stays passable), each ring inside 9 higher. So every block tile with an inner neighbour is impassable, and no walkable pocket forms on a roof. Block corners stay passable: the chamfered corner of a Haussmann block. The quay edge is a 1-tile impassable wall.

## 10. How the builds choose a map

- Browser: `play.html?map=paris` (the option already existed, `src/web/play-options.ts`). Default still `spike-crossing`.
- Unity: `MatchBoot` has a new Inspector field `map`, default `MatchConfig.DEFAULT_MAP` (`spike-crossing`). The round, the oracle and the play tests do not use it and still run spike-crossing.
- `tools/unity/sync-assets.mjs` now lists `paris`. Note: the tool already stops on an unrelated check (`UNIT_MODEL_IDS names 5 model(s), not 8`), so the Paris files were copied by hand, the same four files it copies.
- In the Unity match today, `MapShape` and `PropsView` read Paris like any map: blocks become crag ridges in the desert look. The Paris look is phase 2.

## 11. Greybox

`Rts.Editor.MapGreybox.Paris` (batch: `-executeMethod Rts.Editor.MapGreybox.Paris`) reads `maps/paris/layout.json` and `map.json`, builds blocks as cream boxes with zinc-grey roofs, the river, bridges as flat decks, labelled placeholder landmarks, HQ, node and capture-point markers, and writes `Report/paris/*.png`. It also loads Paris through the game's own `MatchApp` and runs the C# match of seed 4. It saves `Assets/Rts/Generated/Scenes/ParisGreybox.unity` (generated, not committed) for a look in the editor.

## 12. Art for phase 2

Made with Codex (`gpt-6.3-astra`) in Blender, ledger licence `own`, one kit per Art session:

1. **Haussmann kit.** Facade module (5 to 6 floors, cream limestone, wrought-iron balconies on floors 2 and 5), corner module with the chamfered corner, ground-floor shopfront module (awnings, shutters, blank signboards, no text), zinc mansard roof with dormers and chimney stacks, a gable end. Damaged variants: shell hole, burnt floor, a collapsed corner with rubble.
2. **River kit.** Stone quay wall with steps and mooring rings, upper and lower quay, stone arch bridge in 3 spans (Pont Neuf type, with round bastions), a single-span decorated iron-and-stone bridge (Alexandre III type, without its real statues), a plain footbridge for Pont Saint-Louis (not a copy of the 1970 bridge), parapets and lamp posts.
3. **Street kit.** Plane trees (full, shell-stripped, fallen), cast-iron street lamps, benches, kiosk (no brands or posters), bollards, metro-style entrance railings (generic, not the real Guimard design), wrecked cars (3 generic shapes, no badges), barricades, sandbags, craters.
4. **Landmarks.** Eiffel Tower, Arc de Triomphe, Invalides dome, Notre-Dame, the Concorde obelisk and fountains: each with a damaged state, sized to its footprint (5 × 5 or 9 × 6 tiles), readable from the game camera.
5. **Ground and look.** Textures for asphalt, cobbles, gravel (Champ de Mars, Tuileries), lawn, limestone; a Paris lighting and colour profile: grey-blue overcast sky, soft sun, limestone cream, zinc grey, river green-grey. It is chosen by map name, so the desert look stays on spike-crossing.
6. **Engine work.** A map-look switch in `MatchBoot`/`MapShape` by map name, and a city placer that puts the kit on the `b` tiles of `layout.json` and the set pieces on their footprints. Eng, not Art; it touches files the building-hookup and superweapon sessions may also touch, so it should wait for them.

### Phase 2 as built

- **Kits** (34 models, all by Codex `gpt-6.3-astra`, ledger licence `own`): Haussmann buildings (8,
  [codex-paris-haussmann](../art/codex-paris-haussmann/README.md)), river (7, [codex-paris-river](../art/codex-paris-river/README.md)),
  street props (14, [codex-paris-street](../art/codex-paris-street/README.md)), landmarks (5,
  [codex-paris-landmarks](../art/codex-paris-landmarks/README.md)). Shared plan: [paris-kit-plan.md](../art/briefs/paris-kit-plan.md).
  The plane trees (revision 3) use about 300 leaf cards each, cut out by a PNG alpha mask (glTF `MASK`, cutoff 0.5), so the
  crowns have open, broken edges and cast dappled shadows. The city view still builds in about 0.2 s in the editor.
- **City placer** (`unity/Assets/Rts/Game/CityView.cs`): reads `layout.json` (copied next to the map files under
  StreamingAssets) and places 5,623 pieces by rule: corners and facades on every street-facing block edge, roofs inside,
  quay walls and corners on the river, one bridge per deck, the landmarks on their footprints, trees around squares and
  along the quays, lamps, wrecks and rubble on the pavements, sandbags at the bridgeheads. The block grid carries on
  24 tiles past the edge. A missing model draws as a box. It replaces PropsView on a city map; spike-crossing is unchanged.
- **Look** (`CityLook.cs`, `CityAssets.cs`): an overcast grey haze, a soft high sun and a cool, flat grade; the
  `GroundCity` material paves the streets. `MapShape` flattens the ground under the blocks and runs the river out
  past the edge.
- **Pictures** (real Unity match, watch, seed 4, `MapGreybox.ParisMatch`): [overview](map-paris/engine-overview.jpg),
  [Île de la Cité](map-paris/engine-cite.jpg), [Cité at 4 min](map-paris/engine-later-cite.jpg),
  [player 0 start](map-paris/engine-start-p0.jpg), [west bridges](map-paris/engine-bridges-west.jpg),
  [Eiffel Tower](map-paris/engine-eiffel.jpg), [Arc](map-paris/engine-arc.jpg), [Invalides](map-paris/engine-invalides.jpg),
  [obelisk](map-paris/engine-obelisk.jpg), [Notre-Dame](map-paris/engine-notre-dame.jpg).
- **CTO review fixes (2026-12-12):** the Seine is full: the banks and the ground under the bridges drop to the bed,
  and a city draws its water 1.1 under the street (visual only). The ground is a city: paved streets and squares,
  lawns crossed by paths, through `GroundSplat._PaveMix` (0, unchanged, on the desert maps). A lower, stronger sun
  gives firmer shadows between the blocks.
- **Weak:** the roofs carry many burn holes, so the city reads as heavily bombed; module ends leave some flat blank
  party walls on the street; the paving is dark and even (no lane marks or kerbs); landmarks are small next to the
  street wall (the Arc most); at the widest camera radius (95) the overview shows only part of the map; buildings 2.8
  tall hide some of the street behind them at the game camera (no see-through yet).

## 13. Open questions

1. [milestone-1.md](milestone-1.md) section 1 says the war has "no real city". The developer asked for Paris; this map treats it as a stand-alone battlefield that does not change the lore. Does the developer want the setting text to say so, or a fictional name for the map?
2. Matches last about twice as long as on spike-crossing (narrow bridges, longer lanes). Keep, or shorten with a fifth crossing or smaller map?
3. Is the street grid too porous? Closing some cross streets would make the banks play more like lanes.
