# Brief: Iraq Staff College (command and signals tech camp)

You build ONE original 3D game model with Blender 5.3.1, headless, from a Python script that you write.
Blender: `/opt/homebrew/bin/blender -b --factory-startup --python build_staff_college.py`.
Work only in the current folder. No network, no downloads, no add-ons beyond what ships with Blender.
The script uses only `bpy`, `bmesh`, `mathutils` and the Python standard library.

## What it is

The Staff College of the Iraqi army in an original real-time strategy game set in 2041. Iraq is a regular national
army, like the other armies in the game. It is the tech building: it unlocks the advanced units and upgrades.

The Iraq army fights fast and mobile, so its buildings are a **deployable field camp**, not concrete. The faction's
look ("Stride"): tents, camouflage nets, sandbags, low mud-brick walls, and trucks and trailers built into the
site. Flat outlines under nets that look ready to pack up and move. The faction tell, on EVERY Iraq building:
camouflage nets and sandbags.

Every Iraq structure is a drop-off point where the Ore Runner harvester trucks tip their ore, so this building too
has a small unloading pad near its front-right corner (see Layout).

The player sees it from far above (a camera at 50° down) on a sun-baked desert map at noon, so it must read at a
glance: a cluster of command tents and two trailers under camouflage nets, a large map tent, a tall telescopic mast with antennas, a satellite dish on a trailer, and a generator trailer, inside sandbags.

The attached pictures are the game as it looks now (khaki desert ground, hard noon sun, low saturation) and the
Iraq Headquarters already made for this army (a camouflage-netted command camp). This building must look like part
of the SAME camp: the same canvas, sandbags, net, sand vehicle paint, and the same matte, dusty, worn finish. It is smaller than the Headquarters, but its tall mast and its dish make it the signals building of the set.

## Look: grounded modern military realism, NOT a toy, NOT sci-fi

