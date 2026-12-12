# Brief: USA Headquarters (expeditionary command base)

You build ONE original 3D game model with Blender 5.3.1, headless, from a Python script that you write.
Blender: `/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_hq.py`.
Work only in the current folder. No network, no downloads, no add-ons beyond what ships with Blender.

## What it is

The Headquarters of the USA army in an original real-time strategy game set in a present-day desert war. It
is the army's first building: the command post, the place where the army's resource trucks unload ore, and
the place where those trucks are built and drive out. The player sees it from far above (a camera about 50°
down, the building about 250 pixels wide on screen), so it must read at a glance as "the USA command base".

It belongs to the same army as the USA main battle tank in the second attached picture: same tan paint, same
wear, same kind of detail. The first attached picture is the game at its current look: sun-baked desert
ground under a hard noon sun. The building must sit in that light without looking bright or plastic.

## USA architecture: reach, expeditionary modules

The USA army builds fast, from parts flown in: shipping-container-sized prefab modules, composite and
corrugated panels, gravel-filled barrier walls (wire-mesh baskets lined with fabric and filled with earth),
clean tan or coyote-brown surfaces. Its tell, the thing that says "USA" from far above, is **tall antenna
masts and a radar dome**.

The HQ is:
- **Command modules** around a central radar: three to five prefab modules (box-shaped, ribbed or panelled
  walls, flat roofs with air-conditioning units, cable trays, small doors with steps, few small windows), some
  stacked two high, joined by short covered walkways.
- **A radar dome** (a white-grey or light-tan faceted geodesic sphere on a short cylindrical base or a low
  tower) that is the tallest solid thing, near the middle or a back corner.
- **Two or three tall, thin antenna masts** (lattice or tubular, with guy wires and a few small dishes or
  whip antennas on them), the tallest elements of all, and a satellite dish on a module roof.
- **A vehicle exit** at the FRONT: a wide opening in the barrier wall (or a roll-up door in a large vehicle
  bay module) through which trucks drive out, with a ramp or packed-gravel apron.
- **A drop-off bay** where the ore truck unloads: an open receiving hopper or tipping pit with a low concrete
  or steel rim, a short conveyor running from it into a module, on the RIGHT side of the front half
  (as seen from the front), reachable from outside.
- **A perimeter** of gravel-filled barrier wall segments along part of the edge (not a closed wall: leave the
  vehicle exit and the drop-off bay open), plus small dressing: a generator, fuel bladder or tank, stacked
  crates, a floodlight pole, camouflage netting over one module.

## Look: grounded modern military

Not a toy, not sci-fi, not a fantasy fortress. It must look like a real, used, present-day Western forward
operating base, but its exact layout and shapes are your own design (see the hard rules).

