# Brief: USA main battle tank

You build ONE original 3D game model with Blender 5.3.1, headless, from a Python script that you write.
Blender: `/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_tank.py`.
Work only in the current folder. No network, no downloads, no add-ons beyond what ships with Blender.

## What it is

The main battle tank of the USA army in an original real-time strategy game set in a present-day desert war.
The player sees it from far above (a camera about 50° down, the tank about 120 pixels long on screen), so it
must read at a glance: a low, wide, heavy tracked hull, a flat angular turret, a long gun.

## Look: grounded modern military

Not a toy, not sci-fi. It must look like a real, used, present-day Western main battle tank, but its exact shape
is your own design (see the hard rules).

- Paint: flat desert tan / khaki (about #B59E76 to #A89270), low saturation, matte. Olive drab accents (about
  #5E6146) on a few parts: stowage boxes, the machine gun mount, crew-hatch rims or the side-skirt edges.
  Dark gunmetal (about #2E2F2C) for the tracks, road-wheel tyres, the gun muzzle, vision blocks, exhausts.
- Wear: chipped and worn paint on the edges, dust and dried mud toward the bottom (hull sides, skirts, road
  wheels, tracks are the dirtiest), lighter sun-bleached top surfaces, some soot at the exhaust. No rust.
- Readable panel lines and armour-plate seams, bolt rows, lifting eyes, tow hooks, headlight guards.
- The attached picture is the game at its current look: sun-baked desert ground under a hard noon sun.
  The tank must sit in that light without looking bright or plastic. Keep colours muted.

### Shape (in the spirit of a modern Western main battle tank)

- Hull: long, low and wide, with a sloped glacis plate at the front, armoured side skirts that cover the
  upper half of the tracks, an engine deck at the back with grilles and an exhaust, mudguards at both ends.
- Running gear: on each side 6 or 7 road wheels, a drive sprocket at the back, an idler at the front, and a
  track with visible links (modelled or textured) wrapped around them. The road wheels show below the skirts.
- Turret: flat, wide and angular, faceted, sitting a little behind the middle of the hull, with a bustle at
  the back carrying stowage racks or boxes. A long smoothbore gun with a thermal sleeve and a muzzle reference
  sensor, a mantlet where it enters the turret.
- Small details: two crew hatches on the turret roof (one with a heavy machine gun on a pintle mount), a
  sight box or periscope head, periscopes / vision blocks around the hatches, smoke grenade launchers on the
  turret sides, one or two antennas (thin, short), a tow cable on the hull side.

## Hard rules

1. Original design. Nothing copied from Command & Conquer or any other game, film, kit or brand: no copied
   shapes from a specific real tank model either (take the general idea of a modern Western MBT, not the
   exact outline of a known tank). No text, no numbers, no insignia, no flags.
2. Units: 1 Blender unit = 1 game tile. Total length with the gun pointing forward: 3.0. Hull length about
   2.3. Width over the tracks / skirts about 1.15. Height to the turret roof about 0.72 (hatches and gun
   mount may go up to about 0.85; antennas do not count, keep them under 1.1).
3. Axes as glTF expects: the FRONT of the tank (and the gun, at rest) points along glTF +Z. In Blender
   (Z up) that is the -Y axis, with the default "+Y up" export option. Pivot of the root at the ground centre
   of the hull footprint (not of the whole model with the gun): the lowest point of the tracks at height 0.
4. Triangles: 10,000 to 20,000 in total after export.
5. Named parts (object names in the GLB). The game turns the turret by name, so these matter:
   - `Tank` — the root empty, parent of everything.
   - `Hull` — the hull, skirts, engine deck, everything that does not turn and is not running gear.
   - `Tracks` — tracks, road wheels, sprockets and idlers: one object, or several objects whose names start
     with `Track` or `Wheel`.
   - `Turret` — the turret and everything on it. Its object origin must be ON the vertical axis the turret
     turns about (the centre of the turret ring), at the height where the turret meets the hull roof.
     The turret object has no rotation and no scale applied in a way that moves that origin.
   - `Gun` — the gun barrel and mantlet, a CHILD of `Turret`, its origin on the trunnion (the axis the gun
     would elevate about).
   - `MachineGun` — the roof machine gun, a child of `Turret`.
   Everything on the turret (hatches, sight, smoke launchers, racks, antennas) is the turret or its children.
6. Materials: at most 6. One must be named exactly `TeamColor`: the parts that take the army colour (the game
   tints them). Put it on a narrow band or a few small panels that read from above: for example the turret
   roof stowage-box lids and a stripe on the turret sides or on the top edge of the side skirts. About 8–12 %
   of the visible top area, no more: the tank must stay tan. Give it a light grey base colour (#9A9A9A) and
   the same wear as the rest. The other materials are named `Paint`, `Olive`, `Dark`, `Metal`, `Glass`
   (or a subset).
7. Textures: bake ONE texture set for the whole model with one UV layout (Smart UV Project is fine): a
   2048×2048 base colour that shows the panel lines, edge wear, dust and grime, and a 1024×1024 roughness map.
   A normal map (1024 or 2048) for panel lines and bolts is welcome if you can bake it. Pack the images into
   the GLB. Export the colour images as JPEG (glTF export option `export_image_format='JPEG'`), the normal map
   may stay PNG. The whole GLB must stay under 5 MB. If baking fails, fall back to flat PBR colours and say so.
8. Export one binary glTF: `tank.glb` in this folder (Y up, apply modifiers, keep the object hierarchy and the
   names above, include materials and packed images, no cameras, no lights, no animation).

## Deliverables in this folder

- `build_tank.py` — the full, rerunnable Blender script (builds the scene from empty and exports).
- `tank.glb` — the model.
- `preview.png` — one render from 50° above, front three-quarter, under a hard warm sun on a sandy ground,
  made by the same script.
- `NOTES.md` — triangle count, size, file size, the names of objects and materials, the turret pivot
  position, what you could not do.

Check your own result before you finish: re-import the GLB in a fresh Blender, print the triangle count, the
bounding box, the object names with their parents, the world position of the `Turret` origin and the material
names, and fix what does not match this brief. Look at your preview: if the tank reads as a toy (too clean,
too saturated, too rounded), fix it.
