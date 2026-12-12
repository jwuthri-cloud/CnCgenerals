# Brief: Repair Truck (USA)

You write ONE Blender 5.3.1 Python script that builds ONE original 3D game model and exports it. **Do not run Blender
or any other program**: only write the files below. A person reads the script first and then runs it with
`/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_repair_truck.py`.
The script may use only `bpy`, `bmesh`, `mathutils` and the Python standard library; no subprocess, no network, and it
writes only in its own folder (`os.path.dirname(os.path.abspath(__file__))`). Because nobody runs it before the
review, write it carefully: it must work the first time.

## What it is

The Repair Truck of the USA army in an original real-time strategy game set in a present-day desert war: a support vehicle that repairs its own side's vehicles near it; it has no weapon. The player sees
it from far above (a camera at 50° down) on a sun-baked desert map at noon, so it must read at a glance as **a six-wheeled military utility truck with a small crane on its bed and tool lockers**.

It belongs to the same army as the USA Strike Tank (flat desert tan, olive-drab accents, bolted stowage), and stands next to that tank in the game, so it must match it in style.

## Shape

- A 6x6 military truck: an armoured cab with a short bonnet, two flat windscreen panes with frames and a roof hatch; three axles of large off-road tyres (the rear two close together); mudguards, side steps.
- On the bed: a **small folding crane** (the `Crane` node) on a turntable near the rear: a short boxy boom folded forward along the bed with a hook block, plus a low equipment body with closed side lockers (roll-up shutter panels), a welding generator box, a spare wheel and a tow bar on the rear.
- A work light bar on the cab roof, two amber beacon domes (dull, not glowing), jerry cans, a rolled tarp.

## Look (grounded modern military realism, NOT a toy, NOT a cartoon, NOT sci-fi)

- Paint: flat desert tan / khaki (about #B59E76 to #A89270), matte (roughness 0.75-0.85), slightly paler on top. Olive-drab accents (about #5E6146) on stowage boxes and a few fittings. Dark gunmetal (#2E2F2C) for running gear, muzzles and vision blocks. Chipped edges and dust toward the bottom, no rust.
- Glass dark and dull. Small metal parts dark worn steel, not chrome.
- If you can, bake one simple texture (one UV layout, Smart UV Project, 1024 × 1024 base colour, JPEG) with a dust
  gradient toward the bottom and soft dark edge wear. Wrap the bake so that any failure falls back to flat colours and
  the export still happens. No text, numbers, emblems, flags, stars or insignia of any real or fictional army.

## Hard rules

1. Original design. Nothing copied from any game, film, kit, brand or specific real vehicle.
2. Units: 1 Blender unit = 1 game tile. Overall length 2.0 (including any barrel or launcher overhang, pointing
   forward), width about 0.85, overall height about 0.8 and never above 0.9. (A soldier is 0.7 tall.)
3. Axes as glTF expects: the FRONT points along glTF +Z (Blender -Y, with the default "+Y up" export).
   Root pivot at the ground centre of the footprint; the bottom of the tyres at height 0.
4. Triangles: 6,000 to 14,000 after export.
5. Named parts (object names in the GLB): `UsaRepairTruck` (root empty, parent of everything); `Hull` (cab, bed, lockers, everything fixed); `Wheels` (all tyres, one object); `Crane` (the crane turntable and boom, origin on its vertical turning axis). Every part not
   said to be a child of another is a child of the root.
6. Materials: at most 6: `Paint`, `Dark`, `Metal`, `Canvas`, `Glass` and one named exactly `TeamColor` (a mid-grey base colour, the game tints it) on a
   few large visible panels: the cab roof and doors and the locker doors on both sides, about 12-18 % of the visible top area.
7. Export one binary glTF `repair-truck.glb` in this folder: Y up, apply modifiers, materials and packed images included
   (`export_image_format='JPEG'`, `export_keep_originals=False`), no cameras, lights or animation; under 3 MB.

## Deliverables in this folder

- `build_repair_truck.py`: builds the scene from empty, exports the GLB, checks the export by reading the GLB's JSON chunk with the
  standard library (node names, material names, triangle count, bounding box) and raises if it does not match this
  brief (use a tolerance of 0.01 tiles for sizes), then renders `preview.png` (1024 × 512: front three-quarter from
  50° above, and the side) with Eevee on a sandy ground under a warm sun.
- `NOTES.md`: what the script makes, the expected triangle count, the object and material names and pivots.
