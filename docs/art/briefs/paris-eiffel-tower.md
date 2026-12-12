# Brief: Paris landmark: Eiffel Tower

You build ONE original 3D game model with Blender 5.3.1, headless, from a Python script that you write.
Blender: `/opt/homebrew/bin/blender -b --factory-startup --python build_eiffel_tower.py`.
Work only in the current folder. No network, no downloads, no add-ons beyond what ships with Blender.
The script uses only `bpy`, `bmesh`, `mathutils` and the Python standard library.

## What it is

A landmark of a new map, central Paris, in an original real-time strategy game. The war is fictional; the city is
damaged and empty. The landmark is a set piece: units cannot enter its tiles, nothing is built on it, it stands for
the whole match in its damaged look. The player sees it from far above (a camera at 50° down, far away), so it must
be recognisable at a glance by its **silhouette and proportions**: a clean, simplified game model of public-domain
architecture, not a photogrammetric copy and not a toy.

The 1889 wrought-iron lattice tower on the Champ de Mars (Gustave Eiffel's company; public domain). On this map it
is the tallest thing by far and the landmark of player 0's base.

## Look: overcast Paris, a war-worn city

Overcast light, low saturation, matte everywhere. No glow, no emissive, no night lighting, no glossy paint.

- Iron: the tower's own weathered paint, a dull iron grey-brown (about #6B5E4E, darker #4A4038 in the lattice
  shadows), matte; NOT gold, NOT lit. Rust-brown streaks (about #6E4A34, faint) low on the legs.
- Ground: the four leg footings are limestone-grey masonry piers (about #A89F8A). The plinth under all is paving
  (cobbles about #6E6A63, asphalt about #4A4C4F), with soot and a little fallen debris.
- Wear: soft, dark edge wear and grime toward the ground; soot streaks under ledges and openings. NOT a white or light
  speckle. Weathering darker low down, lighter high up.
- Clean of signs: no text, letters, numbers, inscriptions, dates, logos, flags, emblems, posters or plaques anywhere.
- Empty: no people, no bodies, no blood, no animals, no vehicles.

## Shape

- Four lattice legs on a square plan, each leg rising from its masonry pier at a corner of the 5 × 5 plinth and curving
  inward to meet the others. The profile is the tower's famous curve: wide and concave at the bottom, then a long
  slender almost-straight shaft. Proportions (from the base): first platform at about 2.3 high (a broad square deck
  with its open gallery rail, about 2.8 wide); second platform at about 4.6 (about 1.6 wide); the shaft then narrows
  to the top platform at about 11.0 (a small square cabin about 0.45 wide), then a slim mast to 13.0–14.0.
- The great **arches** between the legs under the first platform: four big decorative half-circle arches, one per
  side, springing from the legs. They make the tower read at once.
- **Lattice**: the legs and the shaft are not solid. Model each leg as four corner box-girders (thin square beams)
  with diagonal cross-bracing on the faces; use real geometry for the big members and the main diagonals, and a
  texture with alpha-free painted lattice on thin panels only where geometry would cost too much (a dark-grey
  lattice drawn on a panel looks acceptable from far; keep the panels opaque, no alpha). The space between the four
  legs at the base must be open (you see the ground through it from above).
- Details: stair and lift ducts up the legs (thin), the gallery rails on the platforms, small roof structures on the
  first and second platforms, the masonry pier at each foot with a few steps.

## Damage (built into the one model)

- One leg (the front-left one, toward glTF -x +z) has a few girders bent outward or missing: a torn gap in its
  bracing low down, two or three beams hanging bent, a ragged hole in that side's edge of the first platform's rail.
  The tower still stands straight.
- Scorch: dark soot on that leg and under the first platform, a burnt patch on the plinth beside it, a few fallen
  beams and stone chunks on the plinth (inside the footprint, at most 0.3 high).

## Hard rules

1. Original model of public-domain architecture. Copy no shape from any game (no C&C, Red Alert, StarCraft or
   Warhammer), film or brand. Simplified, readable forms.
2. Units: 1 Blender unit = 1 game tile, horizontally and vertically. The street is at height 0. The footprint is
   exactly **5 × 5** (5 along glTF x, 5 along glTF z): the horizontal bounding box of the whole model is
   5 × 5 within ±0.02, and nothing sticks out (no branch, girder, debris or stair beyond it). Build a low stone
   plinth or paving slab (about 0.03 high) of exactly 5 × 5 under everything to fix this. Height: 13.0 to 14.0 to the tip of the top mast.
3. Axes as glTF expects (Blender Z up, exported with the default "+Y up"): the tower is symmetric; let the damaged leg sit at glTF -x, +z (the front-left seen from +Z). Pivot (origin of the root empty) at
   the ground centre: the centre of the footprint, the bottom of the plinth at height 0.
4. Triangles: **at most 25,000** in total after export (aim for 70–95 % of that). Spend them on the silhouette, not on
   hidden or tiny detail; use the texture for small relief.
5. Named parts (object names in the GLB):
   - `Paris_EiffelTower` — the root empty, parent of everything.
   - `Tower` — the legs, platforms, shaft and mast (one object, or several whose names start with `Tower`).
   - `Base` — the plinth, the four masonry piers and the fallen debris (or several whose names start with `Base`).
   No `Scaffold`, no `Rubble`, nothing to animate.
6. Materials: at most 5. Suggested names: `Iron`, `Stone`, `Paving`, `Dark`. No `TeamColor` (a landmark belongs to nobody).
7. Textures: bake ONE base-colour texture for the whole model with one UV layout (Smart UV Project is fine): a
   **2048×2048** JPEG (quality about 88) with the stone courses, panel seams, relief panels, soot, streaks, soft dark
   edge wear and grime. No other textures. Pack it into the GLB. The whole GLB must be under 6 MB.
   If baking fails, fall back to flat PBR colours and say so.
8. Export one binary glTF: `eiffel_tower.glb` in this folder (Y up, apply modifiers, include materials and the packed image,
   no cameras, no lights, no animation). Export with `export_keep_originals=False`: with `True`, Blender gives each
   image both a `uri` and a `bufferView`, and the game refuses the file. Each image in the GLB must have a
   `bufferView` and no `uri`.

## Deliverables in this folder

- `build_eiffel_tower.py` — the full, rerunnable Blender script (builds the scene from empty and exports).
- `eiffel_tower.glb` — the model.
- `preview.png` — one render from 50° above, front three-quarter, made by the same script, in soft overcast light on a
  grey paved ground, the whole model in frame.
- `preview-top.png` — the same light, straight down, to check the footprint.
- `NOTES.md` — triangle count (total and per object), size, file size, the names of objects, parents and materials,
  what you could not do. Write it early and update it, so it exists even if the run stops.

Check your own result before you finish: re-import the GLB in a fresh Blender, print the triangle count, the bounding
box (in glTF axes: x, height, z), the object names and parents, the material names and the file size, and check that
every image has a `bufferView` and no `uri`. Use tolerances of about 0.02 for sizes. Fix what does not match this
brief.
