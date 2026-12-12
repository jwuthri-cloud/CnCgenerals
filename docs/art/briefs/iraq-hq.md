# Brief: Iraq Headquarters (deployable command camp)

You build ONE original 3D game model with Blender 5.3.1, headless, from a Python script that you write.
Blender: `/opt/homebrew/bin/blender -b --factory-startup --python build_hq.py`.
Work only in the current folder. No network, no downloads, no add-ons beyond what ships with Blender.
The script uses only `bpy`, `bmesh`, `mathutils` and the Python standard library.

## What it is

The Headquarters of the Iraqi army in an original real-time strategy game set in 2041. Iraq is a regular national
army, like the other armies in the game. It is the starting building: it commands the base, trains the Ore Runner
harvester and the Generator Truck, and is a drop-off point where harvesters tip their ore.

The Iraq army fights fast and mobile, so its buildings are a **deployable field camp**, not concrete. The faction's
look ("Stride"): tents, camouflage nets, sandbags, low mud-brick walls, and trucks and trailers built into the
site. Flat outlines under nets that look ready to pack up and move.

The player sees it from far above (a camera at 50° down) on a sun-baked desert map at noon, so it must read at a
glance: a low cluster of large command tents and a radio truck with a tall whip antenna, under one big camouflage
net on poles, inside a sandbag perimeter, with an open unloading area at the front where a harvester truck drives
in and tips its load.

The attached pictures are the game as it looks now (khaki desert ground, hard noon sun, low saturation) and the
Iraq main battle tank of the same army. The camp must look like it belongs to the same army: the same sand paint
on the vehicles, the same matte, dusty, worn finish.

## Look: grounded modern military realism, NOT a toy, NOT sci-fi

