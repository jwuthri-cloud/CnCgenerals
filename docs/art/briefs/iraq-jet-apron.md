# Brief: Iraq Jet Apron (dispersed jet apron)

You build ONE original 3D game model with Blender 5.3.1, headless, from a Python script that you write.
Blender: `/opt/homebrew/bin/blender -b --factory-startup --python build_jet_apron.py`.
Work only in the current folder. No network, no downloads, no add-ons beyond what ships with Blender.
The script uses only `bpy`, `bmesh`, `mathutils` and the Python standard library.

## What it is

The Jet Apron of the Iraqi army in an original real-time strategy game set in 2041. Iraq is a regular national
army, like the other armies in the game. It builds and re-arms the jets: four jets each park on their own pad. The jets are separate models that the game places on the pads.

The Iraq army fights fast and mobile, so its buildings are a **deployable field camp**, not concrete. The faction's
look ("Stride"): tents, camouflage nets, sandbags, low mud-brick walls, and trucks and trailers built into the
site. Flat outlines under nets that look ready to pack up and move. The faction tell, on EVERY Iraq building:
camouflage nets and sandbags.

Every Iraq structure is a drop-off point where the Ore Runner harvester trucks tip their ore, so this building too
has a small unloading pad near its front-right corner (see Layout).

The player sees it from far above (a camera at 50° down) on a sun-baked desert map at noon, so it must read at a
glance: four square jet pads of packed earth and steel matting, each with a sandbag blast wall on three sides and a frame for a camouflage net, plus a tent hangar, fuel bladders and a mobile control truck with a mast.

The attached pictures are the game as it looks now (khaki desert ground, hard noon sun, low saturation) and the
Iraq Headquarters already made for this army (a camouflage-netted command camp). This building must look like part
of the SAME camp: the same canvas, sandbags, net, sand vehicle paint, and the same matte, dusty, worn finish. It is as wide as the Headquarters but LOWER and flatter: the four pads and their blast walls are its shape.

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

## Layout (4 × 4 tiles)

- Footprint: EXACTLY 4.0 × 4.0 tiles. Nothing (nets, guy ropes, masts, sandbags) sticks out of that square.
- FRONT = the open side of the four pads (jets taxi out to the front) and the unloading pad. The front points along glTF +Z (see the axes rule).
- Four jet pads, each about 1.2 × 1.2 tiles: packed earth with a square of perforated steel matting (pierced
  steel planks), laid out as a 2 × 2 grid over the LEFT three quarters of the square, with gaps of about 0.15
  between them. Each pad has a sandbag blast wall (about 0.3 high) on its back and both sides, OPEN at the FRONT,
  and a light frame of poles over it for a camouflage net (a net partly drawn over the back half of each pad only,
  so a parked jet stays visible). Keep the pads themselves clear: no clutter on the steel matting.
- An empty `Pad1` at the centre of the front-left pad, `Pad2` front-right pad (of the grid), `Pad3` back-left,
  `Pad4` back-right; each at ground height, with no rotation (facing the front).
- In the strip on the RIGHT side: at the back a tent hangar (a large arched or ridge tent, about 1.0 × 0.9, open
  at its front end), in the middle a mobile control truck (a 6×6 army truck with a box body in sand paint, a
  telescopic mast with small antennas), and two or three flat rubber fuel bladders inside a low sandbag berm.
- Small details: a fuel pump trailer, hose runs, crates, wheel chocks, camp lights. Not cluttered.
- Unloading pad: near the FRONT-RIGHT corner (the corner at the front on the +X side, that is the right-hand side for
  someone standing in front of the building and looking at it), a flat packed-earth pad about 1.0 × 1.0 tiles with a
  low steel rim or a small tipping frame, kept clear. An empty named `DropOff` sits at its centre, at ground height.
- Heights: the blast walls about 0.3, the net frames and the tent hangar up to 1.6, the mast up to 2.2. Nothing taller.

## Hard rules

1. Original design. Copy no shape from any game (including any strategy game), film, kit or brand. No logos,
   letters or markings.
