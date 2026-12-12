# Brief: USA Glide Strike Silo

You build ONE original 3D game model with Blender 5.3.1, headless, from a Python script that you write.
Blender: `/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_glide-strike-silo.py`.
Work only in the current folder. No network, no downloads, no add-ons beyond what ships with Blender.

## What it is

The Glide Strike Silo of the USA army in an original real-time strategy game set in a present-day desert war: its
superweapon: a hardened launch site for one hypersonic glide warhead; it is the most striking building of the army and must read as a great threat from far above. The player sees it from far above (a camera about 50° down, the building about 250 pixels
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

The Glide Strike Silo is:
- **A hardened silo** in the middle: a raised, heavy concrete silo collar (a thick square or octagonal
  block about 1.1 to 1.3 high, with sloped earth-and-concrete sides, armoured edges and blast deflectors),
  with **a flush armoured hatch in two sliding halves** on its flat top (thick steel plates with grooves,
  on rails that run left and right past the collar edges, with the open space for the halves to slide to).
- **The missile** inside the collar, under the hatch: a slim booster with a wedge-shaped glide vehicle on
  top (dark grey heat-resistant tip, tan or off-white body), standing upright, its tip just below the hatch,
  entirely inside the collar so that it is hidden while the hatch is closed. The collar is hollow above the
  missile's base (a shaft); the missile's base is at ground height.
- **An erector frame**: a tall steel lattice frame lying beside or leaning over the silo on hinges, with
  hydraulic rams and cable runs, at one side.
- **A cluster of support modules** (prefab modules, some stacked, with AC units, cable trays, a blast door)
  at the back, with **a radar dome** on top or beside them.
- **Two tall antenna masts** (lattice, guy wires, small dishes), the tallest elements.
- **Gravel-filled barrier walls** along most of the edge, with an entry at the front.
  Dressing: floodlight poles, a fuel tank, a cable drum, security fence segments. It must be the most
  imposing silhouette of the set, through mass and the open hatch's space, not through height alone.

## Look: grounded modern military

Not a toy, not sci-fi, not a fantasy fortress. It must look like a real, used, present-day Western forward
operating base facility, but its exact layout and shapes are your own design (see the hard rules). It has the same footprint as the Headquarters in the second picture and is the most imposing building of the army; clearly from the same army.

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
2. Units: 1 Blender unit = 1 game tile. Footprint EXACTLY 4.0 × 4.0: every part of the model (guy wires,
   Scaffold, Rubble included) fits inside the square from -2 to +2 on both horizontal axes, and the model
   fills that square (the bounding box seen from above is 4.0 × 4.0 within 0.02). Height: the modules and the erector between 1.0 and 2.5; the two antenna masts up to 3.0.
3. Axes as glTF expects: the FRONT of the building (the side of the pad facing the support modules' entry) points along glTF +Z. In Blender (Z up)
   that is the -Y axis, with the default "+Y up" export option. Pivot of the root at the ground centre of the
   footprint; the lowest point of the model at height 0 (the ground): nothing below it. Keep the base flat:
   the game sets it on a concrete slab.
4. Triangles: 12,000 to 20,000 in total after export, Scaffold and Rubble included.
5. Named parts (object names in the GLB):
   - `GlideStrikeSilo` — the root empty, parent of everything.
   - `Base` — everything that does not move and is not listed below.
   - `HatchL`, `HatchR` — the two hatch halves (left and right as seen from the front), each origin at its
     own centre; they slide sideways, apart.
   - `Missile` — the missile (one object), origin at its base on the silo axis; it rises straight up.
   - `Radar` — the radar dome, origin on its vertical axis.
   - `Masts` — the two antenna masts with their guy wires (they do not move; a separate object).
   - `Scaffold` — the under-construction look: a scaffolding frame of thin poles and planks and a few
     unfinished wall panels on the footprint, about 1.5 high. A separate object, hidden in the preview.
   - `Rubble` — the destroyed look: a low heap of broken panels, bent container walls, spilt gravel and a
     fallen mast on the footprint, no higher than 0.6. A separate object, hidden in the preview.
   Every moving part is a separate object with its origin on its axis, as listed. `Scaffold` and `Rubble`
   must be exported (do not leave them out of the GLB), each as its own object, children of `GlideStrikeSilo`.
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
8. Export one binary glTF: `glide-strike-silo.glb` in this folder (Y up, apply modifiers, keep the object hierarchy and the
   names above, include materials and packed images, no cameras, no lights, no animation).

## Deliverables in this folder

- `build_glide-strike-silo.py` — the full, rerunnable Blender script (builds the scene from empty and exports).
- `glide-strike-silo.glb` — the model.
- `preview.png` — one render from 50° above, front three-quarter, under a hard warm sun on a sandy ground,
  made by the same script, with Scaffold and Rubble hidden.
- `preview-states.png` — Scaffold alone and Rubble alone, side by side, same camera.
- `NOTES.md` — triangle count (total and for Scaffold and Rubble), size, file size, the names of objects and
  materials with their parents, the pivots of the moving parts, what you could not do.

Check your own result before you finish: re-import the GLB in a fresh Blender, print the triangle count, the
bounding box, the object names with their parents and the material names, and fix what does not match this
brief. Look at your preview next to the HQ picture: if the building reads as a toy (too clean, too saturated,
too rounded), as sci-fi, or not as the same army as the HQ, fix it.
