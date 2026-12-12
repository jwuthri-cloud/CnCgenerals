# Brief: Paris damaged facade (`facade-2-damaged`)

You build ONE original 3D game model with Blender 5.3.1, headless, from a Python script that you write.
Blender: `/opt/homebrew/bin/blender -b --factory-startup --python build_facade_2_damaged.py`.
Work only in the current folder. No network, no downloads, no add-ons beyond what ships with Blender.
The script uses only `bpy`, `bmesh`, `mathutils` and the Python standard library.

## What it is

One piece of a modular kit of Paris apartment buildings of the 1860s–1900s ("Haussmann" blocks: cream limestone,
five storeys, wrought-iron balconies, a grey zinc mansard roof) for an original real-time strategy game. The map is a
compressed central Paris in a fictional war: the city is **damaged and empty** (no people, no bodies, no blood, no
animals). A game program places hundreds of these pieces on a grid of tiles to build whole city blocks, so the pieces
**must tile**: put side by side, a row of different modules must read as ONE continuous Paris street wall, with the
same cornice line, the same balcony lines, the same window rhythm and one continuous roof. The player sees them from
far above (a camera about 50° down), so the cornices, balcony lines, mansard and roofs carry the read.

This piece: **a 2-tile-wide, 2-tile-deep street facade module, standing but badly hit: shell holes, burnt windows and part of the mansard gone.**

## The shared module spec (identical in every piece of the kit; follow it to the centimetre)

Units: 1 Blender unit = 1 game tile, horizontally and vertically. The street is at height 0 (Blender z = 0).
Blender is Z up. The **street front faces Blender −Y** (it becomes glTF +Z after export with the default "+Y up").
"Depth" `d` below is the distance back from the front edge of the footprint (d = 0 at the front edge, growing
toward the back of the block).

- **Footprint**: the module's horizontal bounding box is exactly its footprint (below) within ±0.02, centred on the
  origin. Nothing sticks out. Its side faces (the party walls) are plain walls exactly on the footprint edges, so the
  next module butts against them with no gap and no overlap.
- **Facade wall plane** at d = 0.08. The cornice and the balconies project in front of it, to d = 0.00 (the front
  edge of the footprint) at most.
- **Floors** (front facade, heights in tiles):
  - Ground floor 0.00–0.45: rusticated limestone (horizontal channelled joints), tall openings (shop, door or window),
    a plain stone plinth 0.00–0.04. A thin projecting string course at 0.44–0.47 (to d = 0.05).
  - Upper floor 1: 0.45–0.80, window opening 0.50–0.75.
  - Upper floor 2: 0.80–1.13, window opening 0.84–1.07, with a moulded pediment or cornice over each window.
  - Upper floor 3: 1.13–1.44, window opening 1.17–1.38.
  - Upper floor 4: 1.44–1.72, window opening 1.48–1.66.
  - Frieze 1.72–1.80 and **main cornice 1.80–1.90**; the top of the cornice (**the eaves**) is at **exactly 1.90**,
    projecting to d = 0.00, along the whole width of the front.
- **Window rhythm**: bays every **0.50** along the front, the bay centres at 0.25 from each party wall and 0.50 apart
  (a 2-wide module has 4 bays at x = −0.75, −0.25, +0.25, +0.75; a 1-wide module 2 bays at x = −0.25, +0.25). Every
  upper window is 0.20 wide, recessed 0.03 into the wall (a real recess: reveals and sill), with tall French windows
  (dark glass `Dark`, thin mullions) and, on some windows, folding shutters open against the reveal. Stone
  surrounds 0.025 wide. Vertical stone pilaster strips at the party walls (0.04 wide).
