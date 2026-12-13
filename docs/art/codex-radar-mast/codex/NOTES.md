# Radar Mast

An original neutral capture point for `POINT_RADAR`. Four tapered steel legs and crossed braces carry a clipped service platform. A swept, eight-panel antenna turns above it. The equipment cabin, four guy wires, anchor plates and utility cover all sit on one weathered concrete pad. The outermost pad corners are about 1.17 tiles from the centre, leaving the radius-1.35 capture ring clear.

## Expected export

| Node | Role | Triangles |
| --- | --- | ---: |
| `RadarMast` | Root empty at ground centre | 0 |
| `Station` | Fixed mesh, child of the root | 6,020 |
| `Radar` | Rotating mesh, child of the root | 2,408 |
| **Total** | | **8,428** |

The counts are calculated from the scripted faces. The expected footprint is **1.80 × 1.80 tiles** and the height is **3.20 tiles**. The exported glTF uses +Y up. The cabin door faces +Z. The mast sits slightly behind the centre to leave room for the cabin. Turn `Radar` about its local Y axis at glTF coordinates `(-0.040, 2.415, -0.190)`. Its initial 13° angle is built into the mesh.

## Materials

All five materials share one embedded 1024 × 1024 base-colour JPEG. The script bakes dust, rust runs, panel wear, concrete joints and stains into the sheet.

| Material | Surfaces |
| --- | --- |
| `TeamColor` | Light grey cabin walls, folded roof edge and mast platform band |
| `PadConcrete` | Pad, footings, cabin plinth and step |
| `Galvanized` | Steel frame, railings, fittings and braces |
| `FieldPaint` | Khaki and faded olive panels, blades and housings |
| `DarkIron` | Screen, stays, recesses and bearing parts |

The roof edge and platform band expose the owner colour to the overhead camera. Their combined plan area is about 15% of the pad before occlusion. Visible coverage varies with the viewing angle and antenna rotation.

## Review

After source review, run from this folder with Blender 5.3.1.

```sh
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_radar_mast.py
```

The script writes `radar-mast.glb` and checks the file size, embedded image, materials, hierarchy, pivots, triangle counts and glTF bounds. It then stages a warm noon scene on sand for `preview.png`. The 1024 × 512 image pairs a 50° overhead three-quarter view with a level side view. A 0.30 × 0.90 × 0.30 tile box in glTF axis order shows soldier scale. Preview errors are reported separately and leave the checked GLB in place.

**Verification status** — Source review and hand counts only. Blender was not run, so actual export size, validation results, rendered appearance and in-game tint remain unverified. The Unity import, prefab and ledger entry belong to the later art pass. Use model ID `radar-mast-codex`, `"teamMaterials": ["TeamColor"]` and licence `own`.
