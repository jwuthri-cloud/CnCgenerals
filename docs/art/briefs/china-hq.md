# Brief: China Headquarters

You build ONE original 3D game model with Blender 5.3.1, headless, from a Python script that you write.
Blender: `/opt/homebrew/bin/blender -b --factory-startup --python build_hq.py`.
Work only in the current folder. No network, no downloads, no add-ons beyond what ships with Blender.
The script uses only `bpy`, `bmesh`, `mathutils` and the Python standard library.

## What it is

The Headquarters of the China army in an original real-time strategy game set in 2041. It is the first building of
a base: it builds the harvesters, and the harvesters ("Ore Loaders", small wheeled loaders with a tipping hopper)
drive to it to unload crystals. The player sees it from far above (a camera at 50° down), so it must read at a
glance.

China's architecture is **scale and industry**: big corrugated-steel sheds, gantry cranes, conveyors and heavy power
hardware. The faction's tell, seen from above, is **wide repeating roofs and cranes**. This HQ is a large industrial
hall with a gantry crane over it, a conveyor or loading bay where the Ore Loader unloads, and a vehicle exit.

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

- A large hall that fills most of the 4 × 4 footprint. Its roof is **three or four wide, parallel, repeating bays**
  (gabled or sawtooth with clerestory strips), all the same, side by side: this repetition is the main thing a
  player sees from above. Walls about 1.0–1.3 high, ridges about 1.4–1.7.
- A **gantry crane** over the hall: two tall legs or rails on the sides, a heavy box-girder bridge spanning the whole
  hall, a trolley with a hook block on the bridge. It is the tallest part (about 2.0–2.4). It must be clearly visible
  from above, crossing the roofs.
- The **vehicle exit**: a large roll-up door in the middle of the front wall, wide enough for a tank (about 1.1 wide,
  0.8 high), with a steel frame, a small apron and bollards.
- The **ore bay**: on one side wall, near the back, a low receiving hopper at ground level where the Ore Loader tips
  its load, with a covered conveyor rising from it into the hall wall. A few pale teal crystals (about #59C7B8) may lie
  in the receiving hopper; nowhere else.
- **Heavy power hardware** on the other side or the back: a transformer yard with two or three transformers, insulator
  stacks, cable trays running into the hall, a tall steel exhaust stack.
- Details: roof ventilators, a stair tower or ladders with cages, walkways along the crane rails, pipes, side
  doors, lamps on brackets, crates, a parked forklift-sized pallet stack, drums. Proportions realistic.

## Hard rules

1. Original design. Copy no shape from any game (no C&C, Red Alert, StarCraft or Warhammer), film or brand, and no
   real building exactly. No logos, emblems, stars, flags, letters, numbers or markings of any kind. No text.
2. Units: 1 Blender unit = 1 game tile. The footprint is a SQUARE of exactly 4.0 × 4.0: the horizontal bounding box of
   the whole model (all parts, the Scaffold and Rubble included) is 4.0 × 4.0 within ±0.02, and nothing sticks out.
   Build a low concrete foundation curb (about 0.04 high) of exactly 4.0 × 4.0 under everything to fix this. Total
   height 1.5 to 2.5 (the crane is the top).
3. Axes as glTF expects: the FRONT (the vehicle exit door) faces glTF +Z. In Blender (Z up) that is the -Y axis before
   export with the default "+Y up" export option. Pivot (origin of the root) at the ground centre: the centre of the
   footprint, the bottom of the foundation at height 0.
4. Triangles: 12,000 to 20,000 in total after export, the Scaffold and Rubble included (each of those two at most
   about 2,500).
5. Named parts (object names in the GLB). Every moving part is its own object, with its origin on its pivot or on
   the line it moves along:
   - `ChinaHQ` — the root empty, parent of everything.
   - `Hall` — the walls, roofs, foundation and all fixed details (one object, or several whose names start with
     `Hall`).
   - `Door` — the roll-up door panel of the vehicle exit (it slides up). Origin at the top middle of the opening.
   - `Crane` — the gantry crane's bridge and legs (it travels front to back). `Hoist` — the trolley with the hook,
     a child of `Crane` (it travels across the bridge).
   - `Conveyor` — the belt of the ore bay's conveyor (the game may scroll or move it). The frame may stay in `Hall`.
   - `Fan_1`, `Fan_2`, … — two to four roof ventilator rotors, each with its origin on its spin axis (vertical).
   - `Scaffold` — the under-construction look: steel scaffolding with planks and a few braces wrapping the outline of
     the hall, as if it were half built. A separate object, child of the root, inside the 4 × 4 footprint. Export it
     visible; the game hides it.
   - `Rubble` — the destroyed look: a low field of broken wall panels, bent roof sheets, fallen beams and concrete
     chunks inside the footprint, at most about 0.5 high. A separate object, child of the root. Export it visible;
     the game hides it.
6. Materials. At most 7 materials. One of them must be named exactly `TeamColor`: panels that take the army colour
   (the game tints it). Put `TeamColor` on large panels visible from above, NOT flags: for example one roof bay's
   end panels or a band of wall cladding and the crane bridge's side plates, about 8–15 % of the visible top area.
   Give it a mid-grey base colour with the same wear and dust as the rest. The other materials are named `Paint`
   (walls, textured), `Roof`, `Steel`, `Concrete`, `Dark`, `Glass` (or a subset; the crystals may use `Glass` or a
   faint `Ore`, inside the 7).
7. Textures: bake ONE texture set for the whole model with one UV layout (Smart UV Project is fine):
   - a 2048×2048 base-colour texture with the cladding ribs, panel seams, streaks, soft dark edge wear and dust,
     saved as JPEG (quality about 88);
   - optionally one 1024×1024 roughness map (JPEG).
   No other textures. Pack the images into the GLB. The whole GLB must be under 4 MB.
   If baking fails, fall back to flat PBR colours and say so.
8. Export one binary glTF: `hq.glb` in this folder (Y up, apply modifiers, include materials and packed images, no
   cameras, no lights, no animation). Export with `export_keep_originals=False`: with `True`, Blender gives each image
   both a `uri` and a `bufferView`, and the game refuses the file. Each image in the GLB must have a `bufferView` and no
   `uri`.

## Deliverables in this folder

- `build_hq.py` — the full, rerunnable Blender script (builds the scene from empty and exports).
- `hq.glb` — the model.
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
