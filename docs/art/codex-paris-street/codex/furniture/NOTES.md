# Paris street furniture · Kit 3, group 2

Rebuild all five assets from this directory with Blender 5.3.1.

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build_furniture.py
```

Measurements use glTF **(X, Y, Z)** in tiles. Y is up and +Z faces the viewer. Every root is an empty at (0, 0, 0), centred on the footprint. Its only child is the named mesh. On the metro entrance, Y = 0 is the pavement surface.

| File | Triangles / limit | Bounds minimum | Bounds maximum | Bytes |
| --- | ---: | --- | --- | ---: |
| [`street-lamp.glb`](street-lamp.glb) | 398 / 400 | (-0.104811, 0, -0.087) | (0.104811, 1, 0.087) | 127,556 |
| [`bench.glb`](bench.glb) | 276 / 300 | (-0.3, 0, -0.1) | (0.3, 0.166, 0.1) | 190,684 |
| [`kiosk.glb`](kiosk.glb) | 790 / 800 | (-0.25, 0, -0.25) | (0.25, 0.805, 0.25) | 164,592 |
| [`bollards.glb`](bollards.glb) | 296 / 300 | (-0.5, 0, -0.034756) | (0.5, 0.14, 0.034756) | 132,760 |
| [`metro-railing.glb`](metro-railing.glb) | 710 / 800 | (-0.5, -0.3, -0.25) | (0.5, 0.129, 0.25) | 209,552 |

## street-lamp.glb

`Paris_StreetLamp` → `Paris_StreetLamp_LanternAndPost`  
Materials are `Iron`, `Glass`, `Metal`.

The foot stays flat under a 3.9° lean. A pair of iron scrolls curls beneath a four-pane, unlit lantern.

## bench.glb

`Paris_Bench` → `Paris_Bench_FrameAndSlats`  
Materials are `Iron`, `Wood`.

Four seat boards and two back boards face +Z. The top board has a gap with splintered ends.

## kiosk.glb

`Paris_Kiosk` → `Paris_Kiosk_Booth`  
Materials are `Stone`, `Iron`, `Enamel`, `Metal`.

The octagonal booth has a closed shutter, a creased right panel and soot spreading onto the folded zinc roof.

## bollards.glb

`Paris_Bollards` → `Paris_Bollards_Posts`  
Materials are `Iron`, `Burnt`.

From left to right the second casting has a hollow fracture and the third leans 16°. Base centres are evenly spaced.

## metro-railing.glb

`Paris_MetroRailing` → `Paris_MetroRailing_Stairwell`  
Materials are `Stone`, `Ground`, `Iron`.

The +Z approach is open. Twelve steps descend towards −Z onto a dark landing. The slab is 0.01 thick. Leave a hole in the game terrain below the opening so it does not cover the stairs.

## Validation

Each GLB was re-imported in a fresh Blender 5.3.1 process. The triangle counts agree with the binary index counts. Every mesh has one UV map. All materials in each file share a single 1024 × 1024 base-colour JPEG at quality 88. Each image has a `bufferView` and no `uri`. All surfaces are opaque and matte. No flat-colour fallback was needed.

[Preview](preview.png) uses the exported assets at their original scale, a 50° downward view and a one-tile grid. The asphalt, lighting and camera exist only in the render.

All requested assets and checks completed. No known omissions.
