# Brief: USA Missile Battery

You build ONE original 3D game model with Blender 5.3.1, headless, from a Python script that you write.
Blender: `/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_missile-battery.py`.
Work only in the current folder. No network, no downloads, no add-ons beyond what ships with Blender.

## What it is

The Missile Battery of the USA army in an original real-time strategy game set in a present-day desert war: its
defence: a rocket launcher that fires at ground and air targets. The player sees it from far above (a camera about 50° down, the building about 125 pixels
wide on screen), so it must read at a glance as what it is, and as a USA building.

It belongs to the same army as the USA Headquarters in the second attached picture (already approved): same
architecture, same tan paint, same wear, same kind and density of detail. Put it next to that HQ in your
head: it must look like the next building of the same base. The first attached picture is the game at its
current look: sun-baked desert ground under a hard noon sun. The building must sit in that light without
looking bright or plastic.

## USA architecture: reach, expeditionary modules

The USA army builds fast, from parts flown in: shipping-container-sized prefab modules, composite and
corrugated panels, gravel-filled barrier walls (wire-mesh baskets lined with fabric and filled with earth),
clean tan or coyote-brown surfaces. Its tell, the thing that says "USA" from far above, is **tall antenna
masts and a radar dome**: every USA building carries at least one of them.

The Missile Battery is:
- **A box launcher** of 4 to 6 square missile canisters (with end caps, side rails, cable runs) in a
  steel cradle, on **a turntable**: a round armoured base ring with a low pedestal, side yokes that hold the
  launcher box, a small electronics box and a cable drum. At rest the launcher points to the FRONT, raised
  about 20 degrees.
- **A ring of gravel-filled barrier walls** (wire-mesh baskets lined with fabric) around the turntable,
  about 0.5 high, with a narrow gap at the back for the crew and a concrete or gravel floor inside.
- **A small radar panel** (a flat rectangular phased-array face on a short mast or post with a cable
  junction box), beside the turntable, the tallest element (the army's tell; it may be a mast with a small
  radome on top).
  Dressing: a generator box, a stack of spare missile canisters on a pallet, a crew step ladder.

## Look: grounded modern military

Not a toy, not sci-fi, not a fantasy fortress. It must look like a real, used, present-day Western forward
operating base facility, but its exact layout and shapes are your own design (see the hard rules). It is a lower, smaller building than the Headquarters in the second picture, and clearly from the same army.

- Paint: flat desert tan / khaki / coyote (about #B59E76, #A89270, #8E7A5A), low saturation, matte.
  Olive drab accents (about #5E6146) on a few parts: netting, some crates, generator, fabric. Dark gunmetal
  (about #2E2F2C) for doors, vents, cable, mast lattice, dishes' backs. Barrier walls: beige fabric and grey
  wire mesh. Radar domes: dusty off-white, not shiny.
- Wear: dust and dried mud toward the bottom of every wall, sun-bleached roofs, streaks under the AC units,
  chipped edges. No rust, no graffiti.
- Readable panel lines, ribbed container walls, door frames, bolts, ladders, railings on the roof edges.
- No orange, no yellow, no hazard stripes, no emblems, no flags, no text, no numbers.

## Hard rules

1. Original design. Nothing copied from Command & Conquer, Red Alert, StarCraft, Warhammer or any other game,
   film, kit or brand; no copy of a specific real site. No text, no numbers, no insignia, no flags, no emblems.
2. Units: 1 Blender unit = 1 game tile. Footprint EXACTLY 2.0 × 2.0: every part of the model (guy wires,
   Scaffold, Rubble included) fits inside the square from -1 to +1 on both horizontal axes, and the model
   fills that square (the bounding box seen from above is 2.0 × 2.0 within 0.02). Height: the launcher and the barriers between 0.8 and 1.4; the radar mast may reach up to 1.8.
3. Axes as glTF expects: the FRONT of the building (the side the launcher faces at rest) points along glTF +Z. In Blender (Z up)
   that is the -Y axis, with the default "+Y up" export option. Pivot of the root at the ground centre of the
   footprint; the lowest point of the model at height 0 (the ground): nothing below it. Keep the base flat:
   the game sets it on a concrete slab.
4. Triangles: 6,000 to 12,000 in total after export, Scaffold and Rubble included.
5. Named parts (object names in the GLB):
   - `MissileBattery` — the root empty, parent of everything.
   - `Base` — everything that does not move and is not listed below.
   - `Turret` — the turntable with the yokes (everything that yaws), origin on its vertical axis.
   - `Gun` — the launcher box with its canisters, a CHILD of `Turret`, origin on the horizontal elevation
     axis through the yokes; it pitches.
   - `Masts` — the radar panel and its mast (it does not move; a separate object so the game can find it).
   - `Scaffold` — the under-construction look: a scaffolding frame of thin poles and planks and a few
     unfinished wall panels on the footprint, about 0.9 high. A separate object, hidden in the preview.
   - `Rubble` — the destroyed look: a low heap of broken panels, bent container walls, spilt gravel and a
     fallen mast on the footprint, no higher than 0.35. A separate object, hidden in the preview.
   Every moving part is a separate object with its origin on its axis, as listed. `Scaffold` and `Rubble`
   must be exported (do not leave them out of the GLB), each as its own object, children of `MissileBattery`.
6. Materials: at most 6. One must be named exactly `TeamColor`: the parts that take the army colour (the game
   tints them). Put it on a few panels that read from above: for example a stripe on a module roof and the
   fabric of an awning. About 8–12 % of the visible top area, no more: the building must stay tan. Give it a
   light grey base colour (#9A9A9A) and the same wear as the rest. The other materials are named `Paint`,
   `Olive`, `Dark`, `Metal`, `Glass` (or a subset).
7. Textures: bake ONE texture set for the whole model with one UV layout (Smart UV Project is fine): a
   2048×2048 base colour that shows the panel lines, edge wear, dust and grime, and a 1024×1024 roughness map.
   A normal map (1024 or 2048) for panel lines is welcome if you can bake it. Pack the images into the GLB.
   Export the colour images as JPEG (glTF export option `export_image_format='JPEG'`), the normal map may stay
   PNG. The whole GLB must stay under 5 MB. If baking fails, fall back to flat PBR colours and say so.
8. Export one binary glTF: `missile-battery.glb` in this folder (Y up, apply modifiers, keep the object hierarchy and the
   names above, include materials and packed images, no cameras, no lights, no animation).

## Deliverables in this folder

- `build_missile-battery.py` — the full, rerunnable Blender script (builds the scene from empty and exports).
- `missile-battery.glb` — the model.
- `preview.png` — one render from 50° above, front three-quarter, under a hard warm sun on a sandy ground,
  made by the same script, with Scaffold and Rubble hidden.
- `preview-states.png` — Scaffold alone and Rubble alone, side by side, same camera.
- `NOTES.md` — triangle count (total and for Scaffold and Rubble), size, file size, the names of objects and
  materials with their parents, the pivots of the moving parts, what you could not do.

Check your own result before you finish: re-import the GLB in a fresh Blender, print the triangle count, the
bounding box, the object names with their parents and the material names, and fix what does not match this
brief. Look at your preview next to the HQ picture: if the building reads as a toy (too clean, too saturated,
too rounded), as sci-fi, or not as the same army as the HQ, fix it.
