// The minimap picture as RGBA bytes, painted on the CPU. Hand-written: src/web/play/minimap.ts draws with the
// canvas 2D calls, which have no twin here; the rules of its drawing are kept (minimap.ts lines in the comments):
// +x to the right and +z up; the base picture once per size; fog, resource nodes, structures, units and the
// camera outline on each draw, in that order (lines 117-127); the sizes in tiles with a floor in client units
// (lines 21-28), at HudStyle.MINIMAP_RASTER_SCALE pixels per client unit (line 18). The raster samples the nearest
// tile and has no anti-aliasing, so its picture is close to the browser's but not equal.
using System;
using System.Collections.Generic;
using Rts.Sim;
using Rts.Play;
using static Rts.Play.JsNumber;
using static Rts.Play.MinimapModelModule;
using static Rts.Play.ConvertModule;

namespace Rts.Run
{
    /// RGBA bytes, top row first (row 0 = the largest tileY), square. Colours from HudStyle (MINIMAP_*) and HudTextModule.
    public sealed class MinimapRaster
    {
        /// Sizes in tiles, with a floor in client units (CSS pixels of the browser) so that small things stay visible.
        private const double UNIT_DOT_TILES = 2.4;     // new: larger than minimap.ts:22 (1.6), to read at a glance
        private const double UNIT_DOT_MIN_CLIENT = 3;  // new: minimap.ts:23 has 2
        private const uint RIM = 0x0E0F10FF;          // new: the dark rim around unit dots and structures
        private const double NODE_DOT_TILES = 1.2;     // minimap.ts:24
        private const double NODE_DOT_MIN_CLIENT = 2;  // minimap.ts:25
        private const double OUTLINE_WIDTH_CLIENT = 1.25; // minimap.ts:28
        private const int OPAQUE = 255;

        /// Pixels per side; 0 before the first Draw.
        public int size { get; private set; }
        /// size * size * 4; a new array only when the size changes.
        public byte[] pixels { get; private set; }
        /// The most darkness the fog may give a pixel, 0..255. 255 = the browser's fog (pure black where unseen);
        /// the Unity view lowers it so the terrain under the fog stays readable.
        public int fogLimit = 255;
        /// + 1 per Draw: the view uploads the picture when it changed.
        public int version { get; private set; }

        private readonly MapRender map;
        private readonly ResourceNode[] nodes;
        private readonly UnitTypeDef[] unitTypes;
        /// MinimapBase(map): one pixel per tile, row 0 = the largest tileY.
        private readonly byte[] tileColours;
        /// The fog of FogPixelsModule.WriteFogPixels: one pixel per tile, row 0 = the largest tileY.
        private readonly byte[] fogPixels;
        /// HudStyle.ColorOf of HudTextModule.TeamColor and RememberedColor, per player.
        private readonly uint[] teamColours;
        private readonly uint[] rememberedColours;

        // Per size (see Resize).
        private MinimapLayout layout;
        private double tilePixels;
        /// The base picture: the surround colour and the tile colours, nearest tile per pixel.
        private byte[] basePixels;
        /// Per raster column: the tile column under the pixel centre, or -1 outside the map rectangle.
        private int[] columnTiles;
        /// Per raster row: the picture row (0 = the largest tileY) under the pixel centre, or -1 outside the map rectangle.
        private int[] rowTiles;
        /// 1 for each pixel that the camera outline covers in this draw; all 0 between draws.
        private byte[] strokeMask;