- Canvas tents: khaki and sand (about #A8966E to #BCA97F), faded, with darker seams, sagging panels between the
  poles, guy ropes and pegs. Some olive-drab canvas (about #5E5A40) for contrast.
- Camouflage net: an irregular net in desert tan and brown, draped over poles so it sags between them; it must
  read as a net (an open, ragged texture or cut-out edge pattern, irregular outline), not a solid sheet. Use
  transparency (alpha clip) on the net if you can; if not, make it a lumpy, ragged mesh with gaps.
- Sandbags: individual bags in stacked courses, khaki and pale tan, slightly irregular.
- Mud-brick walls (where used): low, pale earth-brown (about #9C8460), worn, with visible courses.
- Vehicles, trailers and steel: sand paint (#B8A27A to #C4AE86) like the Iraq tank, dusty and worn.
- Ground pad: packed earth and gravel, tyre tracks, oil stains.
- Weathering must be CLEARLY visible from far above: dust heavier toward the ground, dark grime in crevices,
  soft dark edge wear (never white speckle), sun-bleached tops, streaks on canvas.
- Low saturation everywhere. No bright colours, no glossy surfaces, no hazard stripes.
- No text, no numbers, no emblems, no flags, no insignia, no slogans, no banners, no signs, in any script. Nothing
  painted on. A regular army camp: NOT an insurgent or militia camp, no improvised armour, no technicals.

## Layout (3 × 3 tiles)

- Footprint: EXACTLY 3.0 × 3.0 tiles. Nothing (nets, guy ropes, masts, sandbags) sticks out of that square.
- FRONT = the entrance gap in the sandbags and the unloading pad. The front points along glTF +Z (see the axes rule).
- A low sandbag wall (about 0.3 high) with short mud-brick sections around the square, with an entrance gap at
  the FRONT.
- A large map tent (about 1.2 × 0.8, ridge roof, one side rolled up to show a map table inside), and two or three
  smaller command tents joined by a covered walkway, in the back half.
- Two office trailers (box trailers in sand paint, with small steps and an awning), placed between the tents.
- A tall telescopic mast (a guyed lattice or tube mast) with antenna arms at the top, near a back corner; its guy
  ropes stay inside the square.
- A satellite dish (about 0.5 across) on a two-axle trailer, on one side, pointing up and toward the back.
- A generator trailer with cables running to the tents. One or two camouflage nets over the tents and trailers.
- Unloading pad: near the FRONT-RIGHT corner (the corner at the front on the +X side, that is the right-hand side for
  someone standing in front of the building and looking at it), a flat packed-earth pad about 0.8 × 0.8 tiles with a
  low steel rim or a small tipping frame, kept clear. An empty named `DropOff` sits at its centre, at ground height.
- Heights: the sandbags about 0.3, the tents, trailers and nets 0.8–1.4, the mast up to 2.4. Nothing taller.

## Hard rules

1. Original design. Copy no shape from any game (including any strategy game), film, kit or brand. No logos,
   letters or markings.
2. Units: 1 Blender unit = 1 game tile. Footprint 3.0 × 3.0 (tolerance 0.03).
3. Axes as glTF expects: the FRONT points along glTF +Z. In Blender (Z up) that is the -Y axis before export with
   the default "+Y up" export option. Pivot (origin of the root) at the ground centre: the centre of the footprint,
   the ground at height 0. Flat base: nothing below height 0 except at most 0.02 of pegs.
4. Triangles: 8,000 to 16,000 in total after export (all nodes together, Scaffold and Rubble included).
5. Named parts (object names in the GLB), all children of the root (moving parts: separate objects with their
   origins on their axes):
   - `IraqStaffCollege` — the root empty, parent of everything.
   - `Base` — everything that does not move: ground, walls, tents, trailers, the mast, the dish trailer, the generator, the unloading pad.
   - `Net` — the camouflage nets and their poles.
   - `Dish` — the dish and its mount, a separate object whose origin is on its vertical turning axis on the trailer (it turns).
   - `DropOff` — an empty at the centre of the unloading pad, at ground height.
   - `Scaffold` — the under-construction look: the camp half set up: tent frames without canvas, folded tent bundles, the mast lying in sections on the ground, trailers parked with their legs up, stacked sandbags. A SEPARATE object, a child of the root. The game
     hides it when the building is finished.
   - `Rubble` — the destroyed look: tents flat and torn, the mast fallen across the square, the dish knocked off its trailer, burnt trailers, scattered sandbags, the nets in heaps. A SEPARATE object, a child of the root, that fits the same
     3 × 3 footprint and stays low (under 0.4 tiles). The game shows it only when the building is destroyed.
   The game shows `Scaffold` or `Rubble` instead of the other parts, so they overlap the building in space; that is fine.
6. Materials. At most 6 materials. One of them must be named exactly `TeamColor`: the parts that take the army
   colour (the game tints it). Put `TeamColor` on plain fabric: a few roof panels of the command tents and one plain cloth air-recognition panel, about 8–12 % of the visible top area,
   visible through or beside the net. Give it a mid-grey base colour with the same wear and dust as the rest. Plain
   colour only: no emblem, no flag, no pattern. Other materials: `Canvas`, `Ground`, `Paint`, `Net`, `Metal`, `Dark`
   (a subset; the textured parts can share one material).
7. Textures: bake ONE texture set for the whole model with one UV layout (Smart UV Project is fine):
   - a 2048×2048 base-colour texture with canvas, sandbag, brick, paint, ground, panel lines, edge wear, grime and
     the dust gradient, saved as JPEG (quality about 88);
   - if the net needs transparency, ONE extra small alpha texture (PNG, at most 512×512) for the net only.
   No other textures. Pack the images into the GLB. The whole GLB must be under 5 MB.
   If baking fails, fall back to flat PBR colours and say so.
8. Export one binary glTF: `staff-college.glb` in this folder (Y up, apply modifiers, include materials and packed images,
   no cameras, no lights, no animation). Export with `export_keep_originals=False`: with `True`, Blender gives each
   image both a `uri` and a `bufferView`, and the game refuses the file. Each image in the GLB must have a
   `bufferView` and no `uri`.

## Deliverables in this folder

- `build_staff_college.py` — the full, rerunnable Blender script (builds the scene from empty and exports).
- `staff-college.glb` — the model.
- `preview.png` — one render from 50° above, front three-quarter, made by the same script, in a hard noon sun on
  desert ground, with `Scaffold` and `Rubble` hidden.
- `preview-states.png` — `Scaffold` alone and `Rubble` alone, side by side, same camera.
- `NOTES.md` — triangle count (in all and per node), size, file size, the names of objects and materials, what you
  could not do. Write it early and update it, so it exists even if the run stops.

Check your own result before you finish: re-import the GLB in a fresh Blender, print the triangle count, the
bounding box (all nodes, and without `Scaffold` and `Rubble`), the object names and parents, the material names and
the file size, and check that every image has a `bufferView` and no `uri`. Use tolerances of about 0.03 for sizes.
Fix what does not match this brief.
