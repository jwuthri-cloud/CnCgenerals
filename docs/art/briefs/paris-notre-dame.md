# Brief: Paris landmark: Notre-Dame

You build ONE original 3D game model with Blender 5.3.1, headless, from a Python script that you write.
Blender: `/opt/homebrew/bin/blender -b --factory-startup --python build_notre_dame.py`.
Work only in the current folder. No network, no downloads, no add-ons beyond what ships with Blender.
The script uses only `bpy`, `bmesh`, `mathutils` and the Python standard library.

## What it is

A landmark of a new map, central Paris, in an original real-time strategy game. The war is fictional; the city is
damaged and empty. The landmark is a set piece: units cannot enter its tiles, nothing is built on it, it stands for
the whole match in its damaged look. The player sees it from far above (a camera at 50° down, far away), so it must
be recognisable at a glance by its **silhouette and proportions**: a clean, simplified game model of public-domain
architecture, not a photogrammetric copy and not a toy.

The Gothic cathedral of Notre-Dame on Île de la Cité (medieval; the crossing spire to Viollet-le-Duc's 1859
design; public domain). It is the centrepiece of the map, in the middle of the river, between the two halves.

## Look: overcast Paris, a war-worn city

Overcast light, low saturation, matte everywhere. No glow, no emissive, no night lighting, no glossy paint.

