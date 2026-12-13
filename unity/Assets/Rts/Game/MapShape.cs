// The look of the map around what the simulation knows: crags on the ridges, the land past the map edge, the roads,
// craters and forest floor. Visual only: nothing here goes back to Rts.Run or the simulation. The rule that keeps the
// look honest: every tile that units can enter keeps the height of the heightfield exactly; only the inside of a
// blocked ridge is raised, and only outside the map does the land rise into hills. The same map gives the same shape
// (a hash, no random source).
using System;
using System.Collections.Generic;
using Rts.Play;
using UnityEngine;

namespace Rts.Game
{
    public sealed class MapShape
    {
        /// How far the land goes past each map edge, in world units.
        public const int SKIRT = 110;
        /// Texels of the look mask per tile.
        public const int MASK_TEXELS = 4;

        public readonly MapRender map;
        public readonly Heightfield ground;
        public readonly int width, height;
        public readonly float waterY;
        /// Raise of each corner of the ground mesh ((width + 1) * (height + 1)); 0 on every corner a unit can reach.
        private readonly float[] lift;
        /// Per tile: distance in tiles to the nearest road centre line (large when far).
        public readonly float[] roadDistance;
        /// Centres to keep clear of scatter (bases, crystal fields, ruins), with radii in world units.
        public readonly List<Vector3> keepClear = new List<Vector3>();
        /// The road centre lines, smoothed, in world x and z.
        public readonly List<List<Vector2>> roads = new List<List<Vector2>>();
        public readonly List<Vector3> craters = new List<Vector3>(); // x, z, radius
        public readonly List<Vector2> bases = new List<Vector2>();
        /// The city plan of the map, or null. A city has no crags, woods or dirt roads: its blocks are flattened to
        /// just above the street so the buildings of CityView stand on them (docs/design/map-paris.md).
        public readonly CityLayout city;
        /// How far under the street a city's river is drawn (world units).
        public const float CITY_WATER_BELOW_STREET = 1.1f;

        public MapShape(MapRender map, Heightfield ground, Snapshot start, Rts.Sim.UnitTypeDef[] units, Rts.Run.FeedResources resources, CityLayout city = null)
        {
            if (map == null || ground == null) throw new InvalidOperationException("MapShape needs the map and the heightfield.");
            this.map = map;
            this.ground = ground;
            this.city = city != null && city.size == map.width && city.size == map.height ? city : null;
            width = map.width;
            height = map.height;
            waterY = (float)ground.waterHeight;
            // A city draws its river high, just under the quay tops, so the Seine reads as full from the game camera
            // (visual only: the simulation's water level and the passable tiles do not change).
            if (this.city != null)
            {
                for (int t = 0; t < width * height; t++)
                {
                    if (this.city.At(t % width, t / width) != CityLayout.STREET) continue;
                    waterY = (float)ground.HeightAt(t % width + 0.5, t / width + 0.5) - CITY_WATER_BELOW_STREET;
                    break;
                }
            }
            if (start != null && units != null)
            {
                for (int row = 0; row < start.count; row++)
                {
                    int type = start.typeIndex[row];
                    if (type < 0 || type >= units.Length || units[type].structure == null) continue;
                    Vector2 at = new Vector2(start.x[row] / (float)Rts.Sim.ConstantsModule.FP_ONE, start.y[row] / (float)Rts.Sim.ConstantsModule.FP_ONE);
                    bases.Add(at);
                    keepClear.Add(new Vector3(at.x, at.y, 14f));
                }
            }
            // The capture points (Pump Station, Radar Mast): no dressing on them, so the base barrier ring opens there.
            if (start != null && start.points != null)
            {
                for (int at = 0; at + 2 < start.points.Length; at += Rts.Play.ProtocolModule.POINT_FIELDS)
                    keepClear.Add(new Vector3(start.points[at + 1] + 0.5f, start.points[at + 2] + 0.5f, 3.5f));
            }
            List<Vector2> crystals = new List<Vector2>();
            if (resources != null)
            {
                for (int i = 0; i < resources.count; i++)
                {
                    crystals.Add(new Vector2((float)resources.x[i], (float)resources.z[i]));
                    keepClear.Add(new Vector3((float)resources.x[i], (float)resources.z[i], 4.5f));
                }
            }
            lift = BuildLift();
            roadDistance = new float[width * height];
            for (int i = 0; i < roadDistance.Length; i++) roadDistance[i] = 999f;
            if (this.city == null) PlanRoads(crystals);
            PlaceCraters();
        }

