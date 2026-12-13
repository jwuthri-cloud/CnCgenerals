# Pump Station

`build_pump_station.py` builds an original neutral capture point for `POINT_PUMP`. A squat storage tank and a ventilated pump house share a clipped concrete pad. One pipe connects the tank to the house and a smaller branch turns down into the pad. Each run has a handwheel, flanged fittings and low concrete supports. The ladder, manway, breather and door are fixed geometry.

## Expected asset

| Property | Design value |
| --- | --- |
| Hierarchy | `PumpStation` empty with one mesh child, `StationWorks` |
| glTF size (X × Y × Z) | 2.20 × 1.40 × 2.20 tiles, +Y up |
| Pivot | Ground centre at (0, 0, 0) |
| Service door | Faces glTF +Z, Blender −Y |
| Capture clearance | Pad corners reach about 1.283 tiles from the pivot. The ring radius is 1.35. |
| Triangles | 8,828 expected from the source faces |
| Base colour | One embedded 1024 × 1024 RGB JPEG shared by five materials |

The triangle estimate includes 228 for the pad and drain, 2,880 for the tank assembly, 1,248 for the pump house and 4,472 for the pipework and fittings.

| Material | Use |
| --- | --- |
| `CastConcrete` | Pad, plinths, stucco, steps and supports |
| `FieldPaint` | Khaki shell, olive steelwork, roof panels and oxide-red valve wheels |
| `Galvanized` | Ladder, couplings, fasteners and exposed metalwork |
| `DarkIron` | Gaskets, recessed vents, clamps and sill details |
| `TeamColor` | Upper tank band and pump-house roof edge, neutral light grey before tinting |

The band turns onto the tank lid and the fascia borders the roof. Together they cover about 13% of the pad in plan view. Only `TeamColor` takes the owner's tint. The script bakes dust, welds, rust streaks, joint lines and foundation staining into the atlas with a fixed seed.

## Build and review

After reviewing the script, run it from this folder with Blender 5.3.1.

```sh
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_pump_station.py
```

The script writes `pump-station.glb` and reads its JSON and binary chunks back. It checks the hierarchy, pivot, materials, triangle count, dimensions, embedded JPEG and file size below 3 MB. An export or validation error raises before rendering.

Eevee then renders `preview.png` at 1024 × 512. The left panel looks down from 50° and the right panel shows the side. Both include a 0.30 × 0.90 × 0.30 tile reference box on sand. The preview setup is excluded from the GLB. A render exception leaves the checked GLB in place. Temporary images use a temporary subfolder beside the script.

**Review status.** The script has had a static review only. Blender was not run, so the actual export count, file size, appearance and preview remain unverified. The Unity import, ledger and prefab are left for the art pass under `pump-station-codex`.
