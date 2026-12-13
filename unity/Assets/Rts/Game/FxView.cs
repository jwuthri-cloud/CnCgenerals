// Battle effects of the view layer: explosions with fireballs, smoke, debris, sparks, a shock ring and a scorch mark
// for each death the viewer saw (FrameOutput.deaths), and muzzle flashes, tracers, shells and impacts for units that
// attack (FeedUnits.state). A small CPU particle system: camera-facing quads in two dynamic meshes, one additive
// (fire, light) and one alpha-blended (smoke, debris, scorch). The look only: nothing here reaches the simulation, so
// the random source is free to differ between runs.
using System;
using System.Collections.Generic;
using Rts.Run;
using UnityEngine;
using UnityEngine.Rendering;

namespace Rts.Game
{
    public sealed class FxView
    {
        private const int MAX_PARTICLES = 3000;  // per layer
        private const int MAX_DECALS = 160;
        private const int ADD = 0;
        private const int ALPHA = 1;
        // The cells of the 2 x 2 texture atlas.
        public const int DISC = 0;    // a soft round glow
        public const int CLOUD = 1;   // a puff with a broken edge and inner shading
        public const int STREAK = 2;  // a thin line, stretched along the particle's motion
        public const int STAR = 3;    // a four-point flash
        private const float STRETCH_SECONDS = 0.035f;  // a streak is as long as its path in this time

        private readonly Layer[] layers = new Layer[2];
        private readonly Rts.Play.Heightfield ground;
        private readonly Texture2D softTexture;
        private readonly System.Random random = new System.Random(7);

        // Scorch marks: flat quads on the ground in the alpha mesh.
        private readonly List<Decal> decals = new List<Decal>();
        // Fires that keep burning on a destroyed structure.
        private readonly List<Emitter> emitters = new List<Emitter>();
        // Shells and rockets in flight.
        private readonly List<Shot> shots = new List<Shot>();
        // Time until the next shot of each attacking unit, by feed key.
        private readonly Dictionary<long, float> cooldowns = new Dictionary<long, float>();
        private readonly HashSet<long> seen = new HashSet<long>();
        private int deathsRead;
        private bool disposed;

        // Sound hooks (MatchAudio); null = silent. A shot: the unit's type index and the muzzle. An impact: the shot kind
        // (0 bullet, 1 rocket, 2 shell) and the ground point. A death: the place, the size and whether it was a structure.
        public Action<int, Vector3> shotSound;
        public Action<int, Vector3> impactSound;
        public Action<Vector3, float, bool> blastSound;

        public FxView(Transform parent, Rts.Play.Heightfield ground)
        {
            if (parent == null) throw new InvalidOperationException("FxView: the parent transform is null.");
            if (ground == null) throw new InvalidOperationException("FxView: the heightfield is null.");
            this.ground = ground;
            softTexture = MakeAtlas(128);
            try
            {
                layers[ADD] = new Layer(parent, "FxAdditive", LookMaterials.Make(LookMaterials.FX_ADDITIVE), softTexture);
                layers[ALPHA] = new Layer(parent, "FxAlpha", LookMaterials.Make(LookMaterials.FX_ALPHA), softTexture);
            }
            catch
            {
                Dispose();
                throw;
            }
        }

        public void Apply(FrameOutput output, Camera camera, float dt)
        {
            if (disposed || camera == null) return;
            dt = Math.Min(Math.Max(dt, 0f), 0.1f);
            if (output.deaths != null)
            {
                // A new match gives a new, shorter list.
                if (deathsRead > output.deaths.Count) deathsRead = 0;
                for (; deathsRead < output.deaths.Count; deathsRead++)
                {
                    DeathEvent d = output.deaths[deathsRead];
                    Vector3 at = new Vector3((float)d.x, (float)ground.HeightAt(d.x, d.z), (float)d.z);
                    Explode(at, (float)d.size, d.structure);
                    if (blastSound != null) blastSound(at, (float)d.size, d.structure);
                }
            }
            if (output.units != null) Fire(output.units, output.structures, dt);
            if (output.structures != null) Damaged(output.structures, dt);
            if (output.units != null && output.resources != null) Dig(output.units, output.resources, dt);
            Step(dt);
            Vector3 right = camera.transform.right;
            Vector3 up = camera.transform.up;
            layers[ADD].Build(right, up, null);
            layers[ALPHA].Build(right, up, decals);
        }

        /// Light smoke from the base smokestacks (PropsView.chimneys), drifting with the wind; none from a stack whose
        /// props are hidden in the fog. Call after Apply: the puffs show from the next frame. The first call fills the
        /// plumes, so a picture taken early shows them whole.
        public void Chimneys(List<Vector3> tops, Func<Vector3, bool> shown, float dt)
        {
            if (disposed || tops == null) return;
            if (chimneyCarry == null || chimneyCarry.Length != tops.Count)
            {
                chimneyCarry = new float[tops.Count];
                for (int i = 0; i < tops.Count; i++)
                {
                    if (shown != null && !shown(tops[i])) continue;
                    for (float age = 0f; age < CHIMNEY_LIFE; age += 0.4f) Puff(tops[i], age);
                }
                return;
            }
            dt = Math.Min(Math.Max(dt, 0f), 0.1f);
            for (int i = 0; i < tops.Count; i++)
            {
                if (shown != null && !shown(tops[i])) continue;
                chimneyCarry[i] += CHIMNEY_RATE * dt;
                for (; chimneyCarry[i] >= 1f; chimneyCarry[i] -= 1f) Puff(tops[i], 0f);
            }
        }

