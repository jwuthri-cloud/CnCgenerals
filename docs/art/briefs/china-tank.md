# Brief: China line tank (main battle tank)

You build ONE original 3D game model with Blender 5.3.1, headless, from a Python script that you write.
Blender: `/opt/homebrew/bin/blender -b --factory-startup --python build_tank.py`.
Work only in the current folder. No network, no downloads, no add-ons beyond what ships with Blender.
The script uses only `bpy`, `bmesh`, `mathutils` and the Python standard library.

## What it is

The "Line Tank", the main battle tank of the China army in an original real-time strategy game set in 2041.
It is cheaper and lighter than the other armies' tanks: lower, narrower, more compact. The player sees it
from far above (a camera at 50° down), so it must read at a glance: a low tracked hull with an angular
turret and a long gun.

## Look: grounded modern military realism

The game is a sun-baked desert battlefield under a hard noon sun, with low saturation. The tank must look
like a real, used combat vehicle. It must NOT look like a toy, a cartoon or sci-fi.

- Base paint: pale sand-grey (about #A8A08C), matte.
- Camouflage: a disruptive pattern of large angular blotches in dark olive (about #4E5138) and dark brown
  (about #5A4632) over the base, covering about 35–45 % of the hull and turret. Soft edges, not pixel noise.
- Wear: soft, dark edge wear (scuffed paint showing dark metal, about #3A3833) along hard edges, hatches and
  the front of the hull. NOT a white or light speckle.
- Dust and grime: a sand-coloured dust gradient toward the bottom (lower hull, skirts, wheels, tracks), dirt
  in crevices, faint streaks under hatches and vents.
- Running gear, tracks, gun mantlet cover and rubber: dark charcoal (#2A2B2A) with dust.
- Small metal parts (machine gun, hinges, tow hooks): dark worn steel. Periscope glass: dark green-blue.
- Saturation low everywhere. No bright colours, no glossy paint.

## Shape

- Low, compact tracked hull with a sloped glacis plate and a flat engine deck at the back.
- Six road wheels a side, a drive sprocket at the back, an idler at the front, return rollers, tracks with a
  visible link pattern.
- Side skirts covering the upper half of the running gear, in several plate sections.
- An angular welded turret, set forward of the hull centre: flat faceted plates, a sharp wedge front, sloped
  sides. Not a rounded cast turret.
- A long smoothbore gun with a fume extractor (a thicker cylinder about one third along the barrel) and a
  thermal sleeve look (slight segments). The gun reaches well past the front of the hull.
- An autoloader bustle at the back of the turret: a box that overhangs the turret rear, with a stowage
  basket or rail around it.
- Small details: a commander's hatch and a loader-side hatch with periscopes, a roof machine gun on a ring
  mount, two banks of smoke grenade dischargers on the turret sides, a sight box on the turret roof,
  headlight guards and tow hooks on the hull front, fuel drums or stowage boxes on the hull rear, exhaust
  grilles on the engine deck.

## Hard rules

1. Original design. Copy no shape from any game, film or brand, and no real vehicle exactly. No logos,
   emblems, stars, flags, letters, numbers or markings of any kind. No text on the model.
2. Units: 1 Blender unit = 1 game tile. Hull length (front to back, without the gun) 2.3, width 1.25 (with
   skirts), height to the turret roof about 0.75 (the roof machine gun may stand higher). The gun reaches
   about 0.9 past the front of the hull.
3. Axes as glTF expects: the FRONT of the tank points along glTF +Z. In Blender (Z up) that is the -Y axis
   before export with the default "+Y up" export option. Pivot (origin of the root) at the ground centre:
   the centre of the hull footprint (not counting the gun), the bottom of the tracks at height 0.
4. Triangles: 10,000 to 20,000 in total after export.
5. Named parts (object names in the GLB):
   - `LineTank` — the root empty, parent of everything.
   - `Hull` — hull, skirts, deck details, stowage.
   - `Tracks` — running gear and tracks (one object or several objects whose names start with `Track` or
     `Wheel`), children of the root or of `Hull`.
   - `Turret` — a SEPARATE object for the turret with everything that turns with it (gun, bustle, hatches,
     machine gun, smoke dischargers). Its origin is on the turret ring axis (the vertical axis it turns
     about), at the height of the turret ring. The gun points along the tank's front with zero rotation.
   - `Gun` — optional, a child of `Turret`.
6. Materials. At most 5 materials. One of them must be named exactly `TeamColor`: the panels that take the
   army colour (the game tints it). Put `TeamColor` on a few panels that are visible from above: for example
   the side-skirt sections and two panels on the turret roof or bustle sides, about 10–20 % of the visible
   top area. Give it a mid-grey base colour with the same wear and dust as the rest.
   The other materials are named `Paint` (the camouflaged armour, textured), `Dark` (tracks, rubber,
   mantlet cover), `Metal` and `Glass` (or a subset).
7. Textures: bake ONE texture set for the whole model with one UV layout (Smart UV Project is fine):
   - a 2048×2048 base-colour texture with the camouflage, panel lines, soft dark edge wear and dust, saved
     as JPEG (quality about 88);
   - optionally one 1024×1024 roughness map (PNG or JPEG).
   No other textures. Pack the images into the GLB. The whole GLB must be under 4 MB.
   If baking fails, fall back to flat PBR colours and say so.
8. Export one binary glTF: `tank.glb` in this folder (Y up, apply modifiers, include materials and packed
   images, no cameras, no lights, no animation).

## Deliverables in this folder

- `build_tank.py` — the full, rerunnable Blender script (builds the scene from empty and exports).
- `tank.glb` — the model.
- `preview.png` — one render from 50° above, front three-quarter, made by the same script, in a hard
  noon sun.
- `NOTES.md` — triangle count, size, file size, the names of objects and materials, what you could not do.

Check your own result before you finish: re-import the GLB in a fresh Blender, print the triangle count,
the bounding box, the object names and the material names, check the turret is a separate node with its
origin on the ring axis, check the file size, and fix what does not match this brief.
