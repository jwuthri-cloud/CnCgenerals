# Brief: Soviet Breakthrough Tank (heavy tank)

You build ONE original 3D game model with Blender 5.3.1, headless, from a Python script that you write.
Blender: `/opt/homebrew/bin/blender -b --factory-startup --python build_tank.py`.
Work only in the current folder. No network, no downloads, no add-ons beyond what ships with Blender.
The script uses only `bpy`, `bmesh`, `mathutils` and the Python standard library.

## What it is

The heavy tank of the Soviet army in an original real-time strategy game set in 2041, in a timeline where the
Soviet Union never broke up. It is the slowest tank in the game and has the most hit points. The player sees it
from far above (a camera at 50° down) on a sun-baked desert map at noon, so it must read at a glance as the
biggest, heaviest, most armoured tank on the field: low, wide and long, with a massive turret and one long gun.

## Look (grounded modern military realism, NOT a toy, NOT sci-fi)

The attached picture is the game as it looks now: khaki desert ground, hard noon sun, low saturation. The tank
must sit in that world like a real armoured vehicle photographed in the field.

- Paint: faded dark olive-drab / steel-green (about #4A5038 to #565C44), sun-bleached to a lighter, greyer tone on
  the top surfaces. Low saturation. No glossy plastic look: paint roughness about 0.7–0.85.
- Weathering: rust streaks running down from bolts, hatch hinges and the edges of the armour blocks; dust and
  khaki grime that get heavier toward the bottom (running gear, skirts, lower hull); oil stains around the engine
  deck. Edge wear must be SOFT and DARK (dark metal and rust showing through), never a white or bright speckle.
- Metal parts (gun muzzle, track pins, tow hooks, MG): dark gunmetal, slightly worn, not chrome.
- Tracks and road wheels: dark grey steel and rubber, caked with khaki dust.
- No text, no numbers, no emblems, no stars, no flags, no insignia of any real or fictional army.

## Shape

- Visibly bigger and heavier than a normal main battle tank: long hull, wide stance, thick armour.
- A massive, rounded cast (or welded) turret, low and broad, sitting a little behind the middle of the hull.
- ONE single long main gun with a thick barrel, a fume extractor bulge about a third of the way along, and a
  muzzle brake or plain thick muzzle. Not two barrels.
- Slabs of explosive reactive armour blocks: rows of small flat boxes on the hull front glacis, the turret front
  and cheeks, and along the side skirts. They give the tank its texture from above.
- Wide tracks with many road wheels: 7 road wheels per side, a drive sprocket at the rear, an idler at the front,
  a few return rollers. Track links visible as ridges.
- Side skirts covering the top half of the running gear.
- On the rear: an unditching log across the back of the hull, and two or three external fuel drums on racks.
- Small details: commander's and loader's hatches on the turret roof, a roof machine gun on a ring mount, two
  banks of smoke grenade dischargers on the turret sides, periscopes, tow hooks, headlights with guards,
  engine-deck grilles, a stowage box on the turret rear, a short antenna.

## Hard rules

1. Original design. Nothing copied from any game, film, kit or brand. Not a replica of a real tank either: a
   believable original design that mixes common features. No logos, letters or markings.
2. Units: 1 Blender unit = 1 game tile. Overall length including the gun (gun pointing forward) 3.0, hull length
   about 2.25, width over the tracks about 1.3, height to the turret roof about 0.75 (to the top of the roof
   machine gun about 0.9).
3. Axes as glTF expects: the FRONT of the tank (the gun) points along glTF +Z. In Blender (Z up) that is the
   -Y axis before export with the default "+Y up" export option. Pivot (origin of the root) at the ground centre:
   the centre of the footprint of the hull and tracks (not counting the gun overhang), the bottom of the tracks at
   height 0.
4. Triangles: 12,000 to 22,000 in total after export.
5. Named parts (object names in the GLB):
   - `SovietTank` — the root empty, parent of everything.
   - `Hull` — hull, skirts, armour blocks on the hull, engine deck, log, fuel drums, lights.
   - `Tracks` — both tracks with the road wheels, sprockets and idlers (one object, or several whose names start
     with `Track`).
   - `Turret` — the turret with everything on it, a SEPARATE child of the root, with its object origin on the
     turret's vertical rotation axis (the centre of the turret ring) at the height of the turret ring. The game
     turns this node to aim.
   - `Gun` — the main gun barrel and mantlet, a child of `Turret`, origin on the trunnion (the pivot where the
     barrel meets the turret front).
6. Materials. At most 6 materials. One of them must be named exactly `TeamColor`: the panels that take the army
   colour (the game tints it). Put `TeamColor` on a few large, visible panels on the top: the turret roof sides
   or a band around the turret, and the side skirt panels (about 15–20 % of the visible top area). Give it a
   mid-grey base colour with the same weathering as the rest. The other materials are named `Paint`, `Metal`,
   `Dark`, `Wood` (log), `Glass` (or a subset).
7. Textures: one texture set only. Bake a 2048×2048 base-colour texture that shows panel lines, weld seams, the
   soft dark edge wear, rust streaks and dust/grime toward the bottom, with one UV layout for the whole model
   (Smart UV Project is fine). A roughness map is welcome at 1024×1024. Export images as JPEG
   (`export_image_format='JPEG'`, quality about 85) so that the GLB stays UNDER 4 MB. If baking fails, fall back
   to flat PBR colours and say so.
8. Export one binary glTF: `tank.glb` in this folder (Y up, apply modifiers, include materials and packed images,
   no cameras, no lights, no animation).

## Deliverables in this folder

- `build_tank.py` — the full, rerunnable Blender script (builds the scene from empty and exports).
- `tank.glb` — the model.
- `preview.png` — one render from 50° above, front three-quarter, made by the same script.
- `NOTES.md` — triangle count, size, file size, the names of objects and materials, what you could not do.

Check your own result before you finish: re-import the GLB in a fresh Blender, print the triangle count, the
bounding box, the object names and parents, the turret origin, the material names and the file size, and fix
what does not match this brief.