- **Balconies**: two continuous wrought-iron balconies along the **whole width** of the front, at the floor of upper
  floor 2 (slab top at z = 0.80) and at the floor of upper floor 4 (slab top at z = 1.44): a stone slab 0.03 thick from
  the wall (d = 0.08) to d = 0.01, with small consoles under it, and a dark railing 0.09 high on its front edge. The
  railing is ONE solid thin panel (about 0.006 thick) with a top rail, whose ironwork pattern is painted dark into the
  texture (no alpha, no hundreds of bars). The balconies run to the party walls on both sides, so they continue
  unbroken into the next module.
- **Mansard roof** (zinc, `Zinc`): its section is the same along the whole module:
  - from (d = 0.08, z = 1.90) up the steep lower slope to (d = 0.20, z = 2.36),
  - then the short upper slope to (d = 0.38, z = 2.50),
  - then a **flat zinc top (terrasson) at exactly z = 2.50** from d = 0.38 to the back of the module.
  The mansard runs to the party walls on both sides. Standing seams every 0.08 down the slopes (painted darker lines
  in the texture, or shallow geometry ribs) and a thin zinc roll at the break (z = 2.36).
- **Dormers**: one per bay, centred on the bay (same x as the windows below), on the lower mansard slope: a small
  stone-or-zinc dormer with a window 0.10 wide from z = 2.00 to 2.24, a curved or triangular hood on top (top of the
  hood at most 2.34), its front face at about d = 0.12.
- **Chimney stacks**: one stack per tile of width, centred on the tile (a 2-wide module at x = −0.5 and x = +0.5; a
  1-wide module at x = 0), at d = 1.20, standing on the flat top: limestone or rendered brick, 0.16 (x) × 0.10 (d),
  top at 2.72, with 3 short dark clay pots on top up to 2.80. Nothing in the module goes above 2.80.
- **Back and sides**: the back face of the module at the back edge of the footprint is a plain limestone party wall
  from 0 up to 2.50 (the flat roof edge), with a thin coping. The two side faces are plain party walls that follow the
  mansard section on top. These faces are rarely seen: no windows, plain texture, few triangles. Close every face:
  no holes in the walls or roof when seen from any side (the inside of a shell hole or ruin is dark and closed).

## This piece

Footprint **2 × 2**: x from −1 to +1, y from −1 to +1. The street front is the face at y = −1 (so d = y + 1).

The same building as the intact modules (same floors, cornice, balcony lines, bays and roof section), then damaged:

- **Two shell holes** through the front wall: one large ragged hole about 0.35 across around upper floors 2–3 at
  x ≈ +0.45 (it eats one window and a piece of the balcony, whose railing hangs bent), one smaller about 0.18 across
  on upper floor 1 at x ≈ −0.6. Jagged stone edges with depth (the wall is 0.08 thick there); behind the holes a dark,
  closed, charred interior (a dark box; no see-through to the sky).
- **Burnt windows**: most windows of upper floors 3–4 burnt out (black, no glass), heavy black soot plumes above them
  on the stone and up onto the cornice.
- **Part of the mansard gone**: over the middle of the module (about x = −0.35 to +0.55) the mansard and the flat top
  have collapsed: the slopes are missing, a few charred rafters (thin dark beams) stand or lean across the gap, and you
  look down into a dark burnt attic floor at about z = 1.95. Keep the mansard section **intact for at least 0.3 at
  each party wall** (x from −1 to −0.7 and from +0.7 to +1): the module still joins its neighbours with the exact
  module section. One dormer is gone, one chimney stack is broken off at about 2.55.
- Ground floor: the rusticated base with two plain tall windows and a narrow door, boarded and blackened.
- `Debris`: fallen stone blocks, a piece of cornice, bent zinc sheets and broken beams heaped low along the front of
  the facade on the ground (at most 0.18 high), inside the footprint (no further out than d = 0.00).

## Look

Overcast Paris, low saturation, matte (roughness about 0.85–0.95, no metallic shine). War-worn but standing.

