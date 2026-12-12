# Brief: Iraq Scout Helicopter

You build ONE original 3D game model with Blender 5.3.1, headless, from a Python script that you write.
Blender: `/opt/homebrew/bin/blender -b --factory-startup --python build.py`.
Work only in the current folder. No network, no downloads, no add-ons beyond what ships with Blender.
The script uses only `bpy`, `bmesh`, `mathutils` and the Python standard library.
Reference pictures in this folder: `ref-1-iraq-tank.png` (picture 1) and `ref-2-iraq-jet-apron.png` (picture 2).

## What it is

The "Scout Helicopter" of the Iraq army in an original real-time strategy game set in 2041: a light, fast
helicopter with long sight and light guns. It runs ahead of the Iraq columns to find the enemy.

The player sees it from far above (a camera at 50° down), mostly from the top, in flight. It must read at a
glance: its outline from above is what matters most.

## Look of the Iraq air arm: grounded modern military, NOT a toy, NOT sci-fi

Picture 1 is the Iraq tank and picture 2 the Iraq Jet Apron, both already made and approved for this game: this
aircraft belongs to the same army (same sand paint, same dusty, worn finish, same level of detail). Iraq is a
regular national army, like the other armies in the game: a professional air arm, NEVER an insurgent or militia
look. The game is a sun-baked desert battlefield under a hard noon sun, with low saturation.