        private const float CHIMNEY_LIFE = 7f;
        private const float CHIMNEY_RATE = 2.5f;   // puffs per second
        private static readonly Vector3 CHIMNEY_DRIFT = new Vector3(0.9f, 1.3f, 0.45f);
        private float[] chimneyCarry;

        /// One puff of stack smoke, `age` seconds along its way (older puffs start higher, larger and fainter).
        private void Puff(Vector3 top, float age)
        {
            float k = age / CHIMNEY_LIFE;
            Vector3 jitter = new Vector3(Next() - 0.5f, 0f, Next() - 0.5f) * 0.3f;
            float grey = 0.78f + 0.08f * Next();
            Emit(ALPHA, top + CHIMNEY_DRIFT * age + jitter, CHIMNEY_DRIFT + jitter, (CHIMNEY_LIFE - age) * (0.85f + 0.3f * Next()),
                Mathf.Lerp(0.7f, 4.2f, k), 4.6f, new Color(grey, grey, grey * 0.97f, 0.42f * (1f - k)), new Color(grey, grey, grey, 0f), 0f, 0.05f);
        }

        // ---- scripted effects (SuperweaponFx): the same particles, driven by the caller's clock instead of a match frame.

        /// Steps the particles by `dt` seconds and draws them for `camera`.
        public void Run(Camera camera, float dt)
        {
            if (disposed || camera == null) return;
            Step(Math.Min(Math.Max(dt, 0f), 0.1f));
            layers[ADD].Build(camera.transform.right, camera.transform.up, null);
            layers[ALPHA].Build(camera.transform.right, camera.transform.up, decals);
        }

        /// The death explosion of a unit of `size` world units (fireballs, smoke, debris, sparks, dust ring, shock ring, scorch).
        public void Blast(Vector3 at, float size) { Explode(at, size, false); }

        /// A shell impact: fire, dirt, sparks and a small scorch.
        public void Hit(Vector3 at, float size) { Impact(at, size, true); }

        /// One additive particle (fire, light); `cell` is DISC, CLOUD, STREAK or STAR.
        public void Glow(Vector3 at, Vector3 velocity, float life, float size0, float size1, Color colour0, Color colour1, int cell)
        {
            Emit(ADD, at, velocity, life, size0, size1, colour0, colour1, 0f, 0f, cell);
        }

        /// One alpha-blended puff (smoke, dust).
        public void Smoke(Vector3 at, Vector3 velocity, float life, float size0, float size1, Color colour0, Color colour1, float gravity, float drag)
        {
            Emit(ALPHA, at, velocity, life, size0, size1, colour0, colour1, gravity, drag);
        }

        /// A flat ring of light on the ground that grows from size0 to size1 and fades.
        public void Ring(Vector3 at, float size0, float size1, float life, Color colour) { AddDecal(at, size0, size1, life, colour, ADD); }

        /// A dark mark on the ground that stays for `life` seconds.
        public void Scorch(Vector3 at, float size, float life, Color colour) { AddDecal(at, size, size, life, colour, ALPHA); }

        /// A number in [0, 1) of the effects' own seeded source.
        public float Random01() { return Next(); }

        /// Removes every particle, mark, fire and shot.
        public void Clear()
        {
            if (disposed) return;
            layers[ADD].Clear();
            layers[ALPHA].Clear();
            decals.Clear();
            emitters.Clear();
            shots.Clear();
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            for (int i = 0; i < layers.Length; i++) if (layers[i] != null) layers[i].Dispose();
            WorldViewParts.DestroyIfAlive(softTexture);
        }

        // ---- explosions