        /// Reads MinimapModelModule.MinimapBase(map) once (it throws on a bad map). nodes: in the order of the map file.
        public MinimapRaster(MapRender map, ResourceNode[] nodes, UnitTypeDef[] unitTypes)
        {
            if (map == null || nodes == null || unitTypes == null) throw new SimException("minimap: the map, the nodes and the unit types are required");
            this.map = map;
            this.nodes = nodes;
            this.unitTypes = unitTypes;
            tileColours = MinimapBase(map);
            Retone(tileColours);
            // minimap.ts:205-207. MinimapBase has checked the map size, so the product fits an int.
            if (tileColours.Length != map.width * map.height * 4)
            {
                throw new SimException("minimap: base picture has " + tileColours.Length + " bytes for a " + map.width + " x " + map.height + " map");
            }
            fogPixels = new byte[tileColours.Length];
            teamColours = new uint[HudTextModule.TEAM_COLORS.Length];
            for (int player = 0; player < teamColours.Length; player++) teamColours[player] = HudStyle.ColorOf(HudTextModule.TeamColor(player));
            rememberedColours = new uint[HudTextModule.REMEMBERED_COLORS.Length];
            for (int player = 0; player < rememberedColours.Length; player++) rememberedColours[player] = HudStyle.ColorOf(HudTextModule.RememberedColor(player));
            size = 0;
            pixels = new byte[0];
            version = 0;
        }

        /// The tactical look of the HUD: the tile colours of MinimapBase become a desert duotone, from dark umber
        /// through sand to pale sand by their lightness, grass a little darker and olive; water becomes a deep slate.
        /// Team colours, nodes and the camera outline are painted later and keep their colours.
        private static void Retone(byte[] rgba)
        {
            for (int i = 0; i < rgba.Length; i += 4)
            {
                double r = rgba[i], g = rgba[i + 1], b = rgba[i + 2];
                double l = (0.3 * r + 0.59 * g + 0.11 * b) / 255;
                double outR, outG, outB;
                if (b > r + 20 && b >= g)
                {
                    double k = 0.85 + 0.5 * l;
                    outR = 46 * k; outG = 92 * k; outB = 112 * k;
                }
                else
                {
                    double t = Max(0, Min(1, (l - 0.12) / 0.55));
                    double lo = Min(1, t * 2), hi = Max(0, t * 2 - 1);
                    outR = 96 + (172 - 96) * lo + (226 - 172) * hi;
                    outG = 80 + (148 - 80) * lo + (208 - 148) * hi;
                    outB = 58 + (106 - 58) * lo + (166 - 106) * hi;
                    double grass = Max(0, Min(1, (g - (r + b) / 2) / 60));
                    double shade = 1 - 0.22 * grass;
                    outR = outR * shade - 6 * grass;
                    outG = outG * shade + 3 * grass;
                    outB = outB * shade - 4 * grass;
                }
                rgba[i] = (byte)Max(0, Min(255, Round(outR)));
                rgba[i + 1] = (byte)Max(0, Min(255, Round(outG)));
                rgba[i + 2] = (byte)Max(0, Min(255, Round(outB)));
            }
        }

        /// Paints base, fog, nodes, structures, units and the camera outline, in that order (minimap.ts:117-127).
        /// size: pixels per side; a new size rebuilds the base picture. corners: CameraControl.ViewCorners(), exactly 4.
        /// The sight must be updated with this snapshot.
        public void Draw(int size, Snapshot snapshot, Sight sight, GroundPoint[] corners)
        {
            if (size < 1) throw new SimException("minimap: the raster needs a positive size, got " + size);
            if (size != this.size) Resize(size);
            Array.Copy(basePixels, pixels, pixels.Length);
            // With no viewer every tile is in view and the fog is clear: the browser draws it, with no effect.
            if (sight.viewer != null) DrawFog(sight);
            DrawNodes(snapshot, sight);
            DrawStructures(sight);
            DrawUnits(snapshot, sight);
            DrawCameraOutline(corners);
            version += 1;
        }

