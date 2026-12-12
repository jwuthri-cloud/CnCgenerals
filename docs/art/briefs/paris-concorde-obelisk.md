# Brief: Paris landmark: Concorde obelisk and fountains

You build ONE original 3D game model with Blender 5.3.1, headless, from a Python script that you write.
Blender: `/opt/homebrew/bin/blender -b --factory-startup --python build_concorde_obelisk.py`.
Work only in the current folder. No network, no downloads, no add-ons beyond what ships with Blender.
The script uses only `bpy`, `bmesh`, `mathutils` and the Python standard library.

## What it is

A landmark of a new map, central Paris, in an original real-time strategy game. The war is fictional; the city is
damaged and empty. The landmark is a set piece: units cannot enter its tiles, nothing is built on it, it stands for
the whole match in its damaged look. The player sees it from far above (a camera at 50° down, far away), so it must
be recognisable at a glance by its **silhouette and proportions**: a clean, simplified game model of public-domain
architecture, not a photogrammetric copy and not a toy.

The Luxor obelisk (about 1250 BC) on its 19th-century pedestal in the Place de la Concorde, with the two great
fountains of 1840 (public domain). On this map it is a high point in the middle of player 1's half, the mirror of
the Invalides dome.

## Look: overcast Paris, a war-worn city

Overcast light, low saturation, matte everywhere. No glow, no emissive, no night lighting, no glossy paint.

- The obelisk: **pink-grey granite** (about #A88E86, with darker #7E6B66 grain), matte; only a faint shallow relief
  texture of vertical bands on its faces (no hieroglyphs, no signs, no readable shapes). Its small pyramidion cap
  dull old gilt (about #A88A45), matte.
- The pedestal: grey granite (about #8A8580) with plain raised panels (no inscriptions, no pictures).
- The fountains: dark bronze-green metal (about #3F4A40) basins and figures-free columns, on grey stone
  (about #8E8778). Their basins **dry**: dirty, cracked bottoms, stains where water stood.
- Paving: cobbles (about #6E6A63) and asphalt (about #4A4C4F), soot and dust. Soft dark edge wear, no white speckle.
- Wear: soft, dark edge wear and grime toward the ground; soot streaks under ledges and openings. NOT a white or light
  speckle. Weathering darker low down, lighter high up.
- Clean of signs: no text, letters, numbers, inscriptions, dates, logos, flags, emblems, posters or plaques anywhere.
- Empty: no people, no bodies, no blood, no animals, no vehicles.

## Shape

- The **obelisk** in the centre: a tall four-sided tapering shaft, square section about 0.42 at the foot and 0.27 at
  the top, about 4.4 high, ending in a small pyramid cap. It stands on a **pedestal** about 0.9 × 0.9 and 1.4 high
  (a plinth, a die with plain panels, a cornice), on two low steps. Top at 6.0.
- Two **round fountains**, one on each side along glTF x (centres at about x = ±1.65), each: a wide round basin about
  1.5 across with a stone rim 0.15 high; in the middle a stem with two stacked, smaller round bowls (about 0.75 and
  0.4 across), the top at about 1.2. Plain stylised forms: no statues or figures (use plain rounded stem shapes).
- The paved **plinth** of 5 × 5 under all, a ring of low stone kerb around the obelisk, a few cast-iron lamp posts
  (thin, dark, 0.7–0.9 high, at the corners, inside the footprint; no lights on).

## Damage (built into the one model)

- The **basins dry and cracked**: the bottoms broken into slabs, one basin rim broken through with a chunk fallen
  out, the upper bowl of one fountain snapped off and lying in its basin.
- The obelisk chipped at one edge and scorched at its foot, shell scars on the pedestal, scattered debris on the
  paving, one lamp post bent over (still inside the footprint).

## Hard rules

1. Original model of public-domain architecture. Copy no shape from any game (no C&C, Red Alert, StarCraft or
   Warhammer), film or brand. Simplified, readable forms.
2. Units: 1 Blender unit = 1 game tile, horizontally and vertically. The street is at height 0. The footprint is
   exactly **5 × 5** (5 along glTF x, 5 along glTF z): the horizontal bounding box of the whole model is
   5 × 5 within ±0.02, and nothing sticks out (no branch, girder, debris or stair beyond it). Build a low stone
   plinth or paving slab (about 0.03 high) of exactly 5 × 5 under everything to fix this. Height: 6.0 to the tip of the obelisk (within ±0.15).
3. Axes as glTF expects (Blender Z up, exported with the default "+Y up"): the composition is symmetric; the line of the two fountains runs along glTF x; nothing special faces +Z, but
  keep the pedestal's main panel on +Z. Pivot (origin of the root empty) at
   the ground centre: the centre of the footprint, the bottom of the plinth at height 0.
4. Triangles: **at most 8,000** in total after export (aim for 70–95 % of that). Spend them on the silhouette, not on
   hidden or tiny detail; use the texture for small relief.
5. Named parts (object names in the GLB):
   - `Paris_ConcordeObelisk` — the root empty, parent of everything.
   - `Obelisk` — the obelisk and its pedestal (one object, or several whose names start with `Obelisk`).
   - `Fountain_1`, `Fountain_2` — the two fountains.
   - `Base` — the plinth, kerb, lamp posts and debris (or several whose names start with `Base`).
   No `Scaffold`, no `Rubble`, nothing to animate.
6. Materials: at most 5. Suggested names: `Granite`, `Stone`, `Bronze`, `Paving`, `Gilt`. No `TeamColor` (a landmark belongs to nobody).
7. Textures: bake ONE base-colour texture for the whole model with one UV layout (Smart UV Project is fine): a
   **2048×2048** JPEG (quality about 88) with the stone courses, panel seams, relief panels, soot, streaks, soft dark
   edge wear and grime. No other textures. Pack it into the GLB. The whole GLB must be under 6 MB.
   If baking fails, fall back to flat PBR colours and say so.
8. Export one binary glTF: `concorde_obelisk.glb` in this folder (Y up, apply modifiers, include materials and the packed image,
   no cameras, no lights, no animation). Export with `export_keep_originals=False`: with `True`, Blender gives each
   image both a `uri` and a `bufferView`, and the game refuses the file. Each image in the GLB must have a
   `bufferView` and no `uri`.

## Deliverables in this folder

- `build_concorde_obelisk.py` — the full, rerunnable Blender script (builds the scene from empty and exports).
- `concorde_obelisk.glb` — the model.
- `preview.png` — one render from 50° above, front three-quarter, made by the same script, in soft overcast light on a
  grey paved ground, the whole model in frame.
- `preview-top.png` — the same light, straight down, to check the footprint.
- `NOTES.md` — triangle count (total and per object), size, file size, the names of objects, parents and materials,
  what you could not do. Write it early and update it, so it exists even if the run stops.

Check your own result before you finish: re-import the GLB in a fresh Blender, print the triangle count, the bounding
box (in glTF axes: x, height, z), the object names and parents, the material names and the file size, and check that
every image has a `bufferView` and no `uri`. Use tolerances of about 0.02 for sizes. Fix what does not match this
brief.