- Limestone: cream (about #D6CBB0), going grey with soot (about #8E8778): a soft vertical gradient of grime toward the
  ground (the lower 0.3), dark rain streaks under every cornice, sill and balcony, sooty window heads. Thin mortar
  joints (slightly darker). Soft dark edge wear on corners. **No white or light speckle.** Never near-white.
- Zinc roofs: blue-grey (about #7C848B) with darker seams, dull and stained; scorched (blackened) patches on some
  roofs.
- Ironwork (balcony railings, shopfront frames, lamps): dark green-black (about #2B302D).
- Openings: glass is dark grey-blue and dull (about #2E3438), many panes broken (black holes), some windows boarded
  with grey weathered planks.
- No text, letters, numbers, logos, signs with writing, posters, flags, emblems or house numbers anywhere. Shop
  signboards are blank painted boards.

## Hard rules

1. Original design: a plausible generic Haussmann building, no copy of any real building, game (no C&C), film or
   brand.
2. Units, footprint, axes and pivot as in the module spec. Pivot (origin of the root empty) at street level (z = 0)
   at the centre of the footprint. Export with "+Y up" so the street front (Blender −Y) becomes glTF +Z.
3. Triangles: **at most 3,000** after export (count the triangles of the re-imported GLB). Spend them on what reads
   from above: cornice, balconies, mansard, dormers, chimneys, window recesses. Flat walls are 2 triangles.
4. Named parts (object names in the GLB):
   - `Paris_Facade2Damaged` — the root empty, parent of everything, at the origin, no rotation, scale 1.
   - `Walls` — the facade, party walls, back wall, cornice, balcony slabs and all fixed stone details (one object,
     or several whose names start with `Walls`).
   - `Roof` — the mansard, the flat zinc top, dormers and chimney stacks (or several objects starting with `Roof`).
   - `Ironwork` — the balcony railings and other ironwork.
   - `Debris` — the fallen stone, beams and roof sheets on the ground in front.
   Do NOT name any object `Rubble` or `Scaffold` (the game hides nodes with those names); for fallen stone use
   `Debris`.
5. Materials: at most 5, from this list (use the names exactly; use only those you need): `Stone` (limestone walls,
   cornices, balcony slabs, chimneys), `Zinc` (roofs, dormer hoods), `Iron` (railings, shopfront frames, lamp
   brackets), `Dark` (glass, openings, the dark inside of holes), `Trim` (painted wood: shopfronts, awnings, shutters,
   doors, boards). All of them use the SAME single base-colour texture (one UV layout for the whole model).
6. Texture: ONE base-colour texture, **1024 × 1024**, JPEG quality about 88, packed into the GLB. Paint it with
   Python (write pixel values into an image you create; procedural noise and gradients are fine) or bake it; either
   way the colours above, soot gradients, streaks and wear are in that texture. No normal or roughness maps. If you
   cannot make a texture, fall back to flat colours and say so.
7. Export one binary glTF: `facade-2-damaged.glb` in this folder (Y up, modifiers applied, materials and packed image, no cameras,
   no lights, no animation). Export with `export_keep_originals=False`: every image in the GLB must have a
   `bufferView` and no `uri`. The whole GLB must be under 1.5 MB.

## Deliverables in this folder

- `build_facade_2_damaged.py` — the full, rerunnable Blender script (it builds the scene from empty and exports).
- `facade-2-damaged.glb` — the model.
- `preview.png` — one render from 50° above, front three-quarter (from the street side), soft overcast light on a
  grey asphalt ground, made by the same script.
- `NOTES.md` — the triangle count (total and per object), the bounding box, the file size, the object names and
  parents, the material names, what you could not do. Write it early and update it, so it exists even if the run
  stops.

Check your own result before you finish: re-import the GLB in a fresh Blender, print the triangle count, the
bounding box (it must be the footprint within ±0.02; z from 0), the object names and parents, the material names and
the file size, and check that every image has a `bufferView` and no `uri`. Also check the tiling edges: the section
of the roof and cornice on each party wall must match the module spec. Fix what does not match this brief.