        /// The geometry and the base picture of a size (minimap.ts:104-115, :196-201, :204-222).
        private void Resize(int newSize)
        {
            long bytes = (long)newSize * newSize * 4;
            if (bytes > int.MaxValue) throw new SimException("minimap: a raster of " + newSize + " pixels per side is too large");
            MinimapLayout next = new MinimapLayout { size = newSize, mapWidth = map.width, mapHeight = map.height };
            // rectOfMap of minimap.ts.
            double[] topLeft = WorldToMinimap(next, 0, map.height);
            double[] bottomRight = WorldToMinimap(next, map.width, 0);
            double left = topLeft[0];
            double top = topLeft[1];
            double right = bottomRight[0];
            double bottom = bottomRight[1];
            if (!(right > left && bottom > top)) throw new SimException("minimap: the layout does not put +x right and +z up");
            // The tile picture is stretched over the whole map rectangle (minimap.ts:220), so each axis has its own
            // scale. The dots take their size from the horizontal one (minimap.ts:113).
            double pixelsPerTile = (right - left) / map.width;
            double rowPixelsPerTile = (bottom - top) / map.height;

            int[] columns = new int[newSize];
            for (int c = 0; c < newSize; c++) columns[c] = -1;
            int columnEnd = PixelStart(right, newSize);
            for (int c = PixelStart(left, newSize); c < columnEnd; c++)
            {
                columns[c] = (int)Min(Max(Floor((c + 0.5 - left) / pixelsPerTile), 0.0), map.width - 1.0);
            }
            int[] rows = new int[newSize];
            for (int r = 0; r < newSize; r++) rows[r] = -1;
            int rowEnd = PixelStart(bottom, newSize);
            for (int r = PixelStart(top, newSize); r < rowEnd; r++)
            {
                rows[r] = (int)Min(Max(Floor((r + 0.5 - top) / rowPixelsPerTile), 0.0), map.height - 1.0);
            }

            byte[] picture = new byte[(int)bytes];
            for (int pixel = 0; pixel < picture.Length; pixel += 4) Paint(picture, pixel, HudStyle.MINIMAP_SURROUND);
            for (int r = 0; r < newSize; r++)
            {
                if (rows[r] < 0) continue;
                for (int c = 0; c < newSize; c++)
                {
                    if (columns[c] < 0) continue;
                    int pixel = (r * newSize + c) * 4;
                    int tile = (rows[r] * map.width + columns[c]) * 4;
                    picture[pixel] = tileColours[tile];
                    picture[pixel + 1] = tileColours[tile + 1];
                    picture[pixel + 2] = tileColours[tile + 2];
                    picture[pixel + 3] = OPAQUE;
                }
            }

            layout = next;
            tilePixels = pixelsPerTile;
            columnTiles = columns;
            rowTiles = rows;
            basePixels = picture;
            pixels = new byte[(int)bytes];
            strokeMask = new byte[newSize * newSize];
            size = newSize;
        }

        /// Black of the fog alpha over the map rectangle: each channel v becomes v * (255 - a) / 255, rounded.
        private void DrawFog(Sight sight)
        {
            FogPixelsModule.WriteFogPixels(sight.tiles, map.width, map.height, fogPixels);
            for (int r = 0; r < size; r++)
            {
                if (rowTiles[r] < 0) continue;
                for (int c = 0; c < size; c++)
                {
                    if (columnTiles[c] < 0) continue;
                    int clear = 255 - fogPixels[(rowTiles[r] * map.width + columnTiles[c]) * 4 + 3] * fogLimit / 255;
                    int pixel = (r * size + c) * 4;
                    pixels[pixel] = (byte)((pixels[pixel] * clear + 127) / 255);
                    pixels[pixel + 1] = (byte)((pixels[pixel + 1] * clear + 127) / 255);
                    pixels[pixel + 2] = (byte)((pixels[pixel + 2] * clear + 127) / 255);
                }
            }
        }

