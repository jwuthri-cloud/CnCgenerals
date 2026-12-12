# Brief: Iraq main battle tank (upgraded medium tank)

You build ONE original 3D game model with Blender 5.3.1, headless, from a Python script that you write.
Blender: `/opt/homebrew/bin/blender -b --factory-startup --python build_tank.py`.
Work only in the current folder. No network, no downloads, no add-ons beyond what ships with Blender.
The script uses only `bpy`, `bmesh`, `mathutils` and the Python standard library.

## What it is

The main battle tank of the Iraqi army in an original real-time strategy game set in 2041. Iraq is a regular
national army, like the other armies in the game. Its tank is an older, proven medium tank design that has been
deeply modernised with kit from several sources: bolt-on composite armour, slat armour, a new long gun and a
remote weapon station. It is a well-kept, professional army vehicle, not an improvised or militia vehicle.

The player sees it from far above (a camera at 50° down) on a sun-baked desert map at noon, so it must read at a
glance: a medium-sized tracked tank with a LOW, ROUNDED, DOMED turret that is boxed in by flat add-on armour
panels, one long gun, a rack of slat armour around the rear, and stowage on the turret and hull.

It must look clearly different from the other armies' tanks: the USA tank (a big, flat, angular slab-sided
turret), the China tank (a low angular turret with a three-colour camouflage) and the Soviet tank (a huge heavy
tank in olive green covered in reactive armour blocks). Iraq's signature is the sand colour, the dome under the
add-on panels, the slat cage at the back and the stowage.

## Look (grounded modern military realism, NOT a toy, NOT sci-fi)

The attached picture is the game as it looks now: khaki desert ground, hard noon sun, low saturation. The tank
must sit in that world like a real armoured vehicle photographed in the field.

- Paint: desert sand / light tan (about #B8A27A to #C4AE86), sun-faded to a paler, slightly greyer tone on the top
  surfaces. One colour, no camouflage pattern. Low saturation. Matte: paint roughness about 0.75–0.85.
- The add-on composite armour panels are a slightly different, newer shade of tan (about #A99572), so they read as
  bolted-on kit. Show the bolt heads along their edges.
- Weathering: khaki dust and grime that get heavier toward the bottom (running gear, skirts, lower hull), dirt in
  crevices, faint streaks under hatches and vents, oil stains on the engine deck. Edge wear must be SOFT and DARK
  (dark metal showing through), never a white or bright speckle. Light rust only on the slat armour bars.
- Metal parts (gun muzzle, slat bars, tow hooks, the remote weapon station's gun): dark gunmetal, worn, not chrome.
- Tracks and road wheels: dark grey steel and rubber, caked with khaki dust.
- Stowage: olive-drab and khaki canvas bags, a rolled camouflage net (green-brown, rough), jerry cans in dark olive.
- No text, no numbers, no emblems, no flags, no insignia, no slogans, in any script. Nothing painted on.

## Shape

- A medium tank: shorter and narrower than a heavy tank, with a long, fairly flat hull and a sloped front glacis.
- The turret: a LOW, ROUNDED, DOMED cast turret (like an upturned bowl), sitting near the middle of the hull, a
  little forward. Around its front and sides, flat add-on composite armour panels stand off from the dome on
  brackets: a thick wedge or box panel on each front cheek and flat panels along the sides. The dome must still
  show on the roof and at the rear of the turret.
- ONE single long main gun with a thermal sleeve (a slightly thicker wrapped barrel), a fume extractor bulge about
  a third of the way along, and a plain muzzle with a small muzzle reference box on top. A boxy mantlet cover.
- A remote weapon station on the turret roof: a small armoured box on a turntable with a machine gun and a sensor
  block (two small dark glass windows). Plus a commander's sight on the roof and a loader's hatch.
- Slat (bar) armour: a cage of parallel horizontal bars on frames, standing off from the hull rear and the rear
  third of the hull sides, and around the turret bustle rack. It must read from above as a striped grille.
- Flat side skirts over the top of the running gear on the front two thirds of each side (the slat cage takes the
  rear third). Composite add-on panels on the front of the skirts and on the upper glacis.
- Running gear: 5 or 6 large road wheels per side, a drive sprocket at the rear, an idler at the front, track links
  visible as ridges.
- Stowage: a bustle basket on the turret rear holding canvas bags and a rolled camouflage net; three or four jerry
  cans in a rack on the hull rear or the side of the turret; a box or two on the rear fenders.
- Small details: smoke grenade dischargers on the turret sides, periscopes, tow hooks, headlights with guards,
  engine-deck grilles, a short antenna or two.

## Hard rules

1. Original design. Nothing copied from any game, film, kit or brand. Not a replica of a real tank either: a
   believable original design that mixes common features. No logos, letters or markings.
2. Units: 1 Blender unit = 1 game tile. Overall length including the gun (gun pointing forward) 3.0, hull length
   about 2.1, width over the tracks about 1.2, height to the turret roof about 0.62 (to the top of the remote
   weapon station about 0.8).
3. Axes as glTF expects: the FRONT of the tank (the gun) points along glTF +Z. In Blender (Z up) that is the
   -Y axis before export with the default "+Y up" export option. Pivot (origin of the root) at the ground centre:
   the centre of the footprint of the hull and tracks (not counting the gun overhang), the bottom of the tracks at
   height 0.
4. Triangles: 10,000 to 20,000 in total after export.
5. Named parts (object names in the GLB):
   - `IraqTank` — the root empty, parent of everything.
   - `Hull` — hull, skirts, add-on panels on the hull, slat armour on the hull, engine deck, stowage on the hull,
     lights.
   - `Tracks` — both tracks with the road wheels, sprockets and idlers (one object, or several whose names start
     with `Track`).
   - `Turret` — the turret with everything on it (add-on panels, remote weapon station, bustle basket and its
     stowage), a SEPARATE child of the root, with its object origin on the turret's vertical rotation axis (the
     centre of the turret ring) at the height of the turret ring. The game turns this node to aim.
   - `Gun` — the main gun barrel and mantlet, a child of `Turret`, origin on the trunnion (the pivot where the
     barrel meets the turret front).
6. Materials. At most 6 materials. One of them must be named exactly `TeamColor`: the panels that take the army
   colour (the game tints it). Put `TeamColor` on a few large, visible add-on armour panels: the turret cheek and
   side panels and the side skirt panels (about 15–20 % of the visible top area). Give it a mid-grey base colour
   with the same weathering as the rest. The other materials are named `Paint`, `Metal`, `Dark`, `Canvas`,
   `Glass` (or a subset).
7. Textures: one texture set only. Bake a 2048×2048 base-colour texture that shows panel lines, weld seams, bolt
   heads on the add-on panels, the soft dark edge wear and dust/grime toward the bottom, with one UV layout for
   the whole model (Smart UV Project is fine). A roughness map is welcome at 1024×1024. Export images as JPEG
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
