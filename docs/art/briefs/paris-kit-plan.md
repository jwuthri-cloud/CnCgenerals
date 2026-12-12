# Paris art kits: the shared plan

Date: 2026-12-11. For the four Art sessions of phase 2 of [map-paris.md](../../design/map-paris.md). Each session
writes its own Codex briefs (`docs/art/briefs/paris-<model>.md`, the pattern of `china-hq.md`) from this plan.

## Rules for every Paris model

1. **Original and clean.** No C&C or other game shapes. No text, letters, numbers, logos, brand names, posters, flags
   or emblems anywhere (shopfront signboards are blank). Public-domain architecture only; no Louvre pyramid, Centre
   Pompidou, Grande Arche, Palais de Chaillot, no night lighting.
2. **A damaged, empty city.** War-worn: soot, shell scars, broken and boarded windows, fallen stone, scorched zinc.
   No people, no bodies, no blood, no animals.
3. **Units.** 1 Blender unit = 1 game tile, horizontally and vertically. The street is at height 0. The Seine's water
   surface is 5.25 below the street (the game's heightfield: street 10.0, water 4.75 world units).
4. **Axes and pivot.** The front faces glTF +Z (Blender -Y before export with "+Y up"). Pivot = origin of the root
   empty, at street level, at the centre of the footprint unless the model's brief says otherwise. The horizontal
   bounding box matches the footprint within ±0.02 and nothing sticks out.
5. **Export.** One binary glTF per model, Y up, modifiers applied, no cameras, lights or animation,
   `export_keep_originals=False`: every image has a `bufferView` and no `uri`. One base-colour texture per model
   (JPEG, quality about 88): 1024² for kit pieces and props, 2048² for landmarks. At most 5 materials.
6. **Look.** Overcast Paris, low saturation, matte. Limestone cream (about #D6CBB0) going grey with soot (#8E8778),
   zinc roofs (#7C848B, darker seams), slate (#4E5459), dark green-black ironwork (#2B302D), plane-tree bark
   olive-grey (#7F7A63) and dull green leaves (#5E6B45), asphalt (#4A4C4F), cobbles (#6E6A63). Soft dark edge wear and
   grime toward the ground; no white speckle; no glow.
7. **Budget.** The kit pieces are drawn hundreds of times: keep to the triangle budget of each model.
8. **Delivery.** Model id `paris-<model>-codex`. GLB in `public/assets/models/<id>/` and a copy in
   `unity/Assets/Rts/Models/<id>/` (new folders only, no `.meta` files by hand). Per kit a folder
   `docs/art/codex-paris-<kit>/` with a README (how it was made, the checks of `node tools/art/inspect-glb.mjs`,
   views from `tools/art/render_views.py`, a verdict) and `codex/` (Codex's script, NOTES.md and previews).
   **Do not edit** `public/assets/models.json`, `public/assets/ledger.json`, `unity/Assets/Rts/Models/models.json` or
   `units.json`: write the entries you would add to `docs/art/codex-paris-<kit>/manifest.json` (same shape as the
   existing entries, ledger licence `own`). The parent session merges them, so four kits never conflict.
9. **Codex.** `/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex exec --ignore-user-config
   -m gpt-6.3-astra -c model_reasoning_effort="xhigh" -c approval_policy="never" -s workspace-write -C <empty run folder
   outside git> --skip-git-repo-check --json - < <brief>`. Blender: `/opt/homebrew/bin/blender -b --factory-startup`.
   Read every Blender script Codex wrote before you run it yourself. Parallel Codex runs are allowed.

## The grid the city placer uses

The map's `maps/paris/layout.json` has one character per tile: `b` block, `s` street, `o` open, `w` water,
`d` bridge deck, `l` landmark. The placer puts kit pieces on whole tiles:

- **Haussmann blocks** (`b`): facade modules along every block edge that faces a street, corner modules on block
  corners, roof-fill modules on the inside. Blocks are 3 to 10 tiles on a side, mostly 10 × 8.
- **Quays**: a quay-wall module on each land tile next to water, its wall face on the water side.
- **Bridges**: one model per deck rectangle of `layout.json` `bridges` (sizes below).
- **Props**: trees along boulevards and quays, lamps, wrecks and barricades on streets and open places.
- **Landmarks**: one model per `layout.json` `landmarks` footprint.

## Kit 1: Haussmann buildings

Eaves (top of the cornice) at 1.9, mansard top at 2.5, chimney stacks up to 2.8. Ground floor 0.45 high with tall
openings; four upper floors; continuous wrought-iron balconies on the second and fifth levels; zinc mansard with
dormers. Each module is 2 tiles deep (from the street front back into the block) unless said otherwise; its back
and sides are plain party walls (rarely seen). Roof ridges of neighbouring modules must line up.

| Model | Footprint (x × z) | Front | Triangles |
|---|---|---|---|
| `facade-2-shops` | 2 × 2 | +Z: two shopfronts with awnings, shutters, blank signboards | ≤ 3,000 |
| `facade-2-doors` | 2 × 2 | +Z: a carriage door (porte-cochère) and plain windows | ≤ 3,000 |
| `facade-2-damaged` | 2 × 2 | +Z: shell holes, burnt windows, part of the mansard gone | ≤ 3,000 |
| `facade-2-ruin` | 2 × 2 | +Z: collapsed to 0.6–1.0 high, rubble spilling to the front edge | ≤ 3,000 |
| `facade-1` | 1 × 2 | +Z: one bay, intact (filler) | ≤ 1,600 |
| `corner` | 2 × 2 | +Z and +X: a chamfered corner (cut at 45°) between the two fronts, rounded corner dome or turret allowed | ≤ 3,500 |
| `corner-damaged` | 2 × 2 | +Z and +X, burnt and broken | ≤ 3,500 |
| `roof-fill` | 2 × 2 | none: block interior, zinc roofs at 2.2–2.5, a small light court, chimneys | ≤ 1,500 |

## Kit 2: river (quays and bridges)

| Model | Footprint (x × z) | What | Triangles |
|---|---|---|---|
| `quay-wall` | 1 × 1 | Limestone quay wall: face toward +Z (the water), from the street (0) down to −5.6; coping stone, a 0.3 parapet on the street side, a mooring ring | ≤ 600 |
| `quay-wall-steps` | 2 × 1 | The same with a stair down the wall face to a landing just above the water | ≤ 1,200 |
| `quay-corner` | 1 × 1 | Outside 90° corner of the quay (faces +Z and +X) | ≤ 700 |
| `bridge-arches-long` | 6 × 18 | Stone bridge of 5 arches (the Pont d'Iéna type), deck top at 0, 1-tile parapets on each side (4 tiles of road between them), piers with cutwaters down to −6 | ≤ 8,000 |
| `bridge-arches-short` | 6 × 7 | Stone bridge of 2 arches with half-round refuges over the piers (the Pont Neuf type) | ≤ 5,000 |
| `bridge-grand` | 8 × 18 | One low steel arch with stone abutments, four tall end pylons with plain gilt finials (no statues), ornate lamp posts; 6 tiles of road between parapets | ≤ 10,000 |
| `bridge-foot` | 6 × 9 (length along z) | Plain steel-and-stone footbridge, an original design (not the real 1970 Pont Saint-Louis) | ≤ 3,000 |

Bridges run along z (glTF z); the placer turns `bridge-foot` a quarter turn. Pivot: deck top centre (height 0).

## Kit 3: street props

| Model | Size (x × z × height) | Triangles |
|---|---|---|
| `plane-tree` | crown about 1.4 wide, 1.8 high | ≤ 1,500 |
| `plane-tree-bare` | shell-stripped, broken branches | ≤ 1,000 |
| `plane-tree-fallen` | lying, 2.0 long | ≤ 1,200 |
| `street-lamp` | cast-iron lamp post, 1.0 high | ≤ 400 |
| `bench` | 0.6 × 0.2 | ≤ 300 |
| `kiosk` | newspaper-kiosk-like, 0.5 × 0.5 × 0.8, blank panels | ≤ 800 |
| `bollards` | a row of four in 1 × 0.2 | ≤ 300 |
| `metro-railing` | an original stair-entrance railing, 1.0 × 0.5 | ≤ 800 |
| `car-wreck-a`, `-b`, `-c` | generic hatchback, saloon, small van, burnt, about 1.4 long, no badges | ≤ 1,200 each |
| `barricade` | sandbags, pallets and debris, 2.0 × 0.6 | ≤ 1,200 |
| `sandbags` | a curved wall, 1.0 × 0.4 | ≤ 600 |
| `rubble-pile` | stone and timber, 1.0 × 1.0, 0.4 high | ≤ 800 |

Pivot at the ground centre. A tank of the game is about 2.3 tiles long: check the scale against it.

## Kit 4: landmarks

| Model | Footprint (x × z) | Height | Triangles |
|---|---|---|---|
| `eiffel-tower` | 5 × 5 | 13–14 | ≤ 25,000. Four lattice legs on a square plan, two platforms, the top; iron grey-brown. Damage: a few bent or missing girders on one leg, scorch |
| `arc-de-triomphe` | 5 × 5 (the arch about 5 × 3.5 inside) | 3.6 | ≤ 15,000. Great arch, side arches, attic and cornice; relief panels simplified. Damage: chipped corners, soot |
| `invalides-dome` | 5 × 5 | 7 | ≤ 20,000. Square base, drum with columns, ribbed gilt dome, lantern. Damage: gilding stripped, one hole |
| `notre-dame` | 9 × 6 (front: the west front with the two towers faces +Z) | towers 4, spire 6 | ≤ 25,000. Nave, transept, flying buttresses, rose window (dark), apse; the spire to the 19th-century design. Damage: a scorched roof section |
| `concorde-obelisk` | 5 × 5 | 6 | ≤ 8,000. The obelisk on its pedestal, two round fountains (dry, cracked basins), pink-grey granite; no hieroglyph detail beyond a faint relief texture |

Each landmark also has its damaged look in the same model (it stands for the whole match). Pivot at the ground centre.

## Lighting and colour (the parent session)

A Paris look profile in the Unity build, chosen by map name: grey-blue overcast sky, a soft high sun, limestone and
zinc tones, river green-grey, asphalt and cobble ground. The desert look stays on spike-crossing.