        private void Explode(Vector3 at, float size, bool structure)
        {
            float s = Math.Max(0.6f, size) * (structure ? 0.8f : 1f);
            float root = (float)Math.Sqrt(s);
            Vector3 centre = at + Vector3.up * (0.4f * s);
            // The first light.
            Emit(ADD, centre, Vector3.zero, 0.18f, 3.2f * s, 4.5f * s, new Color(1f, 0.95f, 0.8f, 1f), new Color(1f, 0.6f, 0.2f, 0f), 0, 0, DISC);
            Emit(ADD, centre, Vector3.zero, 0.12f, 2.5f * s, 3.4f * s, new Color(1f, 1f, 0.9f, 1f), new Color(1f, 0.7f, 0.3f, 0f), 0, 0, STAR);
            // Fireballs.
            int fire = 10 + (int)(8 * s);
            for (int i = 0; i < fire; i++)
            {
                Vector3 v = RandomDirection(0.35f) * (2.5f + 3.5f * Next()) * root;
                Emit(ADD, centre + RandomInSphere() * 0.3f * s, v, 0.55f + 0.5f * Next(), (0.7f + 0.5f * Next()) * s, (1.4f + 0.8f * Next()) * s,
                    new Color(1f, 0.6f, 0.22f, 0.8f), new Color(0.5f, 0.1f, 0.02f, 0f), -0.5f, 2.5f);
            }
            // Smoke columns.
            int smoke = 8 + (int)(6 * s);
            for (int i = 0; i < smoke; i++)
            {
                Vector3 v = RandomDirection(0.6f) * (0.6f + 1.2f * Next()) * root + Vector3.up * (1.2f + 1.5f * Next());
                float grey = 0.12f + 0.12f * Next();
                Emit(ALPHA, centre, v, 2.8f + 2.5f * Next(), (0.8f + 0.6f * Next()) * s, (3f + 2f * Next()) * s,
                    new Color(grey, grey, grey, 0.75f), new Color(grey * 1.4f, grey * 1.35f, grey * 1.3f, 0f), -0.25f, 0.9f);
            }
            // Debris with gravity.
            int debris = 10 + (int)(6 * s);
            for (int i = 0; i < debris; i++)
            {
                Vector3 v = RandomDirection(0.2f) * (5f + 6f * Next()) * root + Vector3.up * (3f + 5f * Next()) * root;
                float size0 = (0.12f + 0.18f * Next()) * root;
                Emit(ALPHA, centre, v, 1.1f + 0.8f * Next(), size0, size0, new Color(0.06f, 0.05f, 0.04f, 1f), new Color(0.06f, 0.05f, 0.04f, 0.6f), 14f, 0.2f);
            }
            // Sparks.
            for (int i = 0; i < 14; i++)
            {
                Vector3 v = RandomDirection(0.1f) * (7f + 8f * Next()) * root + Vector3.up * 4f;
                Emit(ADD, centre, v, 0.5f + 0.5f * Next(), 0.12f * root, 0.05f, new Color(1f, 0.85f, 0.5f, 1f), new Color(1f, 0.4f, 0.1f, 0f), 12f, 0.5f, STREAK);
            }
            // A ring of dust that rolls out along the ground.
            int dust = 10 + (int)(4 * s);
            for (int i = 0; i < dust; i++)
            {
                double a = (i + Next() * 0.6f) / dust * 2 * Math.PI;
                Vector3 v = new Vector3((float)Math.Cos(a), 0.12f, (float)Math.Sin(a)) * (5f + 3f * Next()) * root;
                Emit(ALPHA, at + Vector3.up * 0.3f, v, 1.6f + 0.8f * Next(), 0.8f * s, (2.6f + Next()) * s,
                    new Color(0.46f, 0.39f, 0.3f, 0.55f), new Color(0.55f, 0.5f, 0.42f, 0f), 0f, 2.6f);
            }
            // A shock ring on the ground and a scorch mark that stays.
            AddDecal(at, 0.5f * s, 4.5f * s, 0.45f, new Color(1f, 0.7f, 0.35f, 0.55f), ADD);
            AddDecal(at, 1.5f * s, 1.7f * s, 40f, new Color(0.03f, 0.025f, 0.02f, 0.8f), ALPHA);
            if (structure)
            {
                emitters.Add(new Emitter { at = centre, size = s, timeLeft = 8f, rate = 14f });
            }
        }

        private void Impact(Vector3 at, float size, bool fire)
        {
            float s = size;
            if (fire)
            {
                for (int i = 0; i < 6; i++)
                {
                    Emit(ADD, at + Vector3.up * 0.2f, RandomDirection(0.3f) * 2.5f * s, 0.35f + 0.25f * Next(), 0.5f * s, 1.1f * s,
                        new Color(1f, 0.75f, 0.35f, 1f), new Color(0.5f, 0.1f, 0.02f, 0f), 0, 2f);
                }
                AddDecal(at, 0.8f * s, 0.9f * s, 20f, new Color(0.04f, 0.03f, 0.02f, 0.6f), ALPHA);
            }
            // Dust and dirt.
            for (int i = 0; i < 6; i++)
            {
                Vector3 v = RandomDirection(0.2f) * 1.5f * s + Vector3.up * (1.5f + 2f * Next()) * s;
                Emit(ALPHA, at, v, 0.9f + 0.6f * Next(), 0.35f * s, 1.3f * s, new Color(0.42f, 0.36f, 0.27f, 0.6f), new Color(0.5f, 0.45f, 0.38f, 0f), 2f, 1.2f);
            }
            for (int i = 0; i < 5; i++)
            {
                Emit(ADD, at + Vector3.up * 0.1f, RandomDirection(0.1f) * 6f * s + Vector3.up * 2f, 0.25f, 0.08f, 0.03f,
                    new Color(1f, 0.85f, 0.5f, 1f), new Color(1f, 0.5f, 0.1f, 0f), 10f, 0f, STREAK);
            }
        }

        // ---- digging

        /// A harvester stands still within DIG_REACH of a deposit that shows: it is digging (the feed has no gather
        /// state, so this is a guess of the view). Dust and rock chips rise between the truck and the deposit's centre.
        private const float DIG_REACH = 1.8f;      // world units; the simulation gathers within 1.5 tiles
        private const float DIG_DUST_RATE = 6f;    // puffs per second per truck
        private const float DIG_CHIP_RATE = 4f;    // bursts of chips per second per truck