        // ---- tiles

        public bool InMap(int tx, int ty) { return tx >= 0 && ty >= 0 && tx < width && ty < height; }
        public bool Water(int tx, int ty) { return map.heights[ty * width + tx] < map.waterLevel; }
        public bool Passable(int tx, int ty) { return map.passable[ty * width + tx] != 0; }
        /// Dry land that units cannot enter: the slopes of the ridges.
        public bool Ridge(int tx, int ty) { return !Passable(tx, ty) && !Water(tx, ty); }

        public float RoadDistanceAt(float x, float z)
        {
            int tx = Mathf.Clamp((int)x, 0, width - 1), ty = Mathf.Clamp((int)z, 0, height - 1);
            return roadDistance[ty * width + tx];
        }

        /// True when a point is at least `margin` world units from every keep-clear centre (beyond its radius).
        public bool Clear(float x, float z, float margin)
        {
            for (int i = 0; i < keepClear.Count; i++)
            {
                Vector3 k = keepClear[i];
                float dx = k.x - x, dz = k.y - z, r = k.z + margin;
                if (dx * dx + dz * dz < r * r) return false;
            }
            return true;
        }

        // ---- heights

        /// The ground mesh height plus the crags, inside the map; the skirt outside.
        public float Height(float x, float z)
        {
            if (x >= 0 && z >= 0 && x <= width && z <= height) return (float)ground.HeightAt(x, z) + LiftAt(x, z);
            return SkirtHeight(x, z);
        }

        /// The crag raise at a corner of the ground mesh.
        public float CornerLift(int cx, int cz) { return lift[cz * (width + 1) + cx]; }

        public float LiftAt(float x, float z)
        {
            float px = Mathf.Clamp(x, 0, width), pz = Mathf.Clamp(z, 0, height);
            int tx = Math.Min((int)px, width - 1), tz = Math.Min((int)pz, height - 1);
            float fx = px - tx, fz = pz - tz;
            float a = CornerLift(tx, tz), b = CornerLift(tx + 1, tz), c = CornerLift(tx, tz + 1), d = CornerLift(tx + 1, tz + 1);
            return Mathf.Lerp(Mathf.Lerp(a, b, fx), Mathf.Lerp(c, d, fx), fz);
        }

        /// Distance from a point to the map rectangle (0 inside).
        public float Outside(float x, float z)
        {
            float dx = Math.Max(0, Math.Max(-x, x - width)), dz = Math.Max(0, Math.Max(-z, z - height));
            return Mathf.Sqrt(dx * dx + dz * dz);
        }

        /// Past the edge: the edge height carried out, then rolling hills that grow with the distance, and a ring of
        /// higher hills far out that closes the view.
        public float SkirtHeight(float x, float z)
        {
            float cx = Mathf.Clamp(x, 0, width), cz = Mathf.Clamp(z, 0, height);
            float edge = (float)ground.HeightAt(cx, cz) + LiftAt(cx, cz);
            float d = Outside(x, z);
            // A city goes on past the edge: the river runs straight out and the streets stay flat (CityView puts
            // blocks on them); far out a low rise closes the view.
            if (city != null) return edge + (edge < waterY ? 0f : 6f * Smooth(70f, 110f, d));
            float hills = 9f * Fbm(x * 0.022f, z * 0.022f, 3) + 3.5f * Fbm(x * 0.08f + 17f, z * 0.08f, 2);
            float ring = 14f * Smooth(35f, 100f, d) * (0.6f + 0.8f * Fbm(x * 0.012f + 5f, z * 0.012f, 2));
            // Where the edge is water, a lake whose shore rises from 14 to 40 units out; where it is land, hills from
            // 3 units out. The two blend by the edge height, so the land has no step where the edge leaves the water.
            float rise = Smooth(14f, 40f, d + 10f * (Fbm(x * 0.05f, z * 0.05f, 2) - 0.5f));
            float lake = edge + rise * ((float)ground.maxHeight * 0.55f - edge + hills) + ring;
            float land = edge + Smooth(3f, 40f, d) * (hills + 1.5f) + ring;
            return Mathf.Lerp(lake, land, Smooth(waterY - 0.5f, waterY + 3f, edge));
        }

