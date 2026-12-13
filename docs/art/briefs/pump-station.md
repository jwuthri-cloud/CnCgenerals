# Brief: Pump Station (capture point, all maps)

You write ONE Blender 5.3.1 Python script that builds ONE original 3D game model and exports it. **Do not run Blender
or any other program**: only write the files below. A person reads the script first and then runs it with
`/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_pump_station.py`.
The script may use only `bpy`, `bmesh`, `mathutils` and the Python standard library; no subprocess, no network, and it
writes only in its own folder (`os.path.dirname(os.path.abspath(__file__))`). Because nobody runs it before the
review, write it carefully: it must work the first time.

## What it is

A neutral **capture point** of an original real-time strategy game set in 2041 (milestone-1 design, section 3.7).
Infantry captures it; while a player owns it, it works for that player. It cannot be attacked. The Pump Station is
an industrial water and fuel pumping station: a squat cylindrical storage tank, a pump house, pipe runs on low supports and valve wheels, on a concrete pad. It must read at a glance from far above (a camera at 50° down) as a place worth holding, not as a base
building of any army.

The game draws it today as plain boxes (`unity/Assets/Rts/Game/PointViews.cs`, kind `POINT_PUMP`); this model replaces
them. The game loads it from `Resources/Rts/Points/pump-station-codex` and tints its `TeamColor` material in the owner's
colour (a light concrete grey while nobody owns it). A progress ring of radius 1.35 is drawn on the ground around it
during a capture, so keep the ground within that radius low and clear.

## Look: grounded modern realism, NOT a toy, NOT sci-fi

- Colours of a desert war: sun-bleached concrete, tan, desert khaki and faded olive paint, galvanised steel. Weathered concrete, galvanised and painted steel, rust streaks, dust on every top surface. Matte (roughness
  0.7 to 0.95), low saturation.
- No text, no numbers, no emblems, no signs, no flags, no slogans, no lights or emission.
- Original design: copy no shape from any game, film or kit.

## Hard rules

1. Size: footprint about 2.2 x 2.2 tiles (1 tile = 1 unit), height about 1.4. Pivot at the ground centre, height 0.
   glTF +Y up (model in Blender Z up, export with the default "+Y up"). It has no front that matters, but put the
   main face (the pump house door) toward glTF +Z (Blender -Y).
2. Triangles: 4,000 to 12,000 after export.
3. Named parts: the root empty `PumpStation`; one or a few mesh objects under it. No `Scaffold`, no `Rubble`.
4. Materials: at most 5. One is named exactly `TeamColor`: the tank band and the pump-house roof edge (about 10 to 20% of the top view).
5. Textures: one baked 1024×1024 base-colour JPEG at most, packed into the GLB; or flat PBR colours. Under 3 MB.
6. Export one binary glTF `pump-station.glb` with `export_keep_originals=False`: each image has a `bufferView` and no
   `uri`. No cameras, lights or animation.

## Deliverables in this folder

- `build_pump_station.py`: builds the scene from empty, exports the GLB, checks the export by reading the GLB's JSON chunk with
  the standard library (node names, material names, triangle count, bounding box) and raises if it does not match this
  brief (use a tolerance of 0.05 tiles for sizes), then renders `preview.png` (1024 × 512: three-quarter from 50° above,
  and the side) with Eevee on a sandy ground under a warm noon sun, with a box of 0.3 × 0.9 × 0.3 next to it for the
  scale of a soldier. Wrap the render so that a failure there does not lose the GLB.
- `NOTES.md`: what the script makes, the expected triangle count, size, object and material names, what you could not do.

When it is done, the art pass converts it like the other Codex models: it goes to `unity/Assets/Rts/Models/pump-station-codex/`
with a models.json entry `pump-station-codex` (`"teamMaterials": ["TeamColor"]`), a ledger entry (licence `own`), and a prefab
in `Resources/Rts/Points/pump-station-codex`.