        private void Dig(FeedUnits units, FeedResources resources, float dt)
        {
            for (int i = 0; i < units.count; i++)
            {
                if (units.kind[i] != MatchFeed.KIND_VEHICLE_HARVESTER || units.state[i] == Rts.Sim.ConstantsModule.STATE_MOVING) continue;
                Vector3 truck = new Vector3((float)units.x[i], (float)units.y[i], (float)units.z[i]);
                for (int n = 0; n < resources.count; n++)
                {
                    if (!resources.shown[n]) continue;
                    Vector3 node = new Vector3((float)resources.x[n], (float)resources.y[n], (float)resources.z[n]);
                    Vector3 toNode = node - truck;
                    toNode.y = 0f;
                    if (toNode.sqrMagnitude > DIG_REACH * DIG_REACH) continue;
                    Vector3 face = truck + Vector3.ClampMagnitude(toNode, 0.7f) + Vector3.up * 0.15f;
                    if (Next() < DIG_DUST_RATE * dt)
                    {
                        Vector3 v = RandomDirection(0.4f) * 0.4f + Vector3.up * (0.5f + 0.5f * Next());
                        Emit(ALPHA, face + RandomInSphere() * 0.2f, v, 1.4f + 0.8f * Next(), 0.35f, 1.3f + 0.5f * Next(),
                            new Color(0.5f, 0.42f, 0.32f, 0.5f), new Color(0.58f, 0.52f, 0.44f, 0f), -0.1f, 1.4f);
                    }
                    if (Next() < DIG_CHIP_RATE * dt)
                    {
                        for (int c = 0; c < 3; c++)
                        {
                            Vector3 v = RandomDirection(0.2f) * (0.8f + 0.8f * Next()) + Vector3.up * (1.6f + 1.2f * Next());
                            float size = 0.04f + 0.04f * Next();
                            Emit(ALPHA, face, v, 0.6f + 0.3f * Next(), size, size, new Color(0.24f, 0.15f, 0.1f, 1f), new Color(0.24f, 0.15f, 0.1f, 0.7f), 9f, 0.2f);
                        }
                    }
                    break;
                }
            }
        }

        // ---- damaged structures (new): smoke below half health, fire too below a quarter

        public const double SMOKE_BELOW = 0.5, FIRE_BELOW = 0.25;
        private readonly Dictionary<long, float> damageCarry = new Dictionary<long, float>();

        /// A complete structure in view under SMOKE_BELOW of its health smokes from its roof; under FIRE_BELOW it burns.
        private void Damaged(FeedStructures s, float dt)
        {
            // ponytail: the carries of gone structures are dropped all at once, not one by one.
            if (damageCarry.Count > 256) damageCarry.Clear();
            for (int j = 0; j < s.count; j++)
            {
                double health = s.health[j];
                if (!s.current[j] || health == MatchFeed.NO_BAR || health >= SMOKE_BELOW || s.grow[j] < 1) continue;
                bool burning = health < FIRE_BELOW;
                float carry;
                damageCarry.TryGetValue(s.key[j], out carry);
                carry += (burning ? 10f : 5f) * dt;
                float side = (float)s.slabSide[j];
                Vector3 roof = new Vector3((float)s.x[j], (float)s.y[j] + 1.2f + 0.35f * side, (float)s.z[j]);
                for (; carry >= 1f; carry -= 1f)
                {
                    Vector3 p = roof + new Vector3((Next() - 0.5f) * 0.5f * side, 0f, (Next() - 0.5f) * 0.5f * side);
                    float grey = burning ? 0.08f + 0.06f * Next() : 0.22f + 0.1f * Next();
                    Emit(ALPHA, p, new Vector3(0.5f, 1.6f + Next(), 0.25f), 3f + 2f * Next(), 0.6f, 2.6f + 0.15f * side,
                        new Color(grey, grey, grey, burning ? 0.7f : 0.5f), new Color(grey * 1.6f, grey * 1.6f, grey * 1.6f, 0f), -0.1f, 0.4f);
                    if (burning)
                    {
                        Emit(ADD, p - Vector3.up * 0.4f, Vector3.up * (1.2f + Next()), 0.5f + 0.4f * Next(), 0.5f, 1.1f,
                            new Color(1f, 0.62f, 0.22f, 0.9f), new Color(0.6f, 0.12f, 0.02f, 0f), -0.4f, 1f);
                    }
                }
                damageCarry[s.key[j]] = carry;
            }
        }

        // ---- weapons

        private static readonly float[] FIRE_INTERVAL = { 0.35f, 1.7f, 0.22f, 1.9f, 0f };   // by MatchFeed.KIND_*
        private static readonly float[] MUZZLE_HEIGHT = { 0.85f, 1.0f, 0.75f, 0.7f, 0f };
        private static readonly float[] MUZZLE_REACH = { 0.4f, 0.4f, 0.4f, 1.3f, 0f };