        private float[] BuildLift()
        {
            if (city != null) return CityLift();
            // Distance in tiles from each ridge tile to the nearest tile that is not ridge (a two-pass chamfer).
            int n = width * height;
            float[] dist = new float[n];
            for (int t = 0; t < n; t++) dist[t] = Ridge(t % width, t / width) ? 999f : 0f;
            for (int pass = 0; pass < 2; pass++)
            {
                for (int k = 0; k < n; k++)
                {
                    int t = pass == 0 ? k : n - 1 - k;
                    if (dist[t] == 0) continue;
                    int x = t % width, y = t / width, s = pass == 0 ? -1 : 1;
                    float best = dist[t];
                    best = Math.Min(best, Dist(dist, x + s, y) + 1f);
                    best = Math.Min(best, Dist(dist, x, y + s) + 1f);
                    best = Math.Min(best, Dist(dist, x + s, y + s) + 1.41f);
                    best = Math.Min(best, Dist(dist, x - s, y + s) + 1.41f);
                    dist[t] = best;
                }
            }
            float[] result = new float[(width + 1) * (height + 1)];
            for (int cz = 0; cz <= height; cz++)
            {
                for (int cx = 0; cx <= width; cx++)
                {
                    // A corner is raised only when every tile around it is ridge; the least deep of them sets how far.
                    float depth = 999f;
                    for (int oz = -1; oz <= 0; oz++)
                        for (int ox = -1; ox <= 0; ox++)
                        {
                            int tx = Mathf.Clamp(cx + ox, 0, width - 1), tz = Mathf.Clamp(cz + oz, 0, height - 1);
                            depth = Math.Min(depth, dist[tz * width + tx]);
                        }
                    if (depth <= 0 || depth > 900) continue;
                    float crag = 0.55f + 0.9f * Fbm(cx * 0.21f, cz * 0.21f, 3) + 0.35f * Hash(cx, cz, 61);
                    result[cz * (width + 1) + cx] = Smooth(0.5f, 3f, depth) * 3.2f * crag;
                }
            }
            return result;
        }

        /// A city: each ground corner with only block or landmark tiles around it is lowered to CITY_GROUND above the
        /// street, so the raised rings of the heightfield never poke through a roof. Corners next to a tile units can
        /// enter keep their height (the rule of this class).
        private float[] CityLift()
        {
            const float CITY_GROUND = 0.2f;
            float street = float.MaxValue;
            for (int t = 0; t < width * height && street == float.MaxValue; t++)
            {
                if (city.At(t % width, t / width) == CityLayout.STREET) street = (float)ground.HeightAt(t % width + 0.5, t / width + 0.5);
            }
            float[] result = new float[(width + 1) * (height + 1)];
            if (street == float.MaxValue) return result;
            float bed = float.MaxValue;
            for (int t = 0; t < width * height && bed == float.MaxValue; t++)
            {
                if (city.At(t % width, t / width) == CityLayout.WATER) bed = (float)ground.HeightAt(t % width + 0.5, t / width + 0.5);
            }
            for (int cz = 0; cz <= height; cz++)
            {
                for (int cx = 0; cx <= width; cx++)
                {
                    bool raised = true;
                    for (int oz = -1; oz <= 0 && raised; oz++)
                        for (int ox = -1; ox <= 0 && raised; ox++)
                            raised = city.Raised(Mathf.Clamp(cx + ox, 0, width - 1), Mathf.Clamp(cz + oz, 0, height - 1));
                    float here = (float)ground.HeightAt(cx, cz);
                    if (raised) { result[cz * (width + 1) + cx] = Math.Min(0f, street + CITY_GROUND - here); continue; }
                    // The river: a corner with only water, bridge decks and impassable quay edges around it (and at
                    // least one wet tile) drops to the river bed, so the water fills the channel up to the quay walls
                    // and runs under the bridges. The quay and bridge models stand over the drop.
                    if (bed != float.MaxValue && InRiver(cx, cz)) result[cz * (width + 1) + cx] = Math.Min(0f, bed - here);
                }
            }
            return result;
        }

        private bool InRiver(int cx, int cz)
        {
            bool wet = false;
            for (int oz = -1; oz <= 0; oz++)
                for (int ox = -1; ox <= 0; ox++)
                {
                    int tx = Mathf.Clamp(cx + ox, 0, width - 1), tz = Mathf.Clamp(cz + oz, 0, height - 1);
                    char c = city.At(tx, tz);
                    if (c == CityLayout.WATER || c == CityLayout.BRIDGE) { wet = true; continue; }
                    if (Passable(tx, tz) || city.Raised(tx, tz)) return false;
                }
            return wet;
        }

        private float Dist(float[] dist, int x, int y) { return x < 0 || y < 0 || x >= width || y >= height ? 999f : dist[y * width + x]; }