- Paint: flat desert tan / khaki / coyote (about #B59E76, #A89270, #8E7A5A), low saturation, matte.
  Olive drab accents (about #5E6146) on a few parts: netting, some crates, generator, fabric. Dark gunmetal
  (about #2E2F2C) for doors, vents, cable, mast lattice, dishes' backs. Barrier walls: beige fabric and grey
  wire mesh. Radar dome: dusty off-white, not shiny.
- Wear: dust and dried mud toward the bottom of every wall, sun-bleached roofs, streaks under the AC units,
  chipped edges. No rust, no graffiti.
- Readable panel lines, ribbed container walls, door frames, bolts, ladders, railings on the roof edges.
- No orange, no yellow, no hazard stripes, no emblems, no flags, no text, no numbers.

## Hard rules

1. Original design. Nothing copied from Command & Conquer, Red Alert, StarCraft, Warhammer or any other game,
   film, kit or brand; no copy of a specific real base. No text, no numbers, no insignia, no flags.
2. Units: 1 Blender unit = 1 game tile. Footprint EXACTLY 4.0 × 4.0: every part of the model (walls,
   masts' guy wires, Scaffold, Rubble included) fits inside the square from -2 to +2 on both horizontal axes,
   and the model fills that square (the bounding box seen from above is 4.0 × 4.0 within 0.02). Height: the
   modules and the dome between 1.5 and 2.5; the antenna masts may reach up to 3.0.
3. Axes as glTF expects: the FRONT of the building (the vehicle exit) points along glTF +Z. In Blender (Z up)
   that is the -Y axis, with the default "+Y up" export option. Pivot of the root at the ground centre of the
   footprint; the lowest point of the model at height 0 (the ground). Keep the base flat: the game sets it on
   a concrete slab.
4. Triangles: 12,000 to 20,000 in total after export, Scaffold and Rubble included.
5. Named parts (object names in the GLB):
   - `HQ` — the root empty, parent of everything.
   - `Base` — the modules, walls, bay, dressing: everything that does not move and is not listed below.
   - `Radar` — the rotating part of the radar (or the dome itself if it turns), a separate object whose
     origin is on its vertical rotation axis.
   - `Dish` — the satellite dish on a module roof, origin on its turning axis.
   - `Door` — the vehicle exit's roll-up door or gate panels (one object, or objects whose names start with
     `Door`), origin at the hinge or the top roller.
   - `Conveyor` — the drop-off bay's moving belt (a separate object, for a later scrolling animation).
   - `Masts` — the antenna masts (they do not move; a separate object so the game can find them).
   - `Scaffold` — the under-construction look: a scaffolding frame of thin poles and planks and a few
     unfinished wall panels on the footprint, about 1.5 high. A separate object, hidden in the preview.
   - `Rubble` — the destroyed look: a low heap of broken panels, bent container walls, spilt gravel and a
     fallen mast on the footprint, no higher than 0.6. A separate object, hidden in the preview.
   `Scaffold` and `Rubble` must be exported (do not leave them out of the GLB), each as its own object,
   children of `HQ`.
6. Materials: at most 6. One must be named exactly `TeamColor`: the parts that take the army colour (the game
   tints them). Put it on a few panels that read from above: for example a stripe on two module roofs and the
   fabric of one awning. About 8–12 % of the visible top area, no more: the building must stay tan. Give it a
   light grey base colour (#9A9A9A) and the same wear as the rest. The other materials are named `Paint`,
   `Olive`, `Dark`, `Metal`, `Glass` (or a subset).
7. Textures: bake ONE texture set for the whole model with one UV layout (Smart UV Project is fine): a
   2048×2048 base colour that shows the panel lines, edge wear, dust and grime, and a 1024×1024 roughness map.
   A normal map (1024 or 2048) for panel lines is welcome if you can bake it. Pack the images into the GLB.
   Export the colour images as JPEG (glTF export option `export_image_format='JPEG'`), the normal map may stay
   PNG. The whole GLB must stay under 5 MB. If baking fails, fall back to flat PBR colours and say so.
8. Export one binary glTF: `hq.glb` in this folder (Y up, apply modifiers, keep the object hierarchy and the
   names above, include materials and packed images, no cameras, no lights, no animation).

## Deliverables in this folder

- `build_hq.py` — the full, rerunnable Blender script (builds the scene from empty and exports).
- `hq.glb` — the model.
- `preview.png` — one render from 50° above, front three-quarter, under a hard warm sun on a sandy ground,
  made by the same script, with Scaffold and Rubble hidden.
- `preview-states.png` — Scaffold alone and Rubble alone, side by side, same camera.
- `NOTES.md` — triangle count (total and for Scaffold and Rubble), size, file size, the names of objects and
  materials with their parents, the pivots of the moving parts, what you could not do.

Check your own result before you finish: re-import the GLB in a fresh Blender, print the triangle count, the
bounding box, the object names with their parents and the material names, and fix what does not match this
brief. Look at your preview next to the tank picture: if the base reads as a toy (too clean, too saturated,
too rounded) or not as the same army as the tank, fix it.