        private void Fire(FeedUnits units, FeedStructures structures, float dt)
        {
            seen.Clear();
            for (int i = 0; i < units.count; i++)
            {
                int kind = units.kind[i];
                if (units.state[i] != Rts.Sim.ConstantsModule.STATE_ATTACKING || kind < 0 || kind >= FIRE_INTERVAL.Length || FIRE_INTERVAL[kind] <= 0) continue;
                long key = units.key[i];
                seen.Add(key);
                float left;
                if (!cooldowns.TryGetValue(key, out left)) left = Next() * FIRE_INTERVAL[kind];
                left -= dt;
                if (left > 0)
                {
                    cooldowns[key] = left;
                    continue;
                }
                cooldowns[key] = FIRE_INTERVAL[kind] * (0.8f + 0.4f * Next());
                float aim = (float)units.aimRadians[i];
                Vector3 dir = new Vector3((float)Math.Cos(aim), 0f, (float)Math.Sin(aim));
                Vector3 basePos = new Vector3((float)units.x[i], (float)units.y[i], (float)units.z[i]);
                Vector3 muzzle = basePos + Vector3.up * MUZZLE_HEIGHT[kind] + dir * MUZZLE_REACH[kind];
                Vector3 target;
                bool hasTarget = FindTarget(units, structures, i, basePos, dir, out target);
                if (!hasTarget) target = basePos + dir * 8f;
                Shoot(kind, muzzle, dir, target);
                if (shotSound != null) shotSound(units.typeIndex[i], muzzle);
            }
            // Forget units that stopped attacking.
            if (cooldowns.Count > seen.Count)
            {
                List<long> gone = null;
                foreach (long key in cooldowns.Keys) if (!seen.Contains(key)) (gone ?? (gone = new List<long>())).Add(key);
                if (gone != null) foreach (long key in gone) cooldowns.Remove(key);
            }
        }

        private void Shoot(int kind, Vector3 muzzle, Vector3 dir, Vector3 target)
        {
            bool heavy = kind == MatchFeed.KIND_VEHICLE_TANK;
            bool rocket = kind == MatchFeed.KIND_INFANTRY_ROCKET;
            float flash = heavy ? 1.3f : rocket ? 0.8f : 0.45f;
            Emit(ADD, muzzle, dir * 1.5f, heavy ? 0.12f : 0.07f, flash, flash * 1.4f, new Color(1f, 0.92f, 0.6f, 1f), new Color(1f, 0.5f, 0.15f, 0f), 0, 0, STAR);
            Emit(ADD, muzzle + dir * flash * 0.4f, dir * 2f, heavy ? 0.1f : 0.06f, flash * 1.6f, flash * 2f, new Color(1f, 0.7f, 0.3f, 0.7f), new Color(1f, 0.4f, 0.1f, 0f), 0, 0, DISC);
            Emit(ALPHA, muzzle, dir * 1.2f + Vector3.up * 0.6f, heavy ? 1.6f : 0.8f, flash * 0.5f, flash * 2.2f,
                new Color(0.55f, 0.53f, 0.5f, heavy ? 0.55f : 0.3f), new Color(0.6f, 0.58f, 0.55f, 0f), -0.2f, 1.5f);
            float speed = heavy ? 55f : rocket ? 22f : 70f;
            shots.Add(new Shot
            {
                at = muzzle,
                target = target + Vector3.up * 0.5f,
                speed = speed,
                kind = heavy ? 2 : rocket ? 1 : 0,
            });
        }

        /// The nearest entity of another owner within a cone around the aim.
        private static bool FindTarget(FeedUnits units, FeedStructures structures, int shooter, Vector3 from, Vector3 dir, out Vector3 target)
        {
            target = Vector3.zero;
            float best = float.MaxValue;
            int owner = units.owner[shooter];
            for (int j = 0; j < units.count; j++)
            {
                if (units.owner[j] == owner) continue;
                Consider(from, dir, new Vector3((float)units.x[j], (float)units.y[j], (float)units.z[j]), ref best, ref target);
            }
            if (structures != null)
            {
                for (int j = 0; j < structures.count; j++)
                {
                    if (structures.owner[j] == owner || !structures.current[j]) continue;
                    Consider(from, dir, new Vector3((float)structures.x[j], (float)structures.y[j], (float)structures.z[j]), ref best, ref target);
                }
            }
            return best < float.MaxValue;
        }

        private static void Consider(Vector3 from, Vector3 dir, Vector3 at, ref float best, ref Vector3 target)
        {
            Vector3 d = at - from;
            d.y = 0;
            float distance = d.magnitude;
            if (distance < 0.01f || distance > 20f) return;
            if (Vector3.Dot(d / distance, dir) < 0.9f) return;
            if (distance < best)
            {
                best = distance;
                target = at;
            }
        }

        // ---- simulation

