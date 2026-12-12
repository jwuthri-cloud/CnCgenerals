# Paris · Dôme des Invalides

Original static RTS landmark. Rebuilt and verified with Blender 5.3.1.

## Export check

The script inspected the GLB and re-imported it in a fresh Blender process. The indexed triangle count matches the imported mesh count.

| Object | Parent | Triangles | Materials |
| --- | --- | ---: | --- |
| Paris_InvalidesDome | — | 0 | — |
| Base | Paris_InvalidesDome | 966 | Stone, Lead, Paving, Dark |
| Church | Paris_InvalidesDome | 3,568 | Stone, Lead, Paving |
| Dome | Paris_InvalidesDome | 13,552 | Stone, Lead, Gilt, Dark |

**18,086 triangles** across the three meshes (90.4% of the budget). The GLB is **2,042,380 bytes** (2.04 MB).

| glTF axis | Minimum | Maximum | Tiles |
| --- | ---: | ---: | ---: |
| X | -2.500 | 2.500 | 5.000 |
| Y (height) | 0.000 | 7.000 | 7.000 |
| Z | -2.500 | 2.500 | 5.000 |

The root is at street level at (0, 0, 0). One unit equals one tile. The portico faces +Z. The breach is cut through the +X dome skin. There are no lights, cameras, animations or skins in the GLB.

All five materials use the same embedded 2048 × 2048 JPEG at quality 88. The image occupies buffer view 4 (867,184 bytes) and has no URI. All meshes have a single UV set. The script bakes the atlas procedurally in UV space, reusing regions for repeated architectural elements. Four adjoining dome panels carry localized stripping and soot.

## Scope and simplifications

The chapel is an original exterior interpretation for a distant camera. Small window recesses, glazing bars, stone carving and most garlands are painted into the atlas. The torn rim, peeled sheets, broken supports, raised bosses and meridian ribs use geometry. The dark recess behind the opening is local to the breach. There is no complete interior. No flat-colour fallback was needed.

## Rebuild

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_invalides_dome.py` in this directory. A second headless Blender process checks the saved GLB, rewrites these measurements and renders both PNGs. Only the previews include the surrounding street and studio lighting.
