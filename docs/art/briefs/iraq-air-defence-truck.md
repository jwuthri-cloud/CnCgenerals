# Brief: Iraq Air Defence Truck

You write ONE Blender 5.3.1 Python script that builds ONE original 3D game model and exports it. **Do not run Blender
or any other program**: only write the files below. A person reads the script first and then runs it with
`/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_air_defence_truck.py`.
The script may use only `bpy`, `bmesh`, `mathutils` and the Python standard library; no subprocess, no network, and it
writes only in its own folder (`os.path.dirname(os.path.abspath(__file__))`). Because nobody runs it before the
review, write it carefully: it must work the first time.

## What it is

The Air Defence Truck of the Iraqi army in an original real-time strategy game set in a present-day desert war: a
wheeled truck carrying long-range anti-air missiles. It fights aircraft only. Iraq is a regular national army: a
well-kept, professional vehicle, not an improvised one. The player sees it from far above (a camera at 50° down) on a
sun-baked desert map at noon, so it must read at a glance as **a six-wheeled military truck with a box launcher of
four missile tubes on its bed and a small radar**.

It belongs to the same army as the Iraq tank (sand paint, bolted-on kit, canvas stowage, a TeamColor on a few panels).

## Shape

- A 6x6 military truck: a flat-fronted armoured cab (short bonnet, two flat windscreen panes with armoured frames,
  a roof hatch), a long flat bed, three axles of large off-road tyres (the rear two close together), mudguards,
  side steps, a spare wheel behind the cab.
- On the bed: **a launcher** on a low turntable (the `Turret` node): a box of four missile tubes (2 × 2), square
  section with ribs, raised at about 25° toward the front; the turntable sits about a third of the bed's length from
  the rear.
- Behind the cab, on the front of the bed: **a small folding radar panel** on a short mast (a flat rectangular
  antenna, dark grey), and a generator box.
- Stabiliser legs folded up at the bed corners, jerry cans, a rolled camouflage net, canvas bags on the cab roof.

## Look (grounded modern military realism, NOT a toy, NOT sci-fi)

- Paint: desert sand (about #B8A27A to #C4AE86), matte (roughness 0.75-0.85), slightly paler on top. One colour, no
  camouflage pattern. Tyres and running gear dark grey (#2B2C2A), dusty. Glass dark and dull. Canvas olive and khaki.
- If you can, bake one simple texture (one UV layout, Smart UV Project, 1024 × 1024 base colour, JPEG) with a dust
  gradient toward the bottom and soft dark edge wear. Wrap the bake so that any failure falls back to flat colours and
  the export still happens. No text, numbers, emblems, flags or insignia.

## Hard rules

1. Original design. Nothing copied from any game, film, kit, brand or specific real vehicle.
2. Units: 1 Blender unit = 1 game tile. Overall length 2.0, width about 0.85, height to the cab roof about 0.75, to
   the raised launcher's top about 0.95.
3. Axes as glTF expects: the FRONT (the cab) points along glTF +Z (Blender -Y, with the default "+Y up" export).
   Root pivot at the ground centre of the footprint; the bottom of the tyres at height 0.
4. Triangles: 6,000 to 14,000 after export.
5. Named parts (object names in the GLB): `IraqAirDefenceTruck` (root empty, parent of everything); `Hull` (cab, bed,
   everything fixed); `Wheels` (all tyres, one object); `Turret` (turntable and launcher box, origin on its vertical
   turning axis at the turntable top, a child of the root; the game turns it to aim); `Radar` (the radar panel, origin
   on its mast axis).
6. Materials: at most 6: `Paint`, `Dark`, `Metal`, `Canvas`, `Glass` and one named exactly `TeamColor` (a mid-grey
   base colour, the game tints it) on a few large visible panels: the cab roof and doors and the launcher box sides,
   about 12-18 % of the visible top area.
7. Export one binary glTF `air-defence-truck.glb` in this folder: Y up, apply modifiers, materials and packed images
   included, no cameras, lights or animation; under 3 MB.

## Deliverables in this folder

- `build_air_defence_truck.py`: builds the scene from empty, exports the GLB, checks the export by reading the GLB's
  JSON chunk with the standard library (node names, material names, triangle count) and raises if it does not match
  this brief, then renders `preview.png` (1024 × 512: front three-quarter from 50° above, and the side) with Eevee on a
  sandy ground under a warm sun.
- `NOTES.md`: what the script makes, the expected triangle count, the object and material names and pivots.