        private void Step(float dt)
        {
            for (int i = shots.Count - 1; i >= 0; i--)
            {
                Shot shot = shots[i];
                Vector3 to = shot.target - shot.at;
                float distance = to.magnitude;
                float move = shot.speed * dt;
                if (move >= distance)
                {
                    Vector3 hit = new Vector3(shot.target.x, (float)ground.HeightAt(shot.target.x, shot.target.z), shot.target.z);
                    Impact(hit, shot.kind == 0 ? 0.35f : shot.kind == 1 ? 0.8f : 1f, shot.kind != 0);
                    if (impactSound != null) impactSound(shot.kind, hit);
                    shots.RemoveAt(i);
                    continue;
                }
                Vector3 step = to / distance * move;
                // A trail of light, and smoke behind a rocket.
                Emit(ADD, shot.at, to / distance * shot.speed, 0.04f, shot.kind == 0 ? 0.14f : 0.3f, 0.1f, new Color(1f, 0.88f, 0.55f, 1f), new Color(1f, 0.55f, 0.15f, 0.4f), 0, 0, STREAK);
                if (shot.kind != 0) Emit(ADD, shot.at, Vector3.zero, 0.08f, 0.5f, 0.2f, new Color(1f, 0.75f, 0.35f, 0.8f), new Color(1f, 0.4f, 0.1f, 0f), 0, 0, DISC);
                if (shot.kind == 1)
                {
                    Emit(ALPHA, shot.at, Vector3.up * 0.3f, 1.2f, 0.25f, 0.9f, new Color(0.7f, 0.7f, 0.68f, 0.5f), new Color(0.75f, 0.75f, 0.72f, 0f), -0.1f, 1f);
                }
                shot.at += step;
                shots[i] = shot;
            }
            for (int i = emitters.Count - 1; i >= 0; i--)
            {
                Emitter e = emitters[i];
                e.timeLeft -= dt;
                e.carry += e.rate * dt * Math.Max(0.2f, e.timeLeft / 8f);
                while (e.carry >= 1f)
                {
                    e.carry -= 1f;
                    Vector3 p = e.at + new Vector3((Next() - 0.5f) * e.size, 0, (Next() - 0.5f) * e.size);
                    Emit(ADD, p, Vector3.up * (1.5f + Next()), 0.6f + 0.4f * Next(), 0.4f * e.size, 0.9f * e.size, new Color(1f, 0.65f, 0.25f, 0.9f), new Color(0.6f, 0.1f, 0.02f, 0f), -0.4f, 1f);
                    float grey = 0.1f + 0.08f * Next();
                    Emit(ALPHA, p + Vector3.up * 0.5f, Vector3.up * (1.8f + Next()) + new Vector3(0.6f, 0, 0.3f), 3.5f + 2f * Next(), 0.5f * e.size, 2.6f * e.size,
                        new Color(grey, grey, grey, 0.6f), new Color(grey * 1.5f, grey * 1.5f, grey * 1.5f, 0f), -0.15f, 0.4f);
                }
                if (e.timeLeft <= 0) emitters.RemoveAt(i);
                else emitters[i] = e;
            }
            for (int i = decals.Count - 1; i >= 0; i--)
            {
                Decal d = decals[i];
                d.age += dt;
                if (d.age >= d.life) decals.RemoveAt(i);
                else decals[i] = d;
            }
            layers[ADD].Step(dt);
            layers[ALPHA].Step(dt);
        }

        /// True: no particle and no decal is added (SuperweaponViews winds an animation on to the game time without
        /// flooding the pools with the smoke of the part it skips).
        public bool muted;

        private void Emit(int layer, Vector3 at, Vector3 velocity, float life, float size0, float size1, Color colour0, Color colour1, float gravity, float drag, int frame = CLOUD)
        {
            if (muted) return;
            layers[layer].Add(at, velocity, life, size0, size1, colour0, colour1, gravity, drag, Next() * 6.283f, (Next() - 0.5f) * 3f, frame);
        }

        private void AddDecal(Vector3 at, float size0, float size1, float life, Color colour, int layer)
        {
            if (muted) return;
            if (layer == ADD)
            {
                // A ring of light: a flat quad in the additive mesh, drawn as a particle that lies on the ground.
                layers[ADD].AddFlat(at + Vector3.up * 0.15f, life, size0, size1, colour, new Color(colour.r, colour.g, colour.b, 0f));
                return;
            }
            if (decals.Count >= MAX_DECALS) decals.RemoveAt(0);
            decals.Add(new Decal { at = at + Vector3.up * 0.06f, size = size1, life = life, colour = colour, angle = Next() * 6.283f });
        }

        private float Next()
        {
            return (float)random.NextDouble();
        }

        private Vector3 RandomInSphere()
        {
            return new Vector3(Next() - 0.5f, Next() - 0.5f, Next() - 0.5f) * 2f;
        }

        /// A random direction with an upward bias: lift 0 = any direction above the horizon, 1 = straight up.
        private Vector3 RandomDirection(float lift)
        {
            double a = Next() * 2 * Math.PI;
            float up = lift + (1 - lift) * Next();
            float flat = (float)Math.Sqrt(Math.Max(0, 1 - up * up));
            return new Vector3(flat * (float)Math.Cos(a), up, flat * (float)Math.Sin(a));
        }

