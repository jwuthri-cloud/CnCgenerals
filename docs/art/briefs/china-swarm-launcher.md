# Brief: China Swarm Launcher

You build ONE original 3D game model with Blender 5.3.1, headless, from a Python script that you write.
Blender: `/opt/homebrew/bin/blender -b --factory-startup --python build.py`.
Work only in the current folder. No network, no downloads, no add-ons beyond what ships with Blender.
The script uses only `bpy`, `bmesh`, `mathutils` and the Python standard library.

This folder holds a reference from the same army: `reference_hq.py` (the Blender script that made the China
Headquarters) and `reference_hq.png` (its preview). Your building must read as the SAME faction next to it: reuse
that script's palette, material set-up, texture baking, wear, dust and export code. Do not copy its layout. One fix: the HQ's roofs
came out a little pale and clean; make your roofs slightly darker and dustier, with more grime in the valleys.

## What it is

The superweapon of the China army: it fires a swarm of hundreds of small loitering munitions at once. It is the most
striking building of the set, but still a grounded industrial military facility. It is part of an original real-time strategy game set in 2041. The player sees it from far above (a camera
at 50° down), so it must read at a glance. It has the same 4 × 4 footprint as the Headquarters and the most striking silhouette of the set.

China's architecture is **scale and industry**: big corrugated-steel sheds, gantry cranes, conveyors and heavy power
hardware, built big and in numbers. The faction's tell, seen from above, is **wide repeating roofs and cranes**: every
China building has a crane or gantry, and repeating identical roof bays or units.

## Look: grounded modern military realism

The game is a sun-baked desert battlefield under a hard noon sun, with low saturation. The building must look like a
real, used military-industrial facility of the same army as the China tank (pale sand-grey with olive and brown
camouflage). It must NOT look like a toy, a cartoon or sci-fi. No glowing parts.

