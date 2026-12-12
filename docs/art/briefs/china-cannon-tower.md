# Brief: China Cannon Tower

You build ONE original 3D game model with Blender 5.3.1, headless, from a Python script that you write.
Blender: `/opt/homebrew/bin/blender -b --factory-startup --python build.py`.
Work only in the current folder. No network, no downloads, no add-ons beyond what ships with Blender.
The script uses only `bpy`, `bmesh`, `mathutils` and the Python standard library.

This folder holds a reference from the same army: `reference_hq.py` (the Blender script that made the China
Headquarters) and `reference_hq.png` (its preview). Your building must read as the SAME faction next to it: reuse
that script's palette, material set-up, texture baking, wear, dust and export code. Do not copy its layout. One fix: the HQ's roofs
came out a little pale and clean; make your roofs slightly darker and dustier, with more grime in the valleys.

## What it is

A defensive gun tower of the China army: one long cannon that fires at ground targets. It turns to aim. It is part of an original real-time strategy game set in 2041. The player sees it from far above (a camera
at 50° down), so it must read at a glance. It is smaller and lower than the Headquarters.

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

- A squat square **tower** (about 1.3 × 1.3 at the base, tapering slightly) on a concrete footing that fills the
  2 × 2 foundation. The lower part is clad in **corrugated steel** with vertical ribs; the upper part is cast concrete
  with steel bands, firing-step vents and a steel parapet. The top platform is at about 0.9–1.0.
- An **enclosed turret** on a heavy ring on top: slab-sided welded armour plates (flat, faceted, low and wide, about
  0.75 wide), a commander's hatch, vision blocks, a smoke-grenade rack, one **long cannon** (a thick barrel with a
  thermal sleeve and a muzzle brake) pointing to the FRONT. The barrel must stay inside the 2 × 2 footprint.
- A **small ammunition davit crane** (a steel jib with a hoist) at one back corner of the platform, over a small
  corrugated ammunition shed with a ribbed roof at the base: this gantry/crane is the faction tell.
- Details: a ladder with a cage, a steel door at the base, sandbags, ammunition crates, cable conduit, lamps.
- Proportions realistic. Heights 1.2 to 1.8.

## Hard rules

1. Original design. Copy no shape from any game (no C&C, Red Alert, StarCraft or Warhammer), film or brand, and no
   real building exactly. No logos, emblems, stars, flags, letters, numbers, signs or markings of any kind. No text.
2. Units: 1 Blender unit = 1 game tile. The footprint is a SQUARE of exactly 2.0 × 2.0: the horizontal bounding box
   of the whole model (all parts, the Scaffold and Rubble included) is 2.0 × 2.0 within ±0.02, and nothing sticks
   out. Build a low concrete foundation curb (about 0.04 high) of exactly 2.0 × 2.0 under everything to fix this.
   Heights 1.2 to 1.8.
3. Axes as glTF expects: the FRONT faces glTF +Z. In Blender (Z up) that is the -Y axis before export with the
   default "+Y up" export option. Pivot (origin of the root) at the ground centre: the centre of the footprint, the
   bottom of the foundation at height 0.
4. Triangles: 6,000 to 12,000 in total after export, the Scaffold and Rubble included (each of those two at most
   about 1,500).
5. Named parts (object names in the GLB). Every moving part is its own object, with its origin on its pivot or on
   the line it moves along:
   - `ChinaCannonTower` — the root empty, parent of everything.
   - `Hall` — the fixed structure and all fixed details (one object, or several whose names start with `Hall`).
   - `Turret` — the turret housing (it yaws). Origin on its vertical yaw axis at the top of the ring.
   - `Gun` — the cannon barrel and its mantlet (it pitches), a child of `Turret`. Origin on its horizontal trunnion
     axis.
   - `Scaffold` — the under-construction look: steel scaffolding with planks and a few braces wrapping the outline of
     the building, as if it were half built. A separate object, child of the root, inside the footprint. Export it
     visible; the game hides it.
   - `Rubble` — the destroyed look: a low field of broken wall panels, bent sheets, fallen beams and concrete chunks
     inside the footprint, at most about 0.4 high. A separate object, child of the root. Export it visible; the game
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
8. Export one binary glTF: `cannon-tower.glb` in this folder (Y up, apply modifiers, include materials and packed images, no
   cameras, no lights, no animation). Export with `export_keep_originals=False`: with `True`, Blender gives each image
   both a `uri` and a `bufferView`, and the game refuses the file. Each image in the GLB must have a `bufferView` and no
   `uri`.

## Deliverables in this folder

- `build.py` — the full, rerunnable Blender script (builds the scene from empty and exports).
- `cannon-tower.glb` — the model.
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