        /// The 2 x 2 atlas, `cell` pixels per cell: DISC, CLOUD (bottom row), STREAK, STAR (top row). White with alpha;
        /// the cloud's colour also carries soft inner shading.
        private static Texture2D MakeAtlas(int cell)
        {
            int size = cell * 2;
            Texture2D texture = new Texture2D(size, size, TextureFormat.RGBA32, true, false);
            Color32[] pixels = new Color32[size * size];
            float[] noise = GroundDetail.Noise(cell, 5);
            float half = (cell - 1) / 2f;
            for (int frame = 0; frame < 4; frame++)
            {
                int ox = (frame % 2) * cell, oy = (frame / 2) * cell;
                for (int y = 0; y < cell; y++)
                {
                    for (int x = 0; x < cell; x++)
                    {
                        float dx = (x - half) / half, dy = (y - half) / half;
                        float r = (float)Math.Sqrt(dx * dx + dy * dy);
                        float disc = Smooth(1f - r);
                        float a, shade = 1f;
                        if (frame == DISC) a = disc;
                        else if (frame == CLOUD)
                        {
                            float n = noise[y * cell + x];
                            a = Clamp01((1f - r) * 1.8f - 0.9f + n * 1.1f) * Smooth(Clamp01((1f - r) * 4f));
                            shade = 0.7f + 0.6f * (n - 0.5f) + 0.15f * (dy * 0.5f + 0.5f);
                        }
                        else if (frame == STREAK) a = Smooth(1f - Math.Abs(dx)) * (float)Math.Pow(Smooth(1f - Math.Abs(dy)), 3);
                        else
                        {
                            float rays = Math.Max(Clamp01(1f - Math.Abs(dy) * 7f) * (1f - Math.Abs(dx)), Clamp01(1f - Math.Abs(dx) * 7f) * (1f - Math.Abs(dy)));
                            a = Math.Max(disc * disc, rays);
                        }
                        byte v = (byte)(Clamp01(shade) * 255);
                        pixels[(oy + y) * size + ox + x] = new Color32(v, v, v, (byte)(Clamp01(a) * 255));
                    }
                }
            }
            texture.SetPixelData(pixels, 0, 0);
            texture.wrapMode = TextureWrapMode.Clamp;
            texture.Apply(true, true);
            return texture;
        }

        private static float Clamp01(float v) { return v < 0f ? 0f : v > 1f ? 1f : v; }
        private static float Smooth(float t) { t = Clamp01(t); return t * t * (3f - 2f * t); }

        private struct Decal
        {
            public Vector3 at;
            public float size, life, age, angle;
            public Color colour;
        }

        private struct Emitter
        {
            public Vector3 at;
            public float size, timeLeft, rate, carry;
        }

        private struct Shot
        {
            public Vector3 at, target;
            public float speed;
            public int kind; // 0 bullet, 1 rocket, 2 shell
        }

        /// One dynamic mesh of camera-facing (or flat) quads.
        private sealed class Layer
        {
            private readonly GameObject gameObject;
            private readonly Mesh mesh;
            private readonly Material material;
            private readonly Vector3[] vertices = new Vector3[4 * (MAX_PARTICLES + MAX_DECALS)];
            private readonly Color32[] colours = new Color32[4 * (MAX_PARTICLES + MAX_DECALS)];
            private readonly Vector2[] uvs = new Vector2[4 * (MAX_PARTICLES + MAX_DECALS)];
            private readonly int[] indices = new int[6 * (MAX_PARTICLES + MAX_DECALS)];

            private readonly Vector3[] pos = new Vector3[MAX_PARTICLES];
            private readonly Vector3[] vel = new Vector3[MAX_PARTICLES];
            private readonly float[] age = new float[MAX_PARTICLES];
            private readonly float[] life = new float[MAX_PARTICLES];
            private readonly float[] size0 = new float[MAX_PARTICLES];
            private readonly float[] size1 = new float[MAX_PARTICLES];
            private readonly Color[] colour0 = new Color[MAX_PARTICLES];
            private readonly Color[] colour1 = new Color[MAX_PARTICLES];
            private readonly float[] gravity = new float[MAX_PARTICLES];
            private readonly float[] drag = new float[MAX_PARTICLES];
            private readonly float[] angle = new float[MAX_PARTICLES];
            private readonly float[] spin = new float[MAX_PARTICLES];
            private readonly bool[] flat = new bool[MAX_PARTICLES];
            private readonly int[] frame = new int[MAX_PARTICLES];
            private int count;
            private int lastQuads;

            public Layer(Transform parent, string name, Material material, Texture texture)
            {
                this.material = material;
                material.mainTexture = texture;
                mesh = new Mesh();
                mesh.MarkDynamic();
                for (int q = 0; q < MAX_PARTICLES + MAX_DECALS; q++)
                {
                    int v = 4 * q;
                    uvs[v] = new Vector2(0, 0);
                    uvs[v + 1] = new Vector2(1, 0);
                    uvs[v + 2] = new Vector2(1, 1);
                    uvs[v + 3] = new Vector2(0, 1);
                    int i = 6 * q;
                    indices[i] = v;
                    indices[i + 1] = v + 2;
                    indices[i + 2] = v + 1;
                    indices[i + 3] = v;
                    indices[i + 4] = v + 3;
                    indices[i + 5] = v + 2;
                }
                mesh.vertices = vertices;
                mesh.uv = uvs;
                mesh.colors32 = colours;
                mesh.triangles = indices;
                // The effects can be anywhere on the map: a large box, so that the mesh is never culled.
                mesh.bounds = new Bounds(new Vector3(0, 0, 0), new Vector3(4000, 400, 4000));
                gameObject = WorldViewParts.MakeMeshObject(parent, name, mesh, material, false);
            }

            public void Add(Vector3 at, Vector3 velocity, float lifeSeconds, float s0, float s1, Color c0, Color c1, float g, float d, float a, float w, int cell)
            {
                if (count >= MAX_PARTICLES) return;
                int i = count++;
                pos[i] = at;
                vel[i] = velocity;
                age[i] = 0;
                life[i] = Math.Max(0.01f, lifeSeconds);
                size0[i] = s0;
                size1[i] = s1;
                colour0[i] = c0;
                colour1[i] = c1;
                gravity[i] = g;
                drag[i] = d;
                angle[i] = a;
                spin[i] = w;
                flat[i] = false;
                frame[i] = cell;
            }

