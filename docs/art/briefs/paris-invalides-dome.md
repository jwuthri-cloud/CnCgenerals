# Brief: Paris landmark: Invalides dome

You build ONE original 3D game model with Blender 5.3.1, headless, from a Python script that you write.
Blender: `/opt/homebrew/bin/blender -b --factory-startup --python build_invalides_dome.py`.
Work only in the current folder. No network, no downloads, no add-ons beyond what ships with Blender.
The script uses only `bpy`, `bmesh`, `mathutils` and the Python standard library.

## What it is

A landmark of a new map, central Paris, in an original real-time strategy game. The war is fictional; the city is
damaged and empty. The landmark is a set piece: units cannot enter its tiles, nothing is built on it, it stands for
the whole match in its damaged look. The player sees it from far above (a camera at 50° down, far away), so it must
be recognisable at a glance by its **silhouette and proportions**: a clean, simplified game model of public-domain
architecture, not a photogrammetric copy and not a toy.

The Dôme des Invalides (Jules Hardouin-Mansart, 1706; public domain): the domed royal chapel of the Invalides.
On this map it is a high point in the middle of player 0's half.

## Look: overcast Paris, a war-worn city

Overcast light, low saturation, matte everywhere. No glow, no emissive, no night lighting, no glossy paint.

- Limestone: Paris cream (about #D6CBB0) going grey with soot (about #8E8778), darker in the hollows and near the
  ground; visible stone courses in the texture.
- Zinc or lead roofs: grey (about #7C848B) with darker seams. Slate (about #4E5459). Ironwork dark green-black
  (about #2B302D).
- Paving: cobbles (about #6E6A63) and asphalt grey (about #4A4C4F).
- The dome: dark lead-grey ribs and panels (about #4E5459 to #5C6168) with **gilded** trophies, garlands and ribs
  (gilt about #A88A45, a dull old gold, matte, never shiny or glowing). The lantern and its spire gilt.
- Wear: soft, dark edge wear and grime toward the ground; soot streaks under ledges and openings. NOT a white or light
  speckle. Weathering darker low down, lighter high up.
- Clean of signs: no text, letters, numbers, inscriptions, dates, logos, flags, emblems, posters or plaques anywhere.
- Empty: no people, no bodies, no blood, no animals, no vehicles.

## Shape

- A **square-ish base church** two storeys high (about 1.8 high, about 4.2 × 4.2 on plan, inside the 5 × 5): a
  classical front on +Z with a two-tier portico (Doric columns below, Corinthian above, simplified), a triangular
  pediment, and projecting corner pavilions; the other faces plainer with tall windows (dark).
- On it, the **drum**: a round tower about 2.4 in diameter and 1.4 high, ringed with paired columns standing proud
  of the wall (16 to 24 columns, simplified as plain cylinders), tall windows between them, small buttress volutes
  at the foot, a balustrade at the top.
- The **attic** of the drum: a short band with small round windows (dark).
- The **dome**: tall, slightly elongated (taller than a half sphere), about 2.4 wide, its surface divided by
  **12 to 16 gilded ribs** with darker lead panels between them, gilded trophy shapes low between the ribs
  (simplified lumps and texture). This is what the player sees from above: dark dome, gold ribs.
- The **lantern**: a small open drum of columns on the dome's top with a small dome, then the **spire** with a ball
  and a plain cross-free finial (a simple gilt spike: no religious or other symbol needed) up to 7.0.
- Around it on the plinth: a paved forecourt (cobbles) on +Z with a low railing at the edge, a strip of dead lawn on
  the sides. All within 5 × 5.

## Damage (built into the one model)

- **Gilding stripped**: on one side (glTF +x) the gilt is torn off a few ribs and trophies, leaving dark lead and
  bare grey; blistered and scorched patches.
- **One hole**: a shell hole in the dome on that side, about 0.4 across, showing dark timber/iron ribs inside
  (geometry: a real opening with broken edges, dark inside, and a few broken ribs). Lead sheets peeled back around it.
- Soot on the drum below the hole, a few fallen stones and lead sheets on the forecourt (inside the footprint).

## Hard rules

1. Original model of public-domain architecture. Copy no shape from any game (no C&C, Red Alert, StarCraft or
   Warhammer), film or brand. Simplified, readable forms.
2. Units: 1 Blender unit = 1 game tile, horizontally and vertically. The street is at height 0. The footprint is
   exactly **5 × 5** (5 along glTF x, 5 along glTF z): the horizontal bounding box of the whole model is
   5 × 5 within ±0.02, and nothing sticks out (no branch, girder, debris or stair beyond it). Build a low stone
   plinth or paving slab (about 0.03 high) of exactly 5 × 5 under everything to fix this. Height: 7.0 to the tip of the spire on the lantern (within ±0.15).
3. Axes as glTF expects (Blender Z up, exported with the default "+Y up"): the main portico faces glTF +Z (Blender -Y). Pivot (origin of the root empty) at
   the ground centre: the centre of the footprint, the bottom of the plinth at height 0.
4. Triangles: **at most 20,000** in total after export (aim for 70–95 % of that). Spend them on the silhouette, not on
   hidden or tiny detail; use the texture for small relief.
5. Named parts (object names in the GLB):
   - `Paris_InvalidesDome` — the root empty, parent of everything.
   - `Dome` — the drum, the dome, the lantern and the spire (or several whose names start with `Dome`).
   - `Church` — the base church with its portico (or several whose names start with `Church`).
   - `Base` — the plinth, forecourt, railing and debris (or several whose names start with `Base`).
   No `Scaffold`, no `Rubble`, nothing to animate.
6. Materials: at most 5. Suggested names: `Stone`, `Lead`, `Gilt`, `Paving`, `Dark`. No `TeamColor` (a landmark belongs to nobody).
7. Textures: bake ONE base-colour texture for the whole model with one UV layout (Smart UV Project is fine): a
   **2048×2048** JPEG (quality about 88) with the stone courses, panel seams, relief panels, soot, streaks, soft dark
   edge wear and grime. No other textures. Pack it into the GLB. The whole GLB must be under 6 MB.
   If baking fails, fall back to flat PBR colours and say so.
8. Export one binary glTF: `invalides_dome.glb` in this folder (Y up, apply modifiers, include materials and the packed image,
   no cameras, no lights, no animation). Export with `export_keep_originals=False`: with `True`, Blender gives each
   image both a `uri` and a `bufferView`, and the game refuses the file. Each image in the GLB must have a
   `bufferView` and no `uri`.

## Deliverables in this folder

- `build_invalides_dome.py` — the full, rerunnable Blender script (builds the scene from empty and exports).
- `invalides_dome.glb` — the model.
- `preview.png` — one render from 50° above, front three-quarter, made by the same script, in soft overcast light on a
  grey paved ground, the whole model in frame.
- `preview-top.png` — the same light, straight down, to check the footprint.
- `NOTES.md` — triangle count (total and per object), size, file size, the names of objects, parents and materials,
  what you could not do. Write it early and update it, so it exists even if the run stops.

Check your own result before you finish: re-import the GLB in a fresh Blender, print the triangle count, the bounding
box (in glTF axes: x, height, z), the object names and parents, the material names and the file size, and check that
every image has a `bufferView` and no `uri`. Use tolerances of about 0.02 for sizes. Fix what does not match this
brief.