        // ---- roads: A* over the tiles units can enter, from base to base and from each base to the crystal fields

        private void PlanRoads(List<Vector2> crystals)
        {
            if (bases.Count < 2) return;
            Vector2 a = bases[0], b = bases[bases.Count - 1];
            AddRoad(a, b);
            // Each base to the two crystal fields nearest the middle (the contested ones).
            Vector2 middle = new Vector2(width / 2f, height / 2f);
            crystals.Sort((p, q) => (p - middle).sqrMagnitude.CompareTo((q - middle).sqrMagnitude));
            for (int i = 0; i < Math.Min(2, crystals.Count); i++)
            {
                Vector2 near = (crystals[i] - a).sqrMagnitude < (crystals[i] - b).sqrMagnitude ? a : b;
                AddRoad(near, crystals[i]);
            }
        }

        private void AddRoad(Vector2 from, Vector2 to)
        {
            List<Vector2> path = Path((int)from.x, (int)from.y, (int)to.x, (int)to.y);
            if (path == null || path.Count < 4) return;
            // Smooth twice (Chaikin), then keep the part outside the bases: a road stops at the yard.
            for (int k = 0; k < 3; k++) path = Chaikin(path);
            List<Vector2> kept = new List<Vector2>();
            foreach (Vector2 p in path)
            {
                bool inBase = false;
                foreach (Vector2 c in bases) if ((p - c).sqrMagnitude < 9.5f * 9.5f) inBase = true;
                if (!inBase && (p - to).sqrMagnitude > 2.5f * 2.5f) kept.Add(p);
            }
            if (kept.Count < 2) return;
            roads.Add(kept);
            // The distance field of the tiles near the line.
            for (int i = 0; i + 1 < kept.Count; i++)
            {
                Vector2 p = kept[i], q = kept[i + 1];
                int x0 = Math.Max(0, (int)Math.Min(p.x, q.x) - 6), x1 = Math.Min(width - 1, (int)Math.Max(p.x, q.x) + 6);
                int y0 = Math.Max(0, (int)Math.Min(p.y, q.y) - 6), y1 = Math.Min(height - 1, (int)Math.Max(p.y, q.y) + 6);
                for (int y = y0; y <= y1; y++)
                    for (int x = x0; x <= x1; x++)
                    {
                        float d = SegmentDistance(new Vector2(x + 0.5f, y + 0.5f), p, q);
                        if (d < roadDistance[y * width + x]) roadDistance[y * width + x] = d;
                    }
            }
        }

        private List<Vector2> Path(int sx, int sy, int gx, int gy)
        {
            int n = width * height;
            float[] cost = new float[n];
            int[] from = new int[n];
            bool[] closed = new bool[n];
            for (int i = 0; i < n; i++) { cost[i] = float.MaxValue; from[i] = -1; }
            sx = Mathf.Clamp(sx, 0, width - 1); sy = Mathf.Clamp(sy, 0, height - 1);
            gx = Mathf.Clamp(gx, 0, width - 1); gy = Mathf.Clamp(gy, 0, height - 1);
            int start = sy * width + sx, goal = gy * width + gx;
            // ponytail: a sorted set as the open list; fine for 16k tiles, a binary heap if maps grow past 512 x 512.
            SortedSet<(float, int)> open = new SortedSet<(float, int)>();
            cost[start] = 0;
            open.Add((0, start));
            int[] dx = { 1, -1, 0, 0, 1, 1, -1, -1 }, dy = { 0, 0, 1, -1, 1, -1, 1, -1 };
            while (open.Count > 0)
            {
                (float _, int t) = open.Min;
                open.Remove(open.Min);
                if (closed[t]) continue;
                closed[t] = true;
                if (t == goal) break;
                int x = t % width, y = t / width;
                for (int k = 0; k < 8; k++)
                {
                    int nx = x + dx[k], ny = y + dy[k];
                    if (!InMap(nx, ny)) continue;
                    int u = ny * width + nx;
                    if (closed[u] || (!Passable(nx, ny) && u != goal)) continue;
                    float slope = Math.Abs(map.heights[u] - map.heights[t]);
                    // Roads keep off steep ground and away from the ridges and the water.
                    float near = 0;
                    for (int r = 0; r < 4; r++) { int ax = nx + dx[r] * 2, ay = ny + dy[r] * 2; if (InMap(ax, ay) && !Passable(ax, ay)) near += 1.5f; }
                    float step = (k < 4 ? 1f : 1.414f) * (1f + slope * 0.35f + near) + 0.3f * Hash(nx, ny, 77);
                    float c = cost[t] + step;
                    if (c < cost[u])
                    {
                        cost[u] = c;
                        from[u] = t;
                        float hx = nx - gx, hy = ny - gy;
                        open.Add((c + Mathf.Sqrt(hx * hx + hy * hy), u));
                    }
                }
            }
            if (from[goal] < 0) return null;
            List<Vector2> path = new List<Vector2>();
            for (int t = goal; t >= 0; t = from[t]) path.Add(new Vector2(t % width + 0.5f, t / width + 0.5f));
            path.Reverse();
            return path;
        }