- Walls: corrugated steel cladding in a dull grey-green (about #7A8070), matte, with vertical ribs that read from
  above. Lower walls and corners: concrete or a steel skirt in dusty sand-grey (about #A8A08C).
- Roofs: corrugated steel in a lighter weathered grey (about #8E9184), with darker seams, rust-brown streaks
  (about #6A5440, faint), and sand dust gathered in the valleys.
- Steel structure (crane, columns, stairs, rails, conveyor frame): a faded olive (about #4E5138) or dark grey
  (about #45463F), with soft dark edge wear.
- Wear: soft, dark edge wear along hard edges. NOT a white or light speckle. Dirt streaks under roof edges and
  vents, oil stains on the ground near the doors.
- Dust: a strong sand-coloured dust gradient toward the ground on every wall. The building must not look clean or
  near-white.
- Glass: few, small, dark green-blue, dusty. Saturation low everywhere. No hazard stripes, no bright colours, no
  glossy paint.

## Shape

- A heavy concrete **launch deck** filling most of the footprint, with blast walls and drainage channels.
- In the middle, a large raised **launcher block** (about 2.0 × 2.0, top about 0.6–0.8): an armoured steel box whose
  top is a grid of **about 6 × 6 identical small square launch hatches**, each a hinged steel lid with a raised frame.
  Beside it, open **reload racks** of many small munition tubes (rows of tiny round openings) and a cart with a few
  folded-wing loitering munitions (small canisters). It must read as "hundreds of small munitions".
- A big **reload gantry crane** over the launcher block: two steel rails on the deck, two braced portal legs, a heavy
  box-girder bridge and a trolley with a spreader for munition crates. It is the tallest part (about 2.2–2.4).
- A **corrugated control shed** at one side with a **three-bay repeating roof**, and a **radar** (a rectangular array
  on a short lattice mast) beside it.
- Details: cable trenches, a transformer, munition crates, stairs and walkways along the block, lamp masts.
- Proportions realistic. Heights 1.0 to 2.4 (the crane is the top).

## Hard rules

1. Original design. Copy no shape from any game (no C&C, Red Alert, StarCraft or Warhammer), film or brand, and no
   real building exactly. No logos, emblems, stars, flags, letters, numbers, signs or markings of any kind. No text.
2. Units: 1 Blender unit = 1 game tile. The footprint is a SQUARE of exactly 4.0 × 4.0: the horizontal bounding box
   of the whole model (all parts, the Scaffold and Rubble included) is 4.0 × 4.0 within ±0.02, and nothing sticks
   out. Build a low concrete foundation curb (about 0.04 high) of exactly 4.0 × 4.0 under everything to fix this.
   Heights 1.0 to 2.4 (the crane is the top).
3. Axes as glTF expects: the FRONT faces glTF +Z. In Blender (Z up) that is the -Y axis before export with the
   default "+Y up" export option. Pivot (origin of the root) at the ground centre: the centre of the footprint, the
   bottom of the foundation at height 0.
4. Triangles: 12,000 to 20,000 in total after export, the Scaffold and Rubble included (each of those two at most
   about 2,500).
5. Named parts (object names in the GLB). Every moving part is its own object, with its origin on its pivot or on
   the line it moves along:
   - `ChinaSwarmLauncher` — the root empty, parent of everything.
   - `Hall` — the fixed structure and all fixed details (one object, or several whose names start with `Hall`).
   - `Hatches` — ALL the hatch lids of the launcher block in ONE object (the game opens or raises them together). Origin at
     the centre of the block's top surface.
   - `Crane` — the reload gantry: legs, bridge and trolley (it travels front to back on its rails). Origin at deck
     height, centred between the two rails under the bridge. The rails stay in `Hall`.
   - `Scaffold` — the under-construction look: steel scaffolding with planks and a few braces wrapping the outline of
     the building, as if it were half built. A separate object, child of the root, inside the footprint. Export it
     visible; the game hides it.
   - `Rubble` — the destroyed look: a low field of broken wall panels, bent sheets, fallen beams and concrete chunks
     inside the footprint, at most about 0.5 high. A separate object, child of the root. Export it visible; the game
     hides it.
6. Materials. At most 6 materials. One of them must be named exactly `TeamColor`: panels that take the army colour
   (the game tints it). Put `TeamColor` on large panels visible from above, NOT flags: for example one roof bay or a
   band of wall cladding and a crane or gantry beam's side plates, 8–12 % of the visible top area. Give it a mid-grey
   base colour with the same wear and dust as the rest. The others are a subset of `Paint`, `Roof`, `Steel`,
   `Concrete`, `Dark`, `Glass`.
7. Textures: bake ONE texture set for the whole model with one UV layout (Smart UV Project is fine):
   - a 2048×2048 base-colour texture with the cladding ribs, panel seams, streaks, soft dark edge wear and dust,
     saved as JPEG (quality about 88);
   - optionally one 1024×1024 roughness map (JPEG).
   No other textures. Pack the images into the GLB. The whole GLB must be under 5 MB.
   If baking fails, fall back to flat PBR colours and say so.
8. Export one binary glTF: `swarm-launcher.glb` in this folder (Y up, apply modifiers, include materials and packed images, no
   cameras, no lights, no animation). Export with `export_keep_originals=False`: with `True`, Blender gives each image
   both a `uri` and a `bufferView`, and the game refuses the file. Each image in the GLB must have a `bufferView` and no
   `uri`.

## Deliverables in this folder

- `build.py` — the full, rerunnable Blender script (builds the scene from empty and exports).
- `swarm-launcher.glb` — the model.
- `preview.png` — one render from 50° above, front three-quarter, made by the same script, in a hard noon sun on
  desert ground, with `Scaffold` and `Rubble` hidden.
- `preview-states.png` — one render of the same view showing only `Scaffold` and `Rubble` side by side (two copies,
  or two renders composed), to check the two states.
- `NOTES.md` — triangle count (total and per object), size, file size, the names of objects, parents and
  materials, the pivots of the moving parts, what you could not do. Write it early and update it, so it exists even
  if the run stops.

Check your own result before you finish: re-import the GLB in a fresh Blender, print the triangle count, the
bounding box, the object names and parents, the material names and the file size, and check that every image has a
`bufferView` and no `uri`. Use tolerances of about 0.02 for sizes. Fix what does not match this brief.