        /// minimap.ts:129-141.
        private void DrawNodes(Snapshot snapshot, Sight sight)
        {
            if (snapshot.resourceAmount.Length != nodes.Length)
            {
                throw new SimException("minimap: snapshot has " + snapshot.resourceAmount.Length + " resource amounts for " + nodes.Length + " nodes");
            }
            double side = Max(NODE_DOT_MIN_CLIENT * HudStyle.MINIMAP_RASTER_SCALE, NODE_DOT_TILES * tilePixels);
            for (int i = 0; i < nodes.Length; i++)
            {
                ResourceNode node = nodes[i];
                if (snapshot.resourceAmount[i] <= 0) continue;
                if (sight.tiles[node.tileY * map.width + node.tileX] == TypesModule.VISION_UNSEEN) continue;
                double[] centre = WorldToMinimap(layout, node.tileX + 0.5, node.tileY + 0.5);
                FillRect(centre[0] - side / 2, centre[1] - side / 2, centre[0] + side / 2, centre[1] + side / 2, HudStyle.MINIMAP_NODE);
            }
        }

        /// minimap.ts:143-152.
        private void DrawStructures(Sight sight)
        {
            foreach (SeenStructure structure in sight.structures)
            {
                int typeIndex = structure.typeIndex;
                if (typeIndex < 0 || typeIndex >= unitTypes.Length || unitTypes[typeIndex].structure == null)
                {
                    throw new SimException("minimap: type index " + typeIndex + " is not a structure type");
                }
                int footprint = unitTypes[typeIndex].structure.footprint;
                double[] topLeft = WorldToMinimap(layout, structure.tileX, structure.tileY + footprint);
                double[] bottomRight = WorldToMinimap(layout, structure.tileX + footprint, structure.tileY);
                uint colour = structure.current ? TeamColour(structure.owner) : RememberedColour(structure.owner);
                // A dark rim one raster pixel wide, then the fill: a building reads as a block, not a smear.
                FillRect(topLeft[0] - 1, topLeft[1] - 1, bottomRight[0] + 1, bottomRight[1] + 1, RIM);
                FillRect(topLeft[0], topLeft[1], bottomRight[0], bottomRight[1], colour);
            }
        }

        /// minimap.ts:154-166.
        private void DrawUnits(Snapshot snapshot, Sight sight)
        {
            if (sight.drawn.Length < snapshot.count)
            {
                throw new SimException("minimap: sight has " + sight.drawn.Length + " rows for a snapshot of " + snapshot.count + "; update the sight first");
            }
            double side = Max(UNIT_DOT_MIN_CLIENT * HudStyle.MINIMAP_RASTER_SCALE, UNIT_DOT_TILES * tilePixels);
            for (int row = 0; row < snapshot.count; row++)
            {
                if (sight.drawn[row] != 1) continue;
                int typeIndex = snapshot.typeIndex[row];
                if (typeIndex >= unitTypes.Length) throw new SimException("minimap: row " + row + " has unknown type index " + typeIndex);
                if (unitTypes[typeIndex].structure != null) continue;
                double[] centre = WorldToMinimap(layout, ToWorld(snapshot.x[row]), ToWorld(snapshot.y[row]));
                FillRect(centre[0] - side / 2 - 1, centre[1] - side / 2 - 1, centre[0] + side / 2 + 1, centre[1] + side / 2 + 1, RIM);
                FillRect(centre[0] - side / 2, centre[1] - side / 2, centre[0] + side / 2, centre[1] + side / 2, TeamColour(snapshot.owner[row]));
            }
        }