- Limestone: Paris cream (about #D6CBB0) going grey with soot (about #8E8778), darker in the hollows and near the
  ground; visible stone courses in the texture.
- Zinc or lead roofs: grey (about #7C848B) with darker seams. Slate (about #4E5459). Ironwork dark green-black
  (about #2B302D).
- Paving: cobbles (about #6E6A63) and asphalt grey (about #4A4C4F).
- Roofs: the steep main roofs lead-grey (about #5C6168) with darker seams; the spire lead-grey with dark ironwork.
- The rose windows: dark (about #2A2C30) with simplified stone tracery in geometry or texture; no colour, no glow.
- Wear: soft, dark edge wear and grime toward the ground; soot streaks under ledges and openings. NOT a white or light
  speckle. Weathering darker low down, lighter high up.
- Clean of signs: no text, letters, numbers, inscriptions, dates, logos, flags, emblems, posters or plaques anywhere.
- Empty: no people, no bodies, no blood, no animals, no vehicles.

## Shape

- The plan is a long **Latin cross**: the **long axis along glTF z** (9.0 long), 6 wide along glTF x. (The city
  placer turns it a quarter turn into the map's 9 × 6 footprint.) Proportions of the real one, simplified: the body (nave and choir) about 8.0 long and
  about 2.6 wide with its side aisles; the **transept** crosses it at about 60 % of the length from the west end,
  about 3.6 long (along x); the east end a round **apse** (the chevet).
- The **west front** at the **+z end**, facing +Z: a tall flat-topped screen with **two square towers** (flat tops at 4.0, each
  about 1.1 × 1.1, with tall twin louvred openings), the three deep **portals** at the bottom (pointed, recessed
  arches; their sculpture only as simplified stepped bands, no figures), the gallery band above them, the **rose
  window** (dark, round, about 0.8 across) in the centre between the towers, an open arcade gallery linking the tower
  tops.
- The **nave**: high walls with tall pointed clerestory windows (dark), a steep lead **roof** with its ridge at about
  3.3, lower roofs over the side aisles.
- **Flying buttresses**: rows of them along both sides of the nave and around the apse (the apse ones the most
  famous): thin arched struts leaping from tall outer piers (with pinnacles) to the high wall. 8–12 per side plus a
  ring around the apse. This is what makes it read from above: keep them as real geometry.
- The **transept** ends: each with a gable and a dark rose window.
- The **spire** over the crossing: slender, lead-grey, octagonal, open at its base level, rising to 6.0, with small
  pinnacles at its foot (no statues; at most plain upright shapes).
- On the plinth around the building: paving (cobbles) on the open sides, the +z end a little parvis strip. Nothing
  sticks out of 6 × 9.

## Damage (built into the one model)

- **A scorched roof section**: about a quarter of the nave roof (the stretch just west of the crossing) burnt: the lead
  gone, black charred rafters showing as a dark ribbed gap, soot streaming over the clerestory walls and the
  buttresses there. The spire still stands but blackened at its foot.
- A few broken pinnacles and a chipped buttress, fallen stones on the paving (inside the footprint), soot at the
  portals, shell scars in the texture.

## Hard rules

1. Original model of public-domain architecture. Copy no shape from any game (no C&C, Red Alert, StarCraft or
   Warhammer), film or brand. Simplified, readable forms.
2. Units: 1 Blender unit = 1 game tile, horizontally and vertically. The street is at height 0. The footprint is
   exactly **6 × 9** (6 along glTF x, 9 along glTF z): the horizontal bounding box of the whole model is
   6 × 9 within ±0.02, and nothing sticks out (no branch, girder, debris or stair beyond it). Build a low stone
   plinth or paving slab (about 0.03 high) of exactly 6 × 9 under everything to fix this. Height: the two west towers 4.0 (flat tops, within ±0.15), the crossing spire 6.0 (within ±0.15).
3. Axes as glTF expects (Blender Z up, exported with the default "+Y up"): the long axis lies along glTF z. The **west front (the two towers) faces glTF +Z** (Blender -Y), the
  apse points to glTF -Z (Blender +Y). Pivot at the centre of the 6 × 9 footprint. Pivot (origin of the root empty) at
   the ground centre: the centre of the footprint, the bottom of the plinth at height 0.
4. Triangles: **at most 25,000** in total after export (aim for 70–95 % of that). Spend them on the silhouette, not on
   hidden or tiny detail; use the texture for small relief.
5. Named parts (object names in the GLB):
   - `Paris_NotreDame` — the root empty, parent of everything.
   - `Cathedral` — the walls, front, towers, transept, apse and buttresses (or several whose names start with
     `Cathedral`).
   - `Roof` — the main roofs (or several whose names start with `Roof`). `Spire` — the crossing spire.
   - `Base` — the plinth, paving and fallen stones (or several whose names start with `Base`).
   No `Scaffold`, no `Rubble`, nothing to animate.
6. Materials: at most 5. Suggested names: `Stone`, `Lead`, `Paving`, `Dark`. No `TeamColor` (a landmark belongs to nobody).
7. Textures: bake ONE base-colour texture for the whole model with one UV layout (Smart UV Project is fine): a
   **2048×2048** JPEG (quality about 88) with the stone courses, panel seams, relief panels, soot, streaks, soft dark
   edge wear and grime. No other textures. Pack it into the GLB. The whole GLB must be under 6 MB.
   If baking fails, fall back to flat PBR colours and say so.
8. Export one binary glTF: `notre_dame.glb` in this folder (Y up, apply modifiers, include materials and the packed image,
   no cameras, no lights, no animation). Export with `export_keep_originals=False`: with `True`, Blender gives each
   image both a `uri` and a `bufferView`, and the game refuses the file. Each image in the GLB must have a
   `bufferView` and no `uri`.

## Deliverables in this folder

- `build_notre_dame.py` — the full, rerunnable Blender script (builds the scene from empty and exports).
- `notre_dame.glb` — the model.
- `preview.png` — one render from 50° above, front three-quarter, made by the same script, in soft overcast light on a
  grey paved ground, the whole model in frame.
- `preview-top.png` — the same light, straight down, to check the footprint.
- `NOTES.md` — triangle count (total and per object), size, file size, the names of objects, parents and materials,
  what you could not do. Write it early and update it, so it exists even if the run stops.

Check your own result before you finish: re-import the GLB in a fresh Blender, print the triangle count, the bounding
box (in glTF axes: x, height, z), the object names and parents, the material names and the file size, and check that
every image has a `bufferView` and no `uri`. Use tolerances of about 0.02 for sizes. Fix what does not match this
brief.