- Canvas tents: khaki and sand (about #A8966E to #BCA97F), faded, with darker seams, sagging panels between the
  poles, guy ropes and pegs. Some olive-drab canvas (about #5E5A40) for contrast.
- Camouflage net: a large, irregular net in desert tan and brown, draped over poles so it sags between them; it
  must read as a net (an open, ragged texture or cut-out edge pattern, irregular outline), not a solid sheet.
  Use transparency (alpha clip) on the net if you can; if not, make it a lumpy, ragged mesh with gaps.
- Sandbags: individual bags in stacked courses, khaki and pale tan, slightly irregular.
- Mud-brick walls: low, pale earth-brown (about #9C8460), worn, with visible courses.
- Vehicles and trailers: sand paint (#B8A27A to #C4AE86) like the Iraq tank, dusty and worn.
- Ground pad: packed earth and gravel, tyre tracks into the unloading area, oil stains.
- Weathering must be CLEARLY visible from far above: dust heavier toward the ground, dark grime in crevices,
  soft dark edge wear (never white speckle), sun-bleached tops, streaks on canvas.
- Low saturation everywhere. No bright colours, no glossy surfaces, no hazard stripes.
- No text, no numbers, no emblems, no flags, no insignia, no slogans, no banners, in any script. Nothing painted
  on. A regular army camp: NOT an insurgent or militia camp, no improvised armoured vehicles, no technicals.

## Layout (4 × 4 tiles)

- Footprint: EXACTLY 4.0 × 4.0 tiles. Nothing (nets, guy ropes, antenna, sandbags) sticks out of that square.
- FRONT = the vehicle entrance and the unloading area. The front points along glTF +Z (see the axes rule).
- A low sandbag wall and short mud-brick wall sections around most of the perimeter, with a gap at the front for
  vehicles and a lifting barrier pole across the gap.
- At the front, inside the gap: the unloading area, a flat, open patch of packed ground with a low ore receiving
  hopper or grated pit (about 1.0 × 0.8 tiles) and a short concrete or steel-plate apron, where an ore truck backs
  up and tips. Keep this area clear so a truck could stand there.
- In the back half: two or three large command tents of different sizes (one long main tent, ridge roof), joined
  by a covered walkway, and a radio truck (a 4×4 army truck with a box body on the back) parked beside the tents,
  with a tall whip antenna and a small dish on its roof. Add a small trailer (generator or water trailer).
- Over the tents and the truck: ONE large camouflage net on 6–10 poles, sagging between them, covering about half
  of the footprint. The camp's top silhouette is low and flat; the net is the main shape seen from above.
- Small details: crates, jerry cans, a field table under an awning, a small generator, cable runs on the ground,
  camp lights on short poles. Not cluttered: the shapes must read from far away.
- Heights: the tents and net reach about 1.0–1.6 tiles; the whip antenna reaches about 2.3 tiles; nothing taller.

## Hard rules

1. Original design. Copy no shape from any game (including any strategy game), film, kit or brand. No logos,
   letters or markings.
2. Units: 1 Blender unit = 1 game tile. Footprint 4.0 × 4.0 (tolerance 0.03), height about 2.3 at the tip of the
   antenna.
3. Axes as glTF expects: the FRONT (vehicle entrance, unloading area) points along glTF +Z. In Blender (Z up) that
   is the -Y axis before export with the default "+Y up" export option. Pivot (origin of the root) at the ground
   centre: the centre of the footprint, the ground at height 0. Nothing below height 0 except at most 0.02 of pegs.
4. Triangles: 12,000 to 20,000 in total after export (all nodes together, Scaffold and Rubble included).
5. Named parts (object names in the GLB), all children of the root:
   - `IraqHQ` — the root empty, parent of everything.
   - `Base` — everything that does not move: ground pad, walls, sandbags, tents, trailer, crates.
   - `Net` — the camouflage net and its poles (separate so the game can make it sway).
   - `RadioTruck` — the radio truck body.
   - `Antenna` — the whip antenna, a child of `RadioTruck`, origin at its base (it will sway).
   - `Dish` — the small dish on the truck roof, a child of `RadioTruck`, origin on its vertical turning axis.
   - `Barrier` — the barrier pole at the front gap, origin on its hinge (it will lift).
   - `Scaffold` — the under-construction look: the same camp half set up: poles, folded tent bundles, stacked
     sandbags and crates on the pad, a few frame poles standing. A SEPARATE object. The game hides it when the
     building is finished.
   - `Rubble` — the destroyed look: collapsed, torn tents flat on the ground, scattered sandbags, broken poles, the
     net in a heap, a burnt truck hulk outline. A SEPARATE object that fits the same 4 × 4 footprint and stays low
     (under 0.5 tiles). The game shows it only when the building is destroyed.
   The game shows `Scaffold` or `Rubble` instead of the other parts, so they overlap the camp in space; that is fine.
6. Materials. At most 7 materials. One of them must be named exactly `TeamColor`: the parts that take the army
   colour (the game tints it). Put `TeamColor` on plain fabric: a few roof panels of the tents and two or three
   plain cloth air-recognition panels laid on the tent roofs, about 10–15 % of the visible top area, and visible
   through or beside the net. Give it a mid-grey base colour with the same wear and dust as the rest. Plain colour
   only: no emblem, no flag, no pattern. Other materials: `Canvas`, `Ground`, `Paint` (vehicles), `Net`, `Metal`,
   `Dark` (or a subset; the textured parts can share one material).
7. Textures: bake ONE texture set for the whole model with one UV layout (Smart UV Project is fine):
   - a 2048×2048 base-colour texture with canvas, sandbag, brick, paint, ground, panel lines, edge wear, grime and
     the dust gradient, saved as JPEG (quality about 88);
   - if the net needs transparency, ONE extra small alpha texture (PNG, at most 512×512) for the net only;
   - optionally one 1024×1024 roughness map (JPEG).
   No other textures. Pack the images into the GLB. The whole GLB must be under 4 MB.
   If baking fails, fall back to flat PBR colours and say so.
8. Export one binary glTF: `hq.glb` in this folder (Y up, apply modifiers, include materials and packed images, no
   cameras, no lights, no animation). Export with `export_keep_originals=False`: with `True`, Blender gives each
   image both a `uri` and a `bufferView`, and the game refuses the file. Each image in the GLB must have a
   `bufferView` and no `uri`.

## Deliverables in this folder

- `build_hq.py` — the full, rerunnable Blender script (builds the scene from empty and exports).
- `hq.glb` — the model.
- `preview.png` — one render from 50° above, front three-quarter, made by the same script, in a hard noon sun on
  desert ground, with `Scaffold` and `Rubble` hidden.
- `preview-states.png` — `Scaffold` alone and `Rubble` alone, side by side, same camera.
- `NOTES.md` — triangle count (in all and per node), size, file size, the names of objects and materials, what you
  could not do. Write it early and update it, so it exists even if the run stops.

Check your own result before you finish: re-import the GLB in a fresh Blender, print the triangle count, the
bounding box (all nodes, and without `Scaffold` and `Rubble`), the object names and parents, the material names and
the file size, and check that every image has a `bufferView` and no `uri`. Use tolerances of about 0.03 for sizes.
Fix what does not match this brief.