        /// minimap.ts:168-181: the closed path through the 4 view corners. The stroke is a row of squares of the
        /// line width along each edge, at most half a pixel apart; each covered pixel blends the colour once.
        private void DrawCameraOutline(GroundPoint[] corners)
        {
            if (corners.Length != 4) throw new SimException("minimap: the camera gave " + corners.Length + " view corners, expected 4");
            for (int i = 0; i < corners.Length; i++)
            {
                if (!IsFinite(corners[i].x) || !IsFinite(corners[i].z))
                {
                    throw new SimException("minimap: view corner " + i + " is not finite: (" + corners[i].x + ", " + corners[i].z + ")");
                }
            }
            double half = OUTLINE_WIDTH_CLIENT * HudStyle.MINIMAP_RASTER_SCALE / 2;
            for (int i = 0; i < corners.Length; i++)
            {
                GroundPoint from = corners[i];
                GroundPoint to = corners[(i + 1) % corners.Length];
                double[] a = WorldToMinimap(layout, from.x, from.z);
                double[] b = WorldToMinimap(layout, to.x, to.z);
                double dx = b[0] - a[0];
                double dy = b[1] - a[1];
                // The corners are finite, so the length is finite; it is at most the raster diagonal for corners on the map.
                double steps = Max(1.0, Ceil(Hypot(dx, dy) * 2));
                for (double k = 0; k <= steps; k++)
                {
                    double x = a[0] + dx * k / steps;
                    double y = a[1] + dy * k / steps;
                    MarkRect(x - half, y - half, x + half, y + half);
                }
            }
            uint outline = HudStyle.MINIMAP_OUTLINE;
            int alpha = (int)(outline & 0xFF);
            int red = (int)(outline >> 24);
            int green = (int)((outline >> 16) & 0xFF);
            int blue = (int)((outline >> 8) & 0xFF);
            for (int p = 0; p < strokeMask.Length; p++)
            {
                if (strokeMask[p] == 0) continue;
                strokeMask[p] = 0;
                int pixel = p * 4;
                pixels[pixel] = (byte)((red * alpha + pixels[pixel] * (255 - alpha) + 127) / 255);
                pixels[pixel + 1] = (byte)((green * alpha + pixels[pixel + 1] * (255 - alpha) + 127) / 255);
                pixels[pixel + 2] = (byte)((blue * alpha + pixels[pixel + 2] * (255 - alpha) + 127) / 255);
                pixels[pixel + 3] = OPAQUE;
            }
        }

        /// The first raster pixel whose centre lies at or past `edge`, clipped to [0, limit]. A rectangle
        /// [x0, x1) covers the pixels PixelStart(x0) to PixelStart(x1) - 1: the pixels whose centre it holds.
        private static int PixelStart(double edge, int limit)
        {
            return (int)Min(Max(Ceil(edge - 0.5), 0.0), (double)limit);
        }

        /// An opaque rectangle [x0, x1) x [y0, y1) in raster pixels (canvas fillRect without anti-aliasing).
        private void FillRect(double x0, double y0, double x1, double y1, uint colour)
        {
            int columnEnd = PixelStart(x1, size);
            int rowEnd = PixelStart(y1, size);
            for (int r = PixelStart(y0, size); r < rowEnd; r++)
            {
                for (int c = PixelStart(x0, size); c < columnEnd; c++) Paint(pixels, (r * size + c) * 4, colour);
            }
        }

        /// Marks the pixels of the rectangle [x0, x1) x [y0, y1) in the stroke mask.
        private void MarkRect(double x0, double y0, double x1, double y1)
        {
            int columnEnd = PixelStart(x1, size);
            int rowEnd = PixelStart(y1, size);
            for (int r = PixelStart(y0, size); r < rowEnd; r++)
            {
                for (int c = PixelStart(x0, size); c < columnEnd; c++) strokeMask[r * size + c] = 1;
            }
        }

        /// Writes an opaque colour (0xRRGGBBAA; its alpha is not used) at byte `pixel`.
        private static void Paint(byte[] target, int pixel, uint colour)
        {
            target[pixel] = (byte)(colour >> 24);
            target[pixel + 1] = (byte)((colour >> 16) & 0xFF);
            target[pixel + 2] = (byte)((colour >> 8) & 0xFF);
            target[pixel + 3] = OPAQUE;
        }

        private uint TeamColour(int player)
        {
            if (player < 0 || player >= teamColours.Length) throw new SimException("minimap: no team colour for player " + player);
            return teamColours[player];
        }

        private uint RememberedColour(int player)
        {
            if (player < 0 || player >= rememberedColours.Length) throw new SimException("minimap: no remembered colour for player " + player);
            return rememberedColours[player];
        }
    }
}
