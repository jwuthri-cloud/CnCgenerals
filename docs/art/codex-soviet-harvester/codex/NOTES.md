# Soviet Ore Carrier

An original, unarmed tracked ore hauler. The front scoop feeds a rear-tipping armoured hopper.

## Verified GLB

- 17,838 triangles after a fresh Blender 5.3.1 import.
- 2.6000 tiles long × 1.3580 wide × 1.2544 high.
- 2,352,744 bytes (2.24 MiB).
- The root is at the ground-centred footprint origin. The collector faces glTF +Z (Blender −Y).
- Blender world-space bounds run from (-0.6790, -1.3000, 0.0000) to (0.6790, 1.3000, 1.2544).

## Assembly

| Object | Parent | Triangles | Function |
|---|---|---:|---|
| `Harvester` | — | 0 | Ground pivot |
| `Body` | Harvester | 4,479 | Chassis, cab, engine, lights and hydraulic hardware |
| `Wheels` | Harvester | 6,340 | Two tracks, six road wheels per side, idlers and drive sprockets |
| `Bin` | Harvester | 2,465 | Armoured hopper, hinge at Blender (0, 1.065, 0.565) |
| `Load` | Bin | 2,834 | Toggle visibility to empty the hopper |
| `Scoop` | Harvester | 1,720 | Collector with cutting teeth, hinge at Blender (0, −0.710, 0.396) |

## Finishes

`Paint`, `Metal`, `Dark`, `Glass`, `TeamColor`, `Ore`.

The neutral-grey cab plating, hopper shoulders and side inserts use `TeamColor`. Multiply their base colour by the team tint in the game shader.

A vertical ray grid over the imported model measured 17.8% team-colour coverage of the visible top area.

One shared UV layout. Embedded 2048 × 2048 base colour and 1024 × 1024 roughness/metallic JPEGs, quality 85. Both images are shared by all six materials.

The re-import check also hid the load to expose the hopper floor and tipped the bin 25° to verify that it carries the load about the rear hinge.

## Rebuild

`/opt/homebrew/bin/blender -b --factory-startup --python build_harvester.py`

The script builds and bakes the vehicle, exports the GLB, renders the 50° front three-quarter preview, and validates the exported file in a second Blender process.

All requested deliverables were produced.