2. Units: 1 Blender unit = 1 game tile. Footprint 4.0 × 4.0 (tolerance 0.03).
3. Axes as glTF expects: the FRONT points along glTF +Z. In Blender (Z up) that is the -Y axis before export with
   the default "+Y up" export option. Pivot (origin of the root) at the ground centre: the centre of the footprint,
   the ground at height 0. Flat base: nothing below height 0 except at most 0.02 of pegs.
4. Triangles: 12,000 to 20,000 in total after export (all nodes together, Scaffold and Rubble included).
5. Named parts (object names in the GLB), all children of the root (moving parts: separate objects with their
   origins on their axes):
   - `IraqJetApron` — the root empty, parent of everything.
   - `Base` — everything that does not move: ground, pads, matting, blast walls, tent hangar, bladders, control truck, the unloading pad.
   - `Net` — the camouflage nets and their pole frames.
   - `Pad1`, `Pad2`, `Pad3`, `Pad4` — empties at the pad centres (see Layout).
   - `DropOff` — an empty at the centre of the unloading pad, at ground height.
   - `Scaffold` — the under-construction look: the apron half laid: steel matting in stacks and partly laid, sandbags in piles, net frames partly standing, the tent hangar folded, crates on the ground. A SEPARATE object, a child of the root. The game
     hides it when the building is finished.
   - `Rubble` — the destroyed look: torn and buckled steel matting, scattered blast walls, broken net frames, the tent hangar flat, a burnt control truck hulk, burst fuel bladders. A SEPARATE object, a child of the root, that fits the same
     4 × 4 footprint and stays low (under 0.4 tiles). The game shows it only when the building is destroyed.
   The game shows `Scaffold` or `Rubble` instead of the other parts, so they overlap the building in space; that is fine.
6. Materials. At most 6 materials. One of them must be named exactly `TeamColor`: the parts that take the army
   colour (the game tints it). Put `TeamColor` on plain fabric: the roof panels of the tent hangar and one plain cloth air-recognition panel on one of the nets, about 8–12 % of the visible top area,
   visible through or beside the net. Give it a mid-grey base colour with the same wear and dust as the rest. Plain
   colour only: no emblem, no flag, no pattern. Other materials: `Canvas`, `Ground`, `Paint`, `Net`, `Metal`, `Dark`
   (a subset; the textured parts can share one material).
7. Textures: bake ONE texture set for the whole model with one UV layout (Smart UV Project is fine):
   - a 2048×2048 base-colour texture with canvas, sandbag, brick, paint, ground, panel lines, edge wear, grime and
     the dust gradient, saved as JPEG (quality about 88);
   - if the net needs transparency, ONE extra small alpha texture (PNG, at most 512×512) for the net only.
   No other textures. Pack the images into the GLB. The whole GLB must be under 5 MB.
   If baking fails, fall back to flat PBR colours and say so.
8. Export one binary glTF: `jet-apron.glb` in this folder (Y up, apply modifiers, include materials and packed images,
   no cameras, no lights, no animation). Export with `export_keep_originals=False`: with `True`, Blender gives each
   image both a `uri` and a `bufferView`, and the game refuses the file. Each image in the GLB must have a
   `bufferView` and no `uri`.

## Deliverables in this folder

- `build_jet_apron.py` — the full, rerunnable Blender script (builds the scene from empty and exports).
- `jet-apron.glb` — the model.
- `preview.png` — one render from 50° above, front three-quarter, made by the same script, in a hard noon sun on
  desert ground, with `Scaffold` and `Rubble` hidden.
- `preview-states.png` — `Scaffold` alone and `Rubble` alone, side by side, same camera.
- `NOTES.md` — triangle count (in all and per node), size, file size, the names of objects and materials, what you
  could not do. Write it early and update it, so it exists even if the run stops.

Check your own result before you finish: re-import the GLB in a fresh Blender, print the triangle count, the
bounding box (all nodes, and without `Scaffold` and `Rubble`), the object names and parents, the material names and
the file size, and check that every image has a `bufferView` and no `uri`. Use tolerances of about 0.03 for sizes.
Fix what does not match this brief.