            public void AddFlat(Vector3 at, float lifeSeconds, float s0, float s1, Color c0, Color c1)
            {
                if (count >= MAX_PARTICLES) return;
                Add(at, Vector3.zero, lifeSeconds, s0, s1, c0, c1, 0, 0, 0, 0, DISC);
                flat[count - 1] = true;
            }

            public void Clear() { count = 0; }

            public void Step(float dt)
            {
                for (int i = count - 1; i >= 0; i--)
                {
                    age[i] += dt;
                    if (age[i] >= life[i])
                    {
                        // The last particle takes the free place.
                        int last = --count;
                        if (i != last) Move(last, i);
                        continue;
                    }
                    vel[i].y -= gravity[i] * dt;
                    vel[i] *= Math.Max(0f, 1f - drag[i] * dt);
                    pos[i] += vel[i] * dt;
                    angle[i] += spin[i] * dt;
                }
            }

            private void Move(int from, int to)
            {
                pos[to] = pos[from]; vel[to] = vel[from]; age[to] = age[from]; life[to] = life[from];
                size0[to] = size0[from]; size1[to] = size1[from]; colour0[to] = colour0[from]; colour1[to] = colour1[from];
                gravity[to] = gravity[from]; drag[to] = drag[from]; angle[to] = angle[from]; spin[to] = spin[from]; flat[to] = flat[from];
                frame[to] = frame[from];
            }

            public void Build(Vector3 right, Vector3 up, List<Decal> decalList)
            {
                int q = 0;
                if (decalList != null)
                {
                    for (int d = 0; d < decalList.Count && q < MAX_DECALS; d++, q++)
                    {
                        Decal decal = decalList[d];
                        float fade = Math.Min(1f, (decal.life - decal.age) / 3f);
                        Color c = decal.colour;
                        c.a *= fade;
                        float ca = (float)Math.Cos(decal.angle), sa = (float)Math.Sin(decal.angle);
                        Vector3 rx = new Vector3(ca, 0, sa) * (decal.size / 2f);
                        Vector3 rz = new Vector3(-sa, 0, ca) * (decal.size / 2f);
                        Quad(q, decal.at, rx, rz, c, CLOUD);
                    }
                }
                for (int i = 0; i < count; i++, q++)
                {
                    float t = age[i] / life[i];
                    float size = size0[i] + (size1[i] - size0[i]) * t;
                    Color c = Color.Lerp(colour0[i], colour1[i], t);
                    float ca = (float)Math.Cos(angle[i]) * size / 2f, sa = (float)Math.Sin(angle[i]) * size / 2f;
                    if (flat[i])
                    {
                        Quad(q, pos[i], new Vector3(size / 2f, 0, 0), new Vector3(0, 0, size / 2f), c, frame[i]);
                        continue;
                    }
                    if (frame[i] == STREAK)
                    {
                        // Along the motion on screen: as long as the path of STRETCH_SECONDS, as thin as the size.
                        float vx = Vector3.Dot(vel[i], right), vy = Vector3.Dot(vel[i], up);
                        float speed = (float)Math.Sqrt(vx * vx + vy * vy);
                        if (speed > 0.01f)
                        {
                            Vector3 along = (right * vx + up * vy) / speed;
                            Vector3 across = (up * vx - right * vy) / speed;
                            Quad(q, pos[i], along * (size / 2f + speed * STRETCH_SECONDS), across * (size * 0.35f), c, STREAK);
                            continue;
                        }
                    }
                    Quad(q, pos[i], right * ca + up * sa, up * ca - right * sa, c, frame[i]);
                }
                // Collapse the quads that the last frame used and this one does not.
                for (int k = q; k < lastQuads; k++)
                {
                    int v = 4 * k;
                    vertices[v] = vertices[v + 1] = vertices[v + 2] = vertices[v + 3] = Vector3.zero;
                }
                lastQuads = q;
                mesh.vertices = vertices;
                mesh.colors32 = colours;
                mesh.uv = uvs;
            }

            private void Quad(int q, Vector3 centre, Vector3 axisX, Vector3 axisY, Color c, int cell)
            {
                float u0 = (cell % 2) * 0.5f + 0.004f, v0 = (cell / 2) * 0.5f + 0.004f, u1 = u0 + 0.492f, v1 = v0 + 0.492f;
                int w = 4 * q;
                uvs[w] = new Vector2(u0, v0);
                uvs[w + 1] = new Vector2(u1, v0);
                uvs[w + 2] = new Vector2(u1, v1);
                uvs[w + 3] = new Vector2(u0, v1);
                int v = 4 * q;
                vertices[v] = centre - axisX - axisY;
                vertices[v + 1] = centre + axisX - axisY;
                vertices[v + 2] = centre + axisX + axisY;
                vertices[v + 3] = centre - axisX + axisY;
                Color32 c32 = c;
                colours[v] = colours[v + 1] = colours[v + 2] = colours[v + 3] = c32;
            }

            public void Dispose()
            {
                WorldViewParts.DestroyIfAlive(gameObject);
                WorldViewParts.DestroyIfAlive(mesh);
                WorldViewParts.DestroyIfAlive(material);
            }
        }
    }
}
