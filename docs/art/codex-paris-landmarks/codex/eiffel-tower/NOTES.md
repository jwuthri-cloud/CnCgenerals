# Paris · Eiffel Tower

Static landmark for the Paris map. All measurements use one tile per Blender unit. The root is at the centre of the underside of the plinth. In glTF, X runs across the frontage, Y is height, and the front faces positive Z. The scorched pile is at negative X and positive Z.

## Verified export

A fresh Blender 5.3.1 process re-imported `eiffel_tower.glb` and measured the world-space vertices. Triangle counts agree with the index buffers in the binary.

| Object | Type | Parent | Triangles | Materials |
| --- | --- | --- | ---: | --- |
| Paris_EiffelTower | Empty | None | 0 | None |
| Tower | Mesh | Paris_EiffelTower | 19,384 | Iron, Dark |
| Base | Mesh | Paris_EiffelTower | 1,521 | Iron, Stone, Paving |
| **Total** | | | **20,905** | **4 materials** |

- Dimensions in glTF X, Y, Z are **5.000 × 13.480 × 5.000** tiles.
- X and Z each span −2.500 to +2.500. Y spans 0.000 to 13.480. The root origin is (0, 0, 0).
- File size is **2,019,300 bytes** (2.02 MB). The mesh uses 83.6% of the 25,000 triangle budget.
- One opaque 2048 × 2048 base-colour JPEG, baked at quality 88, is shared by all four matte materials. The image is embedded in buffer view 4 with no URI. Each mesh has one UV set.
- The export contains no camera, lighting, animation or skin.

## Construction and scope

The four curved legs, main cross-bracing, arch ribs, guardrails, observation galleries and antenna are geometry. The damaged leg has a torn opening, three hanging members and a buckled chord. The broken gallery edge, soot, fallen metal and stone fragments are fixed in place.

The script rasterizes a shared UV atlas from procedural paint, stone and paving patterns. The square plaza has dedicated UV space. Repeated girders and architectural trim reuse strips for rivets, joints, relief and weathering. The stair and lift ways are simplified ducts. The galleries have no interiors. No flat-colour fallback was needed. All requested deliverables were produced.

## Rebuild

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_eiffel_tower.py` from this folder. The script generates its own texture, exports with `export_keep_originals=False`, and invokes a second factory-startup Blender process to verify the GLB and write these notes. The two renders use a separate presentation ground and overcast lighting added after export. The front three-quarter view looks down 50° and the overhead view places the damaged corner at lower left.

To check the current binary alone, append `-- --verify` to the command.
