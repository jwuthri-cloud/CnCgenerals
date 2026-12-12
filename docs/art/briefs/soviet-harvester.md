# Brief: Soviet Ore Carrier (harvester)

You build ONE original 3D game model with Blender 5.3.1, headless, from a Python script that you write.
Blender: `/opt/homebrew/bin/blender -b --factory-startup --python build_harvester.py`.
Work only in the current folder. No network, no downloads, no add-ons beyond what ships with Blender.
The script uses only `bpy`, `bmesh`, `mathutils` and the Python standard library.

## What it is

The harvester of the Soviet army in an original real-time strategy game set in 2041, in a timeline where the
Soviet Union never broke up. It drives from an ore field to the base, collects ore crystals with a heavy front
collector, carries a large load in an armoured hopper on its back, and tips it out at the base. It has no weapon.
It carries the largest load of any harvester in the game, is armoured and slow. The player sees it from far above
(a camera at 50° down) on a sun-baked desert map at noon, so it must read at a glance as a big, heavy, armoured
industrial vehicle with a large open-top hopper.

## Look (grounded modern military realism, NOT a toy, NOT sci-fi)

The attached picture is the game as it looks now: khaki desert ground, hard noon sun, low saturation. The
attached render is the Soviet heavy tank of the same army: the Ore Carrier must look like it comes from the same
factory and the same motor pool.

- Paint: faded dark olive-drab / steel-green (about #4A5038 to #565C44), sun-bleached to a lighter, greyer tone on
  the top surfaces. Low saturation. Paint roughness about 0.7–0.85, no glossy plastic look.
- Weathering: rust streaks running down from bolts, hinges and plate edges; dust and khaki grime that get heavier
  toward the bottom (running gear, lower hull, collector); worn bare steel on the collector teeth and the hopper
  lip, where ore scrapes. Edge wear must be SOFT and DARK (dark metal and rust showing through), never a white or
  bright speckle.
- Metal parts (hydraulic rams, pins, tow hooks): dark gunmetal and dull steel, not chrome.
- No text, no numbers, no emblems, no stars, no flags, no insignia of any real or fictional army. No hazard
  stripes in bright yellow; if any, dull and faded.

## Shape

- Big and heavy: long, wide and tall, thick armour plates with bevelled edges and weld seams.
- Running gear: EITHER wide tracks with 6 road wheels per side, a drive sprocket and an idler, OR 8 large
  off-road wheels (8×8) with heavy mudguards. Pick what reads best from above.
- An armoured cab at the front with narrow slit windows (vision blocks) behind armour, a roof hatch and a small
  periscope; grilles over the engine.
- A large armoured hopper over the rear two thirds: thick walls, ribs on the outside, an open top showing the load.
- A heavy front collector: a wide armoured scoop or rotating cutter drum on two hydraulic arms, low in front of
  the cab, with steel teeth.
- Small details: hydraulic rams for the hopper tilt, pipes, tow hooks, headlights with guards, a spare wheel or
  track links, stowage boxes, a short antenna.

## Hard rules

1. Original design. Nothing copied from any game, film, kit or brand. No logos, letters or markings.
2. Units: 1 Blender unit = 1 game tile. Length (front of the collector to the rear) 2.6, width about 1.35,
   height about 1.15 to 1.3.
3. Axes as glTF expects: the FRONT (cab and collector) points along glTF +Z. In Blender (Z up) that is the -Y
   axis before export with the default "+Y up" export option. Pivot (origin of the root) at the ground centre:
   the centre of the footprint, the lowest point of the wheels or tracks at height 0.
4. Triangles: 10,000 to 18,000 in total after export.
5. Named parts (object names in the GLB):
   - `Harvester` — the root empty, parent of everything.
   - `Body` — cab, chassis, engine, armour plates.
   - `Wheels` — the running gear: one object, or several objects whose names start with `Wheel` (or `Track`).
   - `Bin` — the hopper (tips backward about a hinge at its back; put the object's origin on that hinge).
   - `Load` — a heap of ore inside the hopper, a CHILD of `Bin`, a separate object, so the game can show it when
     full and hide it when empty: rough raw ore chunks with some muted blue-green crystals, not neon.
   - `Scoop` — the front collector, a separate child of the root, origin on its hinge to the arms or chassis.
6. Materials. At most 6 materials. One of them must be named exactly `TeamColor`: the panels that take the army
   colour (the game tints it). Put `TeamColor` on a few large, visible panels on top and sides of the cab and the
   hopper (about 15–20 % of the visible top area). Give it a mid-grey base colour with the same weathering as the
   rest. The other materials are named `Paint`, `Metal`, `Dark`, `Glass`, `Ore` (or a subset).
7. Textures: one texture set only. Bake a 2048×2048 base-colour texture that shows panel lines, weld seams, the
   soft dark edge wear, rust streaks and dust/grime toward the bottom, with one UV layout for the whole model
   (Smart UV Project is fine). A roughness map is welcome at 1024×1024. Export images as JPEG
   (`export_image_format='JPEG'`, quality about 85) so that the GLB stays UNDER 3 MB. If baking fails, fall back
   to flat PBR colours and say so.
8. Export one binary glTF: `harvester.glb` in this folder (Y up, apply modifiers, include materials and packed
   images, no cameras, no lights, no animation).

## Deliverables in this folder

- `build_harvester.py` — the full, rerunnable Blender script (builds the scene from empty and exports).
- `harvester.glb` — the model.
- `preview.png` — one render from 50° above, front three-quarter, made by the same script.
- `NOTES.md` — triangle count, size, file size, the names of objects and materials, what you could not do.

Check your own result before you finish: re-import the GLB in a fresh Blender, print the triangle count, the
bounding box, the object names and parents, the material names and the file size, and fix what does not match
this brief.
