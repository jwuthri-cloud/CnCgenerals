# Brief: Paris landmark: Arc de Triomphe

You build ONE original 3D game model with Blender 5.3.1, headless, from a Python script that you write.
Blender: `/opt/homebrew/bin/blender -b --factory-startup --python build_arc_de_triomphe.py`.
Work only in the current folder. No network, no downloads, no add-ons beyond what ships with Blender.
The script uses only `bpy`, `bmesh`, `mathutils` and the Python standard library.

## What it is

A landmark of a new map, central Paris, in an original real-time strategy game. The war is fictional; the city is
damaged and empty. The landmark is a set piece: units cannot enter its tiles, nothing is built on it, it stands for
the whole match in its damaged look. The player sees it from far above (a camera at 50° down, far away), so it must
be recognisable at a glance by its **silhouette and proportions**: a clean, simplified game model of public-domain
architecture, not a photogrammetric copy and not a toy.

The 1806–1836 triumphal arch at the top of the Champs-Élysées (public domain). On this map it stands at the foot of
player 1's base, in the middle of its star of avenues.

## Look: overcast Paris, a war-worn city

Overcast light, low saturation, matte everywhere. No glow, no emissive, no night lighting, no glossy paint.

- Limestone: Paris cream (about #D6CBB0) going grey with soot (about #8E8778), darker in the hollows and near the
  ground; visible stone courses in the texture.
- Zinc or lead roofs: grey (about #7C848B) with darker seams. Slate (about #4E5459). Ironwork dark green-black
  (about #2B302D).
- Paving: cobbles (about #6E6A63) and asphalt grey (about #4A4C4F).
- The arch is one big block of limestone, cream on the upper parts, soot-grey toward the ground and in the vaults.
- Wear: soft, dark edge wear and grime toward the ground; soot streaks under ledges and openings. NOT a white or light
  speckle. Weathering darker low down, lighter high up.
- Clean of signs: no text, letters, numbers, inscriptions, dates, logos, flags, emblems, posters or plaques anywhere.
- Empty: no people, no bodies, no blood, no animals, no vehicles.

## Shape

- A massive rectangular block pierced by **one great arch** through its long sides and **one smaller arch** through each
  short side. Proportions of the real one (height : width : depth ≈ 1 : 0.9 : 0.44), simplified: the arch body about
  **3.3 wide (glTF x) × 1.6 deep (glTF z) × 3.6 high**. (The kit plan says "about 5 × 3.5": a body that wide would be
  squat and lose the shape; keep the true proportions and fill the rest of the 5 × 5 with the paved terrace below.)
- The great arch: a round-headed opening about 1.0 wide and 2.1 high (to the crown of its vault), centred on the long
  faces, through the whole depth, with a coffered vault (simplified: square coffers in the texture, a few ribs in
  geometry).
- The side arches: through the short faces, about 0.55 wide and 1.3 high, meeting the great vault inside.
- From bottom to top: a plain base course, the four big piers, a strong **cornice** at about 2.7 with a frieze band
  under it, then the **attic** (a plain band 0.6–0.8 high, with a row of small round shields as low relief, plain,
  no text), then the flat roof with a low parapet.
- The four big **relief groups** on the faces of the piers (two on the front, two on the back): simplified panels,
  slightly proud of the wall, with blocky stacked figure-masses suggested in low relief and in the texture: no faces,
  no readable figures. Smaller flat relief panels above the great arch and on the short faces. No inscriptions on
  the attic or inside the arches.
- Around it, the **terrace**: the 5 × 5 paved plinth (cobbles), with a ring of low stone bollards joined by plain
  chains at the edge and a kerb. No eternal flame, no flags.

## Damage (built into the one model)

- Chipped corners: the edges of the cornice and the attic broken at two or three corners, chunks missing (real
  notches in the geometry), the fallen stones lying on the terrace below them (inside the footprint, at most 0.25
  high).
- Soot: dark streaks up from the base and out of the great arch, a blackened patch on one relief group, scattered
  shell scars (dark pocks, in the texture).

## Hard rules

1. Original model of public-domain architecture. Copy no shape from any game (no C&C, Red Alert, StarCraft or
   Warhammer), film or brand. Simplified, readable forms.
2. Units: 1 Blender unit = 1 game tile, horizontally and vertically. The street is at height 0. The footprint is
   exactly **5 × 5** (5 along glTF x, 5 along glTF z): the horizontal bounding box of the whole model is
   5 × 5 within ±0.02, and nothing sticks out (no branch, girder, debris or stair beyond it). Build a low stone
   plinth or paving slab (about 0.03 high) of exactly 5 × 5 under everything to fix this. Height: 3.6 to the top of the attic (the roof terrace and its low parapet).
3. Axes as glTF expects (Blender Z up, exported with the default "+Y up"): the long faces with the great arch face glTF +Z and -Z (the front faces +Z, toward the Champs-Élysées in the
game; the arch is near-symmetric). Pivot (origin of the root empty) at
   the ground centre: the centre of the footprint, the bottom of the plinth at height 0.
4. Triangles: **at most 15,000** in total after export (aim for 70–95 % of that). Spend them on the silhouette, not on
   hidden or tiny detail; use the texture for small relief.
5. Named parts (object names in the GLB):
   - `Paris_ArcDeTriomphe` — the root empty, parent of everything.
   - `Arch` — the arch block with its reliefs (one object, or several whose names start with `Arch`).
   - `Base` — the terrace, kerb, bollards, chains and fallen stones (or several whose names start with `Base`).
   No `Scaffold`, no `Rubble`, nothing to animate.
6. Materials: at most 5. Suggested names: `Stone`, `Paving`, `Iron`, `Dark`. No `TeamColor` (a landmark belongs to nobody).
7. Textures: bake ONE base-colour texture for the whole model with one UV layout (Smart UV Project is fine): a
   **2048×2048** JPEG (quality about 88) with the stone courses, panel seams, relief panels, soot, streaks, soft dark
   edge wear and grime. No other textures. Pack it into the GLB. The whole GLB must be under 6 MB.
   If baking fails, fall back to flat PBR colours and say so.
8. Export one binary glTF: `arc_de_triomphe.glb` in this folder (Y up, apply modifiers, include materials and the packed image,
   no cameras, no lights, no animation). Export with `export_keep_originals=False`: with `True`, Blender gives each
   image both a `uri` and a `bufferView`, and the game refuses the file. Each image in the GLB must have a
   `bufferView` and no `uri`.

## Deliverables in this folder

- `build_arc_de_triomphe.py` — the full, rerunnable Blender script (builds the scene from empty and exports).
- `arc_de_triomphe.glb` — the model.
- `preview.png` — one render from 50° above, front three-quarter, made by the same script, in soft overcast light on a
  grey paved ground, the whole model in frame.
- `preview-top.png` — the same light, straight down, to check the footprint.
- `NOTES.md` — triangle count (total and per object), size, file size, the names of objects, parents and materials,
  what you could not do. Write it early and update it, so it exists even if the run stops.

Check your own result before you finish: re-import the GLB in a fresh Blender, print the triangle count, the bounding
box (in glTF axes: x, height, z), the object names and parents, the material names and the file size, and check that
every image has a `bufferView` and no `uri`. Use tolerances of about 0.02 for sizes. Fix what does not match this
brief.