        private static List<Vector2> Chaikin(List<Vector2> p)
        {
            List<Vector2> o = new List<Vector2> { p[0] };
            for (int i = 0; i + 1 < p.Count; i++)
            {
                o.Add(Vector2.Lerp(p[i], p[i + 1], 0.25f));
                o.Add(Vector2.Lerp(p[i], p[i + 1], 0.75f));
            }
            o.Add(p[p.Count - 1]);
            return o;
        }

        private static float SegmentDistance(Vector2 p, Vector2 a, Vector2 b)
        {
            Vector2 ab = b - a;
            float t = ab.sqrMagnitude > 0 ? Mathf.Clamp01(Vector2.Dot(p - a, ab) / ab.sqrMagnitude) : 0;
            return (p - (a + ab * t)).magnitude;
        }

        // ---- craters: old shell holes on open ground, away from the roads, bases and crystals

        private void PlaceCraters()
        {
            int wanted = width * height / 700;
            for (int tries = 0; tries < wanted * 30 && craters.Count < wanted; tries++)
            {
                float x = 2 + (width - 4) * Hash(tries, 3, 91), z = 2 + (height - 4) * Hash(tries, 5, 92);
                int tx = (int)x, tz = (int)z;
                if (!Passable(tx, tz) || roadDistance[tz * width + tx] < 2.5f || !Clear(x, z, 2f) || NearBlocked(tx, tz, 2)) continue;
                float r = 0.7f + 1.3f * Hash(tries, 7, 93);
                craters.Add(new Vector3(x, z, r));
            }
        }

        public bool NearBlocked(int tx, int ty, int range)
        {
            for (int y = ty - range; y <= ty + range; y++)
                for (int x = tx - range; x <= tx + range; x++)
                    if (InMap(x, y) && !Passable(x, y)) return true;
            return false;
        }

        // ---- the look mask: r road, g wheel ruts, b crater scorch, a forest floor. Linear data, MASK_TEXELS per tile.