- Paint: light desert sand (about #C4AE86 to #B8A27A) with LARGE, soft-edged, WAVY bands of light brown (about
  #9C8460) across the top surfaces, about 30 % of them: a two-tone desert scheme, low contrast, low saturation.
  Matte: roughness about 0.75-0.85. A dark grey-brown (about #3A3833) anti-glare panel on top of the nose ahead of
  the canopy.
- The Iraq tell from above: the palest aircraft, slim and long, fast outlines, with clear canopies (dark smoky glass
  in dark grey frames).
- Dark gunmetal (about #2E2F2C) for the gun muzzle, the exhausts, intake lips, tyres, rotor hub and antennas.
- Wear: soft dark edge wear on leading edges and panel edges (never a white speckle), exhaust soot, khaki dust and
  grime heavier on the lower surfaces and the landing gear, faint streaks behind vents. Readable panel lines,
  fastener rows, small access hatches.
- No text, no numbers, no emblems, no roundels, no flags, no insignia, no slogans, in any script. Nothing painted on.

## The four air arms must be easy to tell apart from above

The player sees aircraft almost only from the top (a camera 50° down, an aircraft about 60 to 120 pixels long on
screen). Each army's aircraft share one look, and the four looks differ at a glance:

- **USA (Reach)**: flat coyote tan, one colour, with a few olive-drab panels. Crisp, faceted, angular surfaces with
  sharp chines, like cut plates: the cleanest, most refined outlines. Manned, with faceted flat-paned canopies.
- **China (Scale)**: pale sand-grey with large angular dark-olive and dark-brown blotches (like the China tank).
  All UNMANNED: no cockpit and no canopy anywhere; smooth blended bodies, small dark sensor windows.
- **Soviet (Steel)**: faded dark olive-drab, the darkest of the four. Heavy, boxy, armoured, bolted plates and
  rivets, flat armoured glass panes, broad rotor blades. Helicopters only.
- **Iraq (Stride)**: the palest: light desert sand with large soft-edged wavy bands of light brown. Slim, long,
  fast outlines. Manned, with clear canopies framed in dark grey.

## Shape

- A small, light, angular two-seat cabin (two crew side by side) with a large framed windscreen of flat panes
  (dark smoky glass in dark grey frames) and a dark anti-glare panel above it. NOT a round bubble.
- One turbine engine on top of the cabin behind the mast, under a slim cowling with a grille and an exhaust pipe
  pointing back, soot behind it.
- A four-blade main rotor with slim blades. Rotor diameter about 1.4. NO sight ball on top of the mast.
- A small chin turret with twin light machine guns (`Turret` and `Gun`), and a small sensor window above it.
- A slim tailboom ending in a T-TAIL: a swept fin with a small horizontal tailplane on top, small end plates, and an
  open two-blade tail rotor on the LEFT side of the fin.
- Landing gear: a pair of SKIDS on two cross tubes.
- Small details: steps on the skids, antennas, a wire cutter, access panels.
- Clearly the lightest helicopter of the game: slim, small and fast in outline.

## Hard rules

1. Original design. Copy no shape from any game (nothing from Command & Conquer, Red Alert, StarCraft or any other
   strategy game), film, kit or brand, and no real aircraft exactly (no Apache, Tiger, Comanche, Mi-24, Mi-28,
   Ka-50/52, Kiowa, A-10, Su-25, F-16, F-22, F-35, MiG, Mirage, Rafale, MQ-9, GJ-11 or any other). No logos, emblems,
   roundels, stars, flags, letters, numbers or markings of any kind. No text on the model.
2. Units: 1 Blender unit = 1 game tile. Overall length from the nose to the back of the tail 1.6; main rotor
   diameter 1.4 (the blades at rest, one blade pointing straight back along the tail); cabin width about 0.26;
   height to the top of the rotor hub about 0.48. The longest horizontal side of the whole model is 1.6 (this is
   its `lengthTiles`).
3. Axes as glTF expects: the FRONT (the nose) points along glTF +Z. In Blender (Z up) that is the -Y axis before
   export with the default "+Y up" export option. Pivot (origin of the root) on the ground directly below the
   centre of mass (about the middle of the fuselage, under the rotor mast for a helicopter), with
   the bottom of the skids or wheels at height 0 (landed): nothing below height 0.
4. Triangles: 4,000 to 8,000 in total after export, all nodes together.
5. Named parts (object names in the GLB):
   - `IraqScoutHelicopter` - the root empty, parent of everything.
   - `Body` - the fuselage and every fixed part not listed below, a child of the root.
   - `Rotor` - the main rotor (blades and hub), a separate child of `Body`, origin on the mast axis at the hub,
     so it spins about its own vertical axis.
   - `TailRotor` - the tail rotor, a separate child of `Body`, origin at its hub, on its spin axis (sideways).
   - `Turret` - the chin turret, a separate child of `Body`, origin on its vertical turning axis.
   - `Gun` - the twin machine guns, a child of `Turret`, origin on their elevation (pitch) axis, pointing straight
     forward at rest.
   Moving parts are separate objects with their origin on their axis, in their rest pose, with zero rotation.
6. Materials: at most 5. One is named exactly `TeamColor`: the panels that take the army colour (the game tints
   it): the tops of the cowling, the two horizontal tailplane halves and a band on the tail fin. About 8-12 % of the area seen from straight above, no more. Mid-grey base colour (about #9A9A9A)
   with the same wear and dust as the rest. Plain colour only: no emblem, no stripes pattern, no flag. The others
   are named `Paint` (the painted skin, textured), `Dark`, `Metal` and `Glass` (or a subset).
7. Textures: bake ONE texture set for the whole model with one UV layout (Smart UV Project is fine): a
   2048x2048 base-colour texture with the paint scheme, panel lines, soft dark edge wear, soot and dust, saved
   as JPEG (`export_image_format='JPEG'`, quality about 88); optionally one roughness map of at most 1024x1024.
   No other textures. Pack the images into the GLB. The whole GLB must be under 4 MB. If baking fails, fall back
   to flat PBR colours and say so.
8. Export one binary glTF: `scout-helicopter.glb` in this folder (Y up, apply modifiers, keep the hierarchy and the names
   above, include materials, packed images and empties, no cameras, no lights, no animation). Export with
   `export_keep_originals=False`: with `True`, Blender gives each image both a `uri` and a `bufferView`, and the
   game refuses the file. Each image in the GLB must have a `bufferView` and no `uri`.

## Deliverables in this folder

- `build.py` - the full, rerunnable Blender script (builds the scene from empty and exports).
- `scout-helicopter.glb` - the model.
- `preview.png` - one render from 50° above, front three-quarter, made by the same script, in a hard noon sun on
  desert ground.
- `preview-top.png` - the same model seen from straight above (orthographic), on the same ground: the view the
  player sees most. Check that it reads as this aircraft and as this army.
- `NOTES.md` - triangle count (in all and per node), size, file size, the names of objects, parents and materials,
  the origins of the moving parts and empties, the `TeamColor` share of the top view, what you could not do. Write
  it early and update it, so it exists even if the run stops.

Check your own result before you finish: re-import the GLB in a fresh Blender, print the triangle count, the
bounding box, the object names and parents, the origins of the moving parts and empties, the material names and
the file size, and check that every image has a `bufferView` and no `uri`. Use tolerances of about 0.03 for
sizes. Look at your top preview next to the reference pictures: if it reads as a toy (too clean, too saturated,
too rounded), as sci-fi, or not as the same army, fix it. Fix what does not match this brief.