        public Texture2D BuildMask()
        {
            int w = width * MASK_TEXELS, h = height * MASK_TEXELS;
            byte[] px = new byte[w * h * 4];
            float[] best = new float[w * h];
            for (int i = 0; i < best.Length; i++) best[i] = 999f;
            const float HALF = 1.15f;
            foreach (List<Vector2> road in roads)
            {
                for (int i = 0; i + 1 < road.Count; i++)
                {
                    Vector2 p = road[i] * MASK_TEXELS, q = road[i + 1] * MASK_TEXELS;
                    int x0 = Math.Max(0, (int)(Math.Min(p.x, q.x) - 3 * MASK_TEXELS)), x1 = Math.Min(w - 1, (int)(Math.Max(p.x, q.x) + 3 * MASK_TEXELS));
                    int y0 = Math.Max(0, (int)(Math.Min(p.y, q.y) - 3 * MASK_TEXELS)), y1 = Math.Min(h - 1, (int)(Math.Max(p.y, q.y) + 3 * MASK_TEXELS));
                    for (int y = y0; y <= y1; y++)
                        for (int x = x0; x <= x1; x++)
                        {
                            float d = SegmentDistance(new Vector2(x + 0.5f, y + 0.5f), p, q) / MASK_TEXELS;
                            if (d < best[y * w + x]) best[y * w + x] = d;
                        }
                }
            }
            for (int y = 0; y < h; y++)
            {
                for (int x = 0; x < w; x++)
                {
                    int i = y * w + x, p = i * 4;
                    float wx = (x + 0.5f) / MASK_TEXELS, wz = (y + 0.5f) / MASK_TEXELS;
                    // A ragged edge: the road width breathes along its length.
                    float d = best[i] + 0.35f * (Fbm(wx * 0.6f, wz * 0.6f, 2) - 0.5f);
                    float road = 1f - Smooth(HALF - 0.45f, HALF + 0.35f, d);
                    float ruts = road * Mathf.Exp(-Sq((Math.Abs(best[i]) - 0.42f) / 0.11f));
                    int tx = Math.Min(width - 1, (int)wx), tz = Math.Min(height - 1, (int)wz);
                    // Forest floor under the ridge woods: the ridge tiles and a band around them.
                    float forest = city != null ? 0f : Ridge(tx, tz) ? 1f : NearRidge(tx, tz) ? 0.55f : 0f;
                    px[p] = ToByte(road);
                    px[p + 1] = ToByte(ruts);
                    px[p + 3] = ToByte(forest * (0.7f + 0.3f * Fbm(wx * 0.4f, wz * 0.4f, 2)));
                }
            }
            foreach (Vector3 c in craters)
            {
                int x0 = Math.Max(0, (int)((c.x - c.z - 1) * MASK_TEXELS)), x1 = Math.Min(w - 1, (int)((c.x + c.z + 1) * MASK_TEXELS));
                int y0 = Math.Max(0, (int)((c.y - c.z - 1) * MASK_TEXELS)), y1 = Math.Min(h - 1, (int)((c.y + c.z + 1) * MASK_TEXELS));
                for (int y = y0; y <= y1; y++)
                    for (int x = x0; x <= x1; x++)
                    {
                        float d = new Vector2((x + 0.5f) / MASK_TEXELS - c.x, (y + 0.5f) / MASK_TEXELS - c.y).magnitude / c.z;
                        // Dark in the hole, a lighter thrown-out rim (the shader reads under 0.5 as rim, over as scorch).
                        float v = d < 0.8f ? 0.55f + 0.45f * (1f - d / 0.8f) : d < 1.25f ? 0.4f * (1f - Math.Abs(d - 1.02f) / 0.23f) : 0f;
                        int p = (y * w + x) * 4;
                        px[p + 2] = (byte)Math.Max(px[p + 2], ToByte(v));
                    }
            }
            Texture2D texture = new Texture2D(w, h, TextureFormat.RGBA32, true, true);
            texture.wrapMode = TextureWrapMode.Clamp;
            texture.filterMode = FilterMode.Trilinear;
            texture.anisoLevel = 4;
            texture.SetPixelData(px, 0, 0);
            texture.Apply(true, true);
            return texture;
        }

        private bool NearRidge(int tx, int ty)
        {
            for (int y = ty - 1; y <= ty + 1; y++)
                for (int x = tx - 1; x <= tx + 1; x++)
                    if (InMap(x, y) && Ridge(x, y)) return true;
            return false;
        }

        // ---- noise

        private static float Sq(float v) { return v * v; }
        private static byte ToByte(float v) { return (byte)Mathf.Clamp(Mathf.RoundToInt(v * 255f), 0, 255); }

        public static float Smooth(float a, float b, float x)
        {
            float t = Mathf.Clamp01((x - a) / (b - a));
            return t * t * (3 - 2 * t);
        }

        /// A number in [0, 1) from two integers and a salt.
        public static float Hash(int x, int y, int salt)
        {
            unchecked
            {
                uint h = (uint)x * 374761393u + (uint)y * 668265263u + (uint)salt * 2246822519u;
                h = (h ^ (h >> 13)) * 1274126177u;
                h ^= h >> 16;
                return (h & 0xFFFFFF) / 16777216f;
            }
        }

        /// Smooth value noise in [0, 1).
        public static float Noise(float x, float y)
        {
            int ix = Mathf.FloorToInt(x), iy = Mathf.FloorToInt(y);
            float fx = x - ix, fy = y - iy;
            fx = fx * fx * (3 - 2 * fx);
            fy = fy * fy * (3 - 2 * fy);
            float a = Hash(ix, iy, 7), b = Hash(ix + 1, iy, 7), c = Hash(ix, iy + 1, 7), d = Hash(ix + 1, iy + 1, 7);
            return Mathf.Lerp(Mathf.Lerp(a, b, fx), Mathf.Lerp(c, d, fx), fy);
        }

        /// Octaves of Noise, normalised to [0, 1).
        public static float Fbm(float x, float y, int octaves)
        {
            float sum = 0, amp = 1, total = 0;
            for (int o = 0; o < octaves; o++)
            {
                sum += Noise(x, y) * amp;
                total += amp;
                x = x * 2.03f + 31.7f;
                y = y * 2.03f - 11.3f;
                amp *= 0.5f;
            }
            return sum / total;
        }
    }
}
