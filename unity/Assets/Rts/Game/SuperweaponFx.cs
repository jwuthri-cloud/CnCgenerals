// The launch and strike animations of the four superweapons (docs/design/milestone-1.md, section 3.6). Visual only:
// nothing here reaches the simulation. In a match, SuperweaponViews starts one for each use the simulation starts
// (slice 10); the preview (SuperweaponPreview) plays them on their own.
//
// One SuperweaponFx plays one use of one superweapon. It is driven by two things only: the time since the order
// (Advance) and the node names of the Codex models (docs/art/codex-<model>/codex/NOTES.md). So slice 10 can start the
// same animation from the simulation: make one with the building's view, the target point, the ground and the match's
// FxView, and advance it with the frame time. The node poses are functions of the time; the particles are emitted per
// step into the shared FxView. The point picks (impact points) come from a seeded source.
//
// Timings, seconds after the order. The 3 s warning marker ends when the effect starts (section 3.6):
// - Glide Strike Silo: hatches open 0.3-1.7, missile rises 1.6-3.0, launch 3.0, out of view by about 6; marker 6-9;
//   the glide body dives in 8.5-9.0; impact at 9.0 (2.5 tile radius).
// - Swarm Launcher: hatches lift 0.2-1.0; 24 munitions in 4 volleys of 6 at 1.0, 1.6, 2.2, 2.8; marker 3-6; they
//   loiter over the target, then dive one by one: impacts at 6.0 + 0.5 i (i = 0..23), so 24 over 12 s, each at a
//   seeded point within 8 tiles.
// - Siege Cannon: turret turns 0.3-2.3, barrel rises 1.3-2.8; shots at 3.8, 7.8 and 11.8 (4 s apart); marker 3-6;
//   each shell flies 2.2 s and lands at 6, 10 and 14 at a seeded point within 3 tiles.
// - Reserve Depot: marker on the own structure 0-3; nets roll up 0.4-2.2; engines smoke from 1.2; six vehicles drive
//   out from 2.0, one every 1.1 s, and park around the structure by about 13; the two Launcher Crews walk, by about 17.
using System;
using System.Collections.Generic;
using Rts.Play;
using UnityEngine;

namespace Rts.Game
{
    public enum SuperweaponKind { GlideStrike = 0, Swarm = 1, SiegeCannon = 2, ReserveDepot = 3 }

    public sealed class SuperweaponFx : IDisposable
    {
        public const float WARNING_SECONDS = 3f;
        /// Seconds from the order to the end of each animation (the smoke is still drifting then).
        public static readonly float[] DURATIONS = { 15f, 19.5f, 18f, 19f };
        /// The radius of the warning marker of each kind, tiles.
        public static readonly float[] MARKER_RADII = { 2.5f, 8f, 3f, 2f };
        /// When the marker shows, seconds after the order.
        public static readonly float[] MARKER_STARTS = { 6f, 3f, 3f, 0f };

        // Glide Strike Silo
        private const float GS_LAUNCH = 3f;
        private const float GS_IMPACT = 9f;
        private const float GS_DIVE = 0.5f;
        // Swarm Launcher
        private const int SW_COUNT = 24;
        private const float SW_FIRST_HIT = 6f;
        private const float SW_HIT_GAP = 0.5f;
        private const float SW_DIVE = 0.8f;
        private const float SW_SPREAD = 8f;
        // Siege Cannon
        private static readonly float[] SC_SHOTS = { 3.8f, 7.8f, 11.8f };
        private const float SC_FLIGHT = 2.2f;
        private const float SC_SPREAD = 3f;
        private const float SC_ELEVATION = 12f;
        // Reserve Depot
        private const float RD_FIRST_OUT = 2f;
        private const float RD_OUT_GAP = 1.1f;
        private const float RD_SPEED = 4.5f;

        private static readonly Color MARKER = new Color(0.93f, 0.3f, 0.16f, 1f);
        private static readonly Color DUST = new Color(0.5f, 0.43f, 0.33f, 0.55f);
        private static readonly Color DUST_END = new Color(0.56f, 0.5f, 0.42f, 0f);
        private static readonly Color FIRE = new Color(1f, 0.78f, 0.42f, 1f);
        private static readonly Color FIRE_END = new Color(1f, 0.35f, 0.08f, 0f);

        public readonly SuperweaponKind kind;
        /// Seconds since the order.
        public float time { get; private set; }
        /// The camera shake of this frame, world units: add it to the camera position.
        public Vector3 shake { get; private set; }
        public float duration { get { return DURATIONS[(int)kind]; } }

        private readonly Transform building;
        private readonly Vector3 target;
        private readonly Heightfield ground;
        private readonly FxView fx;
        private readonly System.Random seeded;
        private readonly Transform[] convoy;
        private readonly List<GameObject> made = new List<GameObject>();
        private readonly List<Rest> rests = new List<Rest>();
        private readonly List<Pulse> flashes = new List<Pulse>();
        private readonly List<Pulse> shakes = new List<Pulse>();
        private readonly Light flash;
        private readonly Marker marker;
        private Material projectileMaterial;
        private readonly float[] carry = new float[64];
        private readonly Func<GameObject> projectileModel;
        /// Ground speed of each convoy member, tiles a second (vehicles by default; walking crews are slower).
        private readonly float[] convoySpeeds;

        public SuperweaponFx(SuperweaponKind kind, Transform building, Vector3 target, Heightfield ground, FxView fx, int seed, Transform[] convoy,
            Func<GameObject> projectileModel, float[] convoySpeeds = null)
        {
            if (building == null) throw new ArgumentNullException("building");
            if (ground == null) throw new ArgumentNullException("ground");
            if (fx == null) throw new ArgumentNullException("fx");
            this.kind = kind;
            this.building = building;
            this.target = OnGround(target);
            this.ground = ground;
            this.fx = fx;
            this.convoy = convoy ?? new Transform[0];
            this.projectileModel = projectileModel;
            this.convoySpeeds = convoySpeeds;
            seeded = new System.Random(seed);

            GameObject light = Make("SuperweaponFlash");
            flash = light.AddComponent<Light>();
            flash.type = LightType.Point;
            flash.shadows = LightShadows.None;
            flash.intensity = 0f;
            marker = new Marker(Make("SuperweaponMarker").transform, MARKER_RADII[(int)kind]);

            switch (kind)
            {
                case SuperweaponKind.GlideStrike: SetUpGlide(); break;
                case SuperweaponKind.Swarm: SetUpSwarm(); break;
                case SuperweaponKind.SiegeCannon: SetUpCannon(); break;
                default: SetUpDepot(); break;
            }
        }

        /// Moves the animation on by `dt` seconds. The caller then draws the FxView (FxView.Run).
        public void Advance(float dt)
        {
            dt = Mathf.Clamp(dt, 0f, 0.1f);
            float t0 = time;
            float t1 = time + dt;
            time = t1;
            switch (kind)
            {
                case SuperweaponKind.GlideStrike: Glide(t0, t1, dt); break;
                case SuperweaponKind.Swarm: Swarm(t0, t1, dt); break;
                case SuperweaponKind.SiegeCannon: Cannon(t0, t1, dt); break;
                default: Depot(t0, t1, dt); break;
            }
            float start = MARKER_STARTS[(int)kind];
            marker.Show(target, ground, t1 - start, t1 >= start && t1 < start + WARNING_SECONDS);
            Lights(t1);
        }

        /// Puts every moved node back and destroys what the animation made. Convoy vehicles are hidden.
        public void Dispose()
        {
            foreach (Rest rest in rests) rest.Restore();
            foreach (GameObject thing in made) if (thing != null) UnityEngine.Object.Destroy(thing);
            made.Clear();
            if (projectileMaterial != null) UnityEngine.Object.Destroy(projectileMaterial);
            if (marker.material != null) UnityEngine.Object.Destroy(marker.material);
            foreach (Transform vehicle in convoy) if (vehicle != null) vehicle.gameObject.SetActive(false);
        }

        // ================================================================ Glide Strike Silo

        private Transform hatchL, hatchR, missile;
        private Vector3 missileBase;      // world position of the missile root once it has risen
        private Quaternion missileTurn;
        private float missileRise;        // world units
        private Vector3 glideFrom;
        private Transform glideBody;
        private Vector3 lastTail;

        private void SetUpGlide()
        {
            hatchL = Node("HatchL");
            hatchR = Node("HatchR");
            missile = Node("Missile");
            // Each lid slides 0.8 model units outward along the model's x (NOTES.md: "HatchL by -0.8 along X").
            Keep(hatchL);
            Keep(hatchR);
            Keep(missile);
            missileTurn = missile.rotation;
            // The missile's foot rises to the top of the collar, where the lids sit.
            missileRise = Mathf.Max(0.5f, hatchL.position.y - missile.position.y);
            missileBase = missile.position + Vector3.up * missileRise;
            Vector3 across = Flat(target - building.position).normalized;
            glideFrom = target - across * 22f + Vector3.up * 26f;
            glideBody = Projectile("GlideBody", new Vector3(0.32f, 0.75f, 0.32f));
        }

        private void Glide(float t0, float t1, float dt)
        {
            float open = Smooth((t1 - 0.3f) / 1.4f);
            Slide(hatchL, open);
            Slide(hatchR, open);
            if (t1 > 0.3f && t1 < 1.8f)
            {
                for (int n = Count(0, 18f, dt); n > 0; n--)
                {
                    Vector3 at = Rand() < 0.5f ? hatchL.position : hatchR.position;
                    fx.Smoke(at + Jitter(0.6f), Jitter(0.6f) + Vector3.up * 0.4f, 1.4f, 0.3f, 1.2f, DUST, DUST_END, 0f, 1f);
                }
            }

            // The rise, then the launch: a constant push with a slow turn toward the target.
            float rise = Smooth((t1 - 1.6f) / 1.4f);
            float flight = t1 - GS_LAUNCH;
            Vector3 position = missile.parent.TransformPoint(RestOf(missile).localPosition) + Vector3.up * missileRise * rise;
            Vector3 velocity = Vector3.zero;
            if (flight > 0f)
            {
                Vector3 across = Flat(target - building.position).normalized;
                float tilt = Mathf.Max(0f, flight - 0.8f);
                position = missileBase + Vector3.up * (1.5f * flight + 7f * flight * flight) + across * (0.9f * tilt * tilt);
                velocity = Vector3.up * (1.5f + 14f * flight) + across * (1.8f * tilt);
            }
            missile.position = position;
            missile.rotation = velocity.sqrMagnitude > 0.01f ? Quaternion.FromToRotation(Vector3.up, velocity) * missileTurn : missileTurn;
            missile.gameObject.SetActive(flight < 4.5f);
            if (t1 > 1.6f && t1 < GS_LAUNCH)
            {
                // Venting before the ignition.
                for (int n = Count(1, 10f, dt); n > 0; n--)
                {
                    fx.Smoke(missileBase + Jitter(0.5f), Jitter(0.5f) + Vector3.up * 0.8f, 2f, 0.4f, 1.6f, Grey(0.86f, 0.45f), Grey(0.9f, 0f), -0.05f, 0.8f);
                }
            }
            if (Crossed(t0, t1, GS_LAUNCH))
            {
                Vector3 pad = missileBase;
                fx.Glow(pad + Vector3.up * 0.5f, Vector3.zero, 0.25f, 5f, 7f, new Color(1f, 0.95f, 0.85f, 1f), FIRE_END, FxView.STAR);
                for (int i = 0; i < 36; i++)
                {
                    float a = i / 36f * Mathf.PI * 2f + Rand() * 0.2f;
                    Vector3 out_ = new Vector3(Mathf.Cos(a), 0.05f, Mathf.Sin(a));
                    fx.Smoke(pad + out_ * 0.8f, out_ * (4f + 2.5f * Rand()) + Vector3.up * 0.4f, 4f + 2f * Rand(), 1.2f, 4.5f, Grey(0.85f, 0.7f), Grey(0.9f, 0f), -0.08f, 1.1f);
                }
                Flash(pad, 9f, 18f, 0.5f, new Color(1f, 0.8f, 0.55f));
                Shake(0.12f, 0.6f);
                lastTail = pad;
            }
            if (flight > 0f && flight < 4.5f)
            {
                Vector3 tail = position - (velocity.sqrMagnitude > 0.01f ? velocity.normalized : Vector3.up) * 0.2f;
                // The exhaust: bright at the nozzle, then a thick column of white smoke that stays and spreads.
                for (int n = Count(2, 240f, dt); n > 0; n--)
                {
                    Vector3 at = Vector3.Lerp(lastTail, tail, Rand());
                    fx.Glow(at, -velocity * 0.15f + Jitter(0.8f), 0.12f + 0.08f * Rand(), 1.3f, 0.4f, FIRE, FIRE_END, FxView.DISC);
                }
                for (int n = Count(3, 70f, dt); n > 0; n--)
                {
                    Vector3 at = Vector3.Lerp(lastTail, tail, Rand());
                    float grey = 0.82f + 0.1f * Rand();
                    fx.Smoke(at + Jitter(0.2f), Jitter(0.5f) + Vector3.up * 0.2f, 8f + 4f * Rand(), 0.9f, 4.2f + 2f * Rand(), Grey(grey, 0.62f), Grey(grey, 0f), -0.03f, 0.5f);
                }
                lastTail = tail;
                Exhaust(position, flight);
            }

            // The strike: the glide body comes in steep and fast, with a glowing nose and a white trail.
            float dive = (t1 - (GS_IMPACT - GS_DIVE)) / GS_DIVE;
            glideBody.gameObject.SetActive(dive > 0f && dive < 1f);
            if (dive > 0f && dive < 1f)
            {
                float u0 = Mathf.Clamp01((t0 - (GS_IMPACT - GS_DIVE)) / GS_DIVE);
                Vector3 a = Vector3.Lerp(glideFrom, target, Mathf.Pow(u0, 1.15f));
                Vector3 b = Vector3.Lerp(glideFrom, target, Mathf.Pow(dive, 1.15f));
                Vector3 along = (target - glideFrom).normalized;
                glideBody.position = b;
                glideBody.rotation = Quaternion.LookRotation(along);
                float length = Vector3.Distance(a, b);
                for (float d = 0f; d < length; d += 0.2f)
                {
                    Vector3 at = Vector3.Lerp(a, b, d / length);
                    fx.Glow(at, Vector3.zero, 0.4f, 0.55f, 0.15f, new Color(1f, 0.9f, 0.7f, 1f), new Color(1f, 0.45f, 0.15f, 0f), FxView.DISC);
                    if (Rand() < 0.35f) fx.Smoke(at, Jitter(0.3f), 1.6f, 0.25f, 1.1f, Grey(0.92f, 0.55f), Grey(0.95f, 0f), 0f, 0.8f);
                }
                fx.Glow(b, Vector3.zero, 0.05f, 1.6f, 1.2f, new Color(1f, 0.92f, 0.75f, 1f), new Color(1f, 0.6f, 0.3f, 0.5f), FxView.DISC);
            }
            if (Crossed(t0, t1, GS_IMPACT))
            {
                fx.Glow(target + Vector3.up * 1f, Vector3.zero, 0.14f, 6f, 9f, new Color(1f, 0.97f, 0.88f, 1f), new Color(1f, 0.6f, 0.25f, 0f), FxView.STAR);
                fx.Blast(target, 2.6f);
                // A column of dust and smoke that climbs over the crater.
                for (int i = 0; i < 34; i++)
                {
                    float grey = 0.2f + 0.15f * Rand();
                    fx.Smoke(target + Jitter(1.5f) + Vector3.up * 0.5f, Jitter(1.2f) + Vector3.up * (2.5f + 3f * Rand()), 5f + 2f * Rand(), 1.6f, 5.5f,
                        new Color(grey * 1.3f, grey * 1.15f, grey, 0.8f), new Color(0.5f, 0.45f, 0.38f, 0f), -0.1f, 0.7f);
                }
                fx.Ring(target, 2f, 20f, 0.45f, new Color(1f, 0.85f, 0.6f, 0.8f));
                // The shockwave of dust that races out along the ground.
                for (int i = 0; i < 56; i++)
                {
                    float a = i / 56f * Mathf.PI * 2f + Rand() * 0.1f;
                    Vector3 out_ = new Vector3(Mathf.Cos(a), 0f, Mathf.Sin(a));
                    fx.Smoke(target + out_ * 1.5f + Vector3.up * 0.3f, out_ * (13f + 4f * Rand()) + Vector3.up * 0.6f, 1.8f + 0.6f * Rand(), 1f, 4.5f, DUST, DUST_END, 0f, 2.2f);
                }
                fx.Scorch(target, 5.5f, 60f, new Color(0.03f, 0.025f, 0.02f, 0.85f));
                Flash(target + Vector3.up * 2f, 14f, 30f, 0.45f, new Color(1f, 0.82f, 0.6f));
                Shake(0.7f, 0.45f);
            }
        }

        private void Slide(Transform hatch, float open)
        {
            Vector3 rest = RestOf(hatch).localPosition;
            hatch.localPosition = rest + new Vector3(Mathf.Sign(rest.x) * 0.8f * open, 0f, 0f);
        }

        private Light exhaust;

        private void Exhaust(Vector3 at, float flight)
        {
            if (exhaust == null)
            {
                GameObject light = Make("SuperweaponExhaust");
                exhaust = light.AddComponent<Light>();
                exhaust.type = LightType.Point;
                exhaust.shadows = LightShadows.None;
                exhaust.color = new Color(1f, 0.75f, 0.45f);
                exhaust.range = 14f;
            }
            exhaust.transform.position = at;
            exhaust.intensity = flight < 4f ? 5f : 0f;
        }

        // ================================================================ Swarm Launcher

        private Transform hatches, crane;
        private Transform[] munitions;
        private Vector3[] launchPoints;
        private Vector3[] hitPoints;
        private float[] launchTimes, orbitPhase, orbitRadius, orbitHeight, orbitSpeed;
        private Vector3[] lastPositions;

        private void SetUpSwarm()
        {
            hatches = Node("Hatches");
            crane = Node("Crane");
            Keep(hatches);
            Keep(crane);
            Bounds lid = BoundsOf(hatches);
            // A 6 x 6 field of covers: 24 of the 36 cells, picked by the seed.
            List<int> cells = new List<int>();
            for (int i = 0; i < 36; i++) cells.Add(i);
            for (int i = 35; i > 0; i--)
            {
                int j = seeded.Next(i + 1);
                int swap = cells[i]; cells[i] = cells[j]; cells[j] = swap;
            }
            munitions = new Transform[SW_COUNT];
            launchPoints = new Vector3[SW_COUNT];
            hitPoints = new Vector3[SW_COUNT];
            launchTimes = new float[SW_COUNT];
            orbitPhase = new float[SW_COUNT];
            orbitRadius = new float[SW_COUNT];
            orbitHeight = new float[SW_COUNT];
            orbitSpeed = new float[SW_COUNT];
            lastPositions = new Vector3[SW_COUNT];
            for (int i = 0; i < SW_COUNT; i++)
            {
                int cell = cells[i];
                launchPoints[i] = new Vector3(Mathf.Lerp(lid.min.x, lid.max.x, (cell % 6 + 0.5f) / 6f), lid.max.y, Mathf.Lerp(lid.min.z, lid.max.z, (cell / 6 + 0.5f) / 6f));
                launchTimes[i] = 1f + 0.6f * (i / 6) + 0.07f * (i % 6);
                orbitPhase[i] = (float)seeded.NextDouble() * Mathf.PI * 2f;
                orbitRadius[i] = 3f + 4f * (float)seeded.NextDouble();
                orbitSpeed[i] = (0.4f + 0.35f * (float)seeded.NextDouble()) * (i % 4 == 3 ? -1f : 1f);
                orbitHeight[i] = 5f + 2.5f * (float)seeded.NextDouble();
                float r = SW_SPREAD * Mathf.Sqrt((float)seeded.NextDouble());
                float a = (float)seeded.NextDouble() * Mathf.PI * 2f;
                hitPoints[i] = OnGround(target + new Vector3(Mathf.Cos(a) * r, 0f, Mathf.Sin(a) * r));
                munitions[i] = Projectile("Munition" + i, new Vector3(0.14f, 0.32f, 0.14f));
            }
        }

        /// Where munition i is at time t (it is hidden before its launch and after its hit).
        private Vector3 MunitionAt(int i, float t)
        {
            float tau = t - launchTimes[i];
            Vector3 up = launchPoints[i] + Vector3.up * (4f * EaseOut(Mathf.Clamp01(tau / 0.6f)) + 2.5f * Mathf.Max(0f, tau - 0.6f));
            // A loose swarm: each circles at its own speed (a few the other way), its circle breathing in and out.
            float angle = orbitPhase[i] + orbitSpeed[i] * t;
            float radius = orbitRadius[i] + 1.2f * Mathf.Sin(0.7f * t + 2f * orbitPhase[i]);
            Vector3 orbit = target + new Vector3(Mathf.Cos(angle) * radius, orbitHeight[i] + 0.5f * Mathf.Sin(2.3f * t + orbitPhase[i]), Mathf.Sin(angle) * radius);
            Vector3 cruise = Vector3.Lerp(up, orbit, Smooth((tau - 0.6f) / 2.8f));
            float diveStart = HitTime(i) - SW_DIVE;
            if (t < diveStart) return cruise;
            Vector3 from = MunitionAt(i, diveStart - 0.0001f);
            float u = Mathf.Clamp01((t - diveStart) / SW_DIVE);
            // The dive: it pitches over (a curve through a point above the hit) and speeds up.
            Vector3 over = hitPoints[i] + Vector3.up * (0.6f * (from.y - hitPoints[i].y)) + (from - hitPoints[i]) * 0.15f;
            float k = u * u;
            return (1f - k) * (1f - k) * from + 2f * (1f - k) * k * over + k * k * hitPoints[i];
        }

        private static float HitTime(int i) { return SW_FIRST_HIT + SW_HIT_GAP * i; }

        private void Swarm(float t0, float t1, float dt)
        {
            Offset(hatches, Vector3.up * 0.28f * Smooth((t1 - 0.2f) / 0.8f));
            float travel = Smooth((t1 - 0.1f) / 0.9f) - Smooth((t1 - 17f) / 1.5f);
            Offset(crane, new Vector3(0f, 0f, -0.55f * travel));
            for (int i = 0; i < SW_COUNT; i++)
            {
                float hit = HitTime(i);
                bool flying = t1 >= launchTimes[i] && t1 < hit;
                munitions[i].gameObject.SetActive(flying);
                if (Crossed(t0, t1, launchTimes[i]))
                {
                    // The pop: a small flash and a puff from the open cover.
                    fx.Glow(launchPoints[i] + Vector3.up * 0.3f, Vector3.zero, 0.1f, 0.9f, 1.4f, FIRE, FIRE_END, FxView.STAR);
                    for (int k = 0; k < 5; k++)
                    {
                        fx.Smoke(launchPoints[i] + Jitter(0.2f), Jitter(0.8f) + Vector3.up * 1.2f, 1.6f + Rand(), 0.4f, 1.6f, Grey(0.8f, 0.6f), Grey(0.85f, 0f), -0.05f, 1.2f);
                    }
                    lastPositions[i] = launchPoints[i];
                }
                if (flying)
                {
                    Vector3 at = MunitionAt(i, t1);
                    Vector3 step = at - lastPositions[i];
                    munitions[i].position = at;
                    if (step.sqrMagnitude > 1e-6f) munitions[i].rotation = Quaternion.LookRotation(step);
                    Transform propeller = Find(munitions[i], "Propeller");
                    if (propeller != null) propeller.localRotation = Quaternion.Euler(0f, 0f, t1 * 2400f);
                    fx.Glow(at - step.normalized * 0.15f, Vector3.zero, 0.07f, 0.4f, 0.15f, FIRE, FIRE_END, FxView.DISC);
                    if (Rand() < 14f * dt) fx.Smoke(at, Jitter(0.15f), 1.3f, 0.12f, 0.6f, Grey(0.78f, 0.35f), Grey(0.82f, 0f), -0.02f, 0.6f);
                    lastPositions[i] = at;
                }
                if (Crossed(t0, t1, hit))
                {
                    fx.Blast(hitPoints[i], 0.8f);
                    fx.Hit(hitPoints[i], 1f);
                    Flash(hitPoints[i] + Vector3.up, 4f, 10f, 0.2f, new Color(1f, 0.75f, 0.45f));
                    Shake(0.06f, 0.2f);
                }
            }
        }

        // ================================================================ Siege Cannon

        private Transform turret, gun, hoist, chimney;
        private Vector3 muzzleLocal, barrelLocal;
        private float yawToTarget, pitchSign;
        private Vector3[] shellFrom = new Vector3[3];
        private Vector3[] shellTo = new Vector3[3];
        private Transform shell;

        private void SetUpCannon()
        {
            turret = Node("Turret");
            gun = Node("Gun");
            hoist = Node("Hoist");
            chimney = Node("Smoke");
            Keep(turret);
            Keep(gun);
            Keep(hoist);
            // The barrel runs along the gun's local z: the muzzle is the far end of the gun's box on that axis.
            Bounds local = LocalBounds(gun);
            float far = Mathf.Abs(local.max.z) > Mathf.Abs(local.min.z) ? local.max.z : local.min.z;
            muzzleLocal = new Vector3(local.center.x, local.center.y, far);
            barrelLocal = new Vector3(0f, 0f, Mathf.Sign(far));
            Vector3 muzzle = gun.TransformPoint(muzzleLocal);
            yawToTarget = Vector3.SignedAngle(Flat(muzzle - turret.position), Flat(target - turret.position), Vector3.up);
            // Which turn about the gun's local x raises the muzzle.
            Quaternion rest = gun.localRotation;
            gun.localRotation = rest * Quaternion.Euler(5f, 0f, 0f);
            float raised = gun.TransformPoint(muzzleLocal).y;
            gun.localRotation = rest;
            pitchSign = raised > muzzle.y ? 1f : -1f;
            for (int k = 0; k < 3; k++)
            {
                float r = SC_SPREAD * Mathf.Sqrt((float)seeded.NextDouble());
                float a = (float)seeded.NextDouble() * Mathf.PI * 2f;
                shellTo[k] = OnGround(target + new Vector3(Mathf.Cos(a) * r, 0f, Mathf.Sin(a) * r));
            }
            shell = Projectile("Shell", new Vector3(0.2f, 0.4f, 0.2f));
        }

        private void Cannon(float t0, float t1, float dt)
        {
            turret.rotation = Quaternion.AngleAxis(yawToTarget * Smooth((t1 - 0.3f) / 2f), Vector3.up) * RestOf(turret).rotation;
            float recoil = 0f;
            float lift = 0f;
            for (int k = 0; k < 3; k++)
            {
                float tau = t1 - SC_SHOTS[k];
                if (tau >= 0f) recoil = Mathf.Max(recoil, tau < 0.05f ? tau / 0.05f : Mathf.Exp(-(tau - 0.05f) / 0.3f));
                lift = Mathf.Max(lift, Mathf.Sin(Mathf.PI * Mathf.Clamp01((tau - 0.6f) / 2.2f)));
            }
            Rest gunRest = RestOf(gun);
            gun.localRotation = gunRest.localRotation * Quaternion.Euler(pitchSign * SC_ELEVATION * Smooth((t1 - 1.3f) / 1.5f), 0f, 0f);
            gun.localPosition = gunRest.localPosition + gun.localRotation * (-barrelLocal * 0.45f * recoil);
            Offset(hoist, Vector3.up * 0.45f * lift);

            // Diesel smoke from the generator stack, all the time.
            if (chimney != null)
            {
                for (int n = Count(0, 5f, dt); n > 0; n--)
                {
                    float grey = 0.22f + 0.08f * Rand();
                    fx.Smoke(chimney.position, new Vector3(0.5f, 1.3f, 0.3f) + Jitter(0.3f), 4.5f, 0.35f, 2.4f, Grey(grey, 0.55f), Grey(grey * 1.4f, 0f), -0.05f, 0.3f);
                }
            }

            Vector3 muzzle = gun.TransformPoint(muzzleLocal);
            Vector3 barrel = gun.TransformDirection(barrelLocal).normalized;
            for (int k = 0; k < 3; k++)
            {
                if (Crossed(t0, t1, SC_SHOTS[k]))
                {
                    shellFrom[k] = muzzle;
                    MuzzleBlast(muzzle, barrel);
                }
                float u = (t1 - SC_SHOTS[k]) / SC_FLIGHT;
                if (u > 0f && u < 1f)
                {
                    float u0 = Mathf.Max(0f, (t0 - SC_SHOTS[k]) / SC_FLIGHT);
                    Vector3 a = ShellAt(k, u0);
                    Vector3 b = ShellAt(k, u);
                    shell.position = b;
                    if ((b - a).sqrMagnitude > 1e-6f) shell.rotation = Quaternion.LookRotation(b - a);
                    fx.Glow(b, Vector3.zero, 0.08f, 0.7f, 0.3f, FIRE, FIRE_END, FxView.DISC);
                    float length = Vector3.Distance(a, b);
                    for (float d = 0f; d < length; d += 0.5f)
                    {
                        if (Rand() < 0.5f) fx.Smoke(Vector3.Lerp(a, b, d / length), Jitter(0.2f), 1.4f, 0.2f, 0.8f, Grey(0.75f, 0.35f), Grey(0.8f, 0f), 0f, 0.6f);
                    }
                }
                if (Crossed(t0, t1, SC_SHOTS[k] + SC_FLIGHT))
                {
                    Vector3 at = shellTo[k];
                    fx.Glow(at + Vector3.up, Vector3.zero, 0.12f, 4f, 6f, new Color(1f, 0.95f, 0.82f, 1f), FIRE_END, FxView.STAR);
                    fx.Blast(at, 2.2f);
                    // A fountain of dirt thrown up out of the crater.
                    for (int i = 0; i < 22; i++)
                    {
                        fx.Smoke(at + Jitter(0.6f), Jitter(2.5f) + Vector3.up * (6f + 4f * Rand()), 2f + Rand(), 0.8f, 2.8f,
                            new Color(0.33f, 0.27f, 0.2f, 0.85f), new Color(0.5f, 0.44f, 0.36f, 0f), 6f, 0.6f);
                    }
                    fx.Ring(at, 1.5f, 13f, 0.4f, new Color(1f, 0.8f, 0.55f, 0.7f));
                    fx.Scorch(at, 4.5f, 60f, new Color(0.03f, 0.025f, 0.02f, 0.8f));
                    Flash(at + Vector3.up * 2f, 10f, 22f, 0.35f, new Color(1f, 0.78f, 0.5f));
                    Shake(0.45f, 0.35f);
                }
            }
            bool inFlight = false;
            for (int k = 0; k < 3; k++) inFlight |= t1 > SC_SHOTS[k] && t1 < SC_SHOTS[k] + SC_FLIGHT;
            shell.gameObject.SetActive(inFlight);
        }

        private Vector3 ShellAt(int k, float u)
        {
            float apex = 11f;
            return Vector3.Lerp(shellFrom[k], shellTo[k], u) + Vector3.up * (4f * apex * u * (1f - u));
        }

        private void MuzzleBlast(Vector3 muzzle, Vector3 barrel)
        {
            Vector3 side = Vector3.Cross(barrel, Vector3.up).normalized;
            Vector3 over = Vector3.Cross(side, barrel).normalized;
            fx.Glow(muzzle + barrel * 0.6f, barrel * 2f, 0.12f, 4f, 5.5f, new Color(1f, 0.95f, 0.75f, 1f), FIRE_END, FxView.STAR);
            for (int i = 0; i < 10; i++)
            {
                fx.Glow(muzzle + barrel * (0.5f + Rand()), barrel * (6f + 10f * Rand()) + Jitter(2f), 0.22f + 0.1f * Rand(), 1.2f, 2.8f, FIRE, FIRE_END, FxView.DISC);
            }
            // The smoke ring from the muzzle brake, and the plume along the barrel.
            for (int i = 0; i < 26; i++)
            {
                float a = i / 26f * Mathf.PI * 2f;
                Vector3 out_ = side * Mathf.Cos(a) + over * Mathf.Sin(a);
                fx.Smoke(muzzle + out_ * 0.4f, out_ * (3.5f + Rand()) + barrel * 1.5f, 2.6f + Rand(), 0.6f, 2.6f, Grey(0.7f, 0.6f), Grey(0.78f, 0f), -0.05f, 1.6f);
            }
            for (int i = 0; i < 12; i++)
            {
                fx.Smoke(muzzle + barrel * Rand() * 2f, barrel * (3f + 6f * Rand()) + Jitter(0.8f), 3.5f + 1.5f * Rand(), 1f, 4.2f, Grey(0.62f, 0.55f), Grey(0.72f, 0f), -0.08f, 1.2f);
            }
            // Dust thrown up all round the pit.
            Vector3 pit = building.position;
            for (int i = 0; i < 40; i++)
            {
                float a = i / 40f * Mathf.PI * 2f + Rand() * 0.15f;
                Vector3 out_ = new Vector3(Mathf.Cos(a), 0f, Mathf.Sin(a));
                fx.Smoke(OnGround(pit + out_ * 2.3f) + Vector3.up * 0.2f, out_ * (3f + 2.5f * Rand()) + Vector3.up * (0.6f + Rand()), 2f + Rand(), 0.8f, 3.2f, DUST, DUST_END, 0f, 1.6f);
            }
            Flash(muzzle, 9f, 20f, 0.18f, new Color(1f, 0.8f, 0.5f));
            Shake(0.25f, 0.25f);
        }

        // ================================================================ Reserve Depot

        private Transform nets;
        private Vector3 depotSite;     // the own structure the battle group goes to
        private Vector3[] shedFronts = new Vector3[3];
        private Vector3[][] routes;
        private float[] routeLengths;

        private void SetUpDepot()
        {
            nets = Node("Nets");
            Keep(nets);
            depotSite = target;
            // The fitted model faces game +x; the three sheds stand side by side along z, their open ends at the front.
            Bounds net = BoundsOf(nets);
            for (int k = 0; k < 3; k++)
            {
                shedFronts[k] = OnGround(new Vector3(net.max.x, 0f, Mathf.Lerp(net.min.z, net.max.z, (k + 0.5f) / 3f)));
            }
            // The parking places around the structure, on the side of the depot first.
            Vector3 toSite = Flat(depotSite - building.position).normalized;
            Vector3 across = new Vector3(-toSite.z, 0f, toSite.x);
            Vector3[] slots =
            {
                depotSite - toSite * 3.6f - across * 3f, depotSite - toSite * 3.6f, depotSite - toSite * 3.6f + across * 3f,
                depotSite - across * 3.8f, depotSite + across * 3.8f, depotSite - toSite * 6.8f,
            };
            routes = new Vector3[convoy.Length][];
            routeLengths = new float[convoy.Length];
            for (int i = 0; i < convoy.Length; i++)
            {
                Vector3 front = shedFronts[i % 3];
                Vector3 inside = front - building.right * 1.8f;
                Vector3 exit = front + building.right * 2f;
                Vector3 slot = slots[i % slots.Length];
                routes[i] = new[] { inside, exit, exit + building.right * 3f + (slot - exit) * 0.2f, slot };
                float length = 0f;
                Vector3 last = inside;
                for (int s = 1; s <= 20; s++)
                {
                    Vector3 p = Bezier(routes[i], s / 20f);
                    length += Vector3.Distance(last, p);
                    last = p;
                }
                routeLengths[i] = length;
                convoy[i].gameObject.SetActive(false);
            }
        }

        private void Depot(float t0, float t1, float dt)
        {
            Rest netRest = RestOf(nets);
            Vector3 scale = netRest.localScale;
            scale.y *= Mathf.Lerp(1f, 0.12f, Smooth((t1 - 0.4f) / 1.8f));
            nets.localScale = scale;
            if (t1 > 1.2f && t1 < 6f)
            {
                for (int k = 0; k < 3; k++)
                {
                    for (int n = Count(k, 6f, dt); n > 0; n--)
                    {
                        float grey = 0.2f + 0.1f * Rand();
                        fx.Smoke(shedFronts[k] + Vector3.up * 1f + Jitter(0.6f), Vector3.up * 1.2f + building.right * 0.6f + Jitter(0.4f), 3.5f, 0.5f, 2.6f, Grey(grey, 0.5f), Grey(grey * 1.5f, 0f), -0.05f, 0.5f);
                    }
                }
            }
            for (int i = 0; i < convoy.Length; i++)
            {
                float start = RD_FIRST_OUT + RD_OUT_GAP * i;
                float speed = convoySpeeds != null && i < convoySpeeds.Length ? convoySpeeds[i] : RD_SPEED;
                float drive = routeLengths[i] / speed + 1f;   // the extra second covers the slow start and stop
                float u = Smooth((t1 - start) / drive);
                if (t1 < start) continue;
                Transform vehicle = convoy[i];
                vehicle.gameObject.SetActive(true);
                Vector3 at = OnGround(Bezier(routes[i], u));
                Vector3 ahead = OnGround(Bezier(routes[i], Mathf.Min(1f, u + 0.02f)));
                Vector3 heading = Flat(u < 0.98f ? ahead - at : Bezier(routes[i], 1f) - Bezier(routes[i], 0.97f));
                vehicle.position = at;
                if (heading.sqrMagnitude > 1e-6f) vehicle.rotation = Quaternion.LookRotation(heading.normalized) * Quaternion.Euler(0f, -90f, 0f);
                bool moving = u > 0.02f && u < 0.97f && speed > 3f;   // dust and exhaust: vehicles only
                if (moving)
                {
                    Vector3 back = vehicle.position - vehicle.right * 1f;
                    for (int n = Count(8 + i, 16f, dt); n > 0; n--)
                    {
                        fx.Smoke(back + Jitter(0.5f) + Vector3.up * 0.2f, Jitter(0.6f) + Vector3.up * 0.5f, 2.2f + Rand(), 0.5f, 2.4f, DUST, DUST_END, 0f, 0.8f);
                    }
                    for (int n = Count(20 + i, 5f, dt); n > 0; n--)
                    {
                        fx.Smoke(back + Vector3.up * 0.9f, Vector3.up * 0.9f + Jitter(0.3f), 1.8f, 0.2f, 1f, Grey(0.2f, 0.5f), Grey(0.3f, 0f), -0.05f, 0.5f);
                    }
                }
            }
        }

        private static Vector3 Bezier(Vector3[] p, float u)
        {
            float v = 1f - u;
            return v * v * v * p[0] + 3f * v * v * u * p[1] + 3f * v * u * u * p[2] + u * u * u * p[3];
        }

        // ================================================================ shared

        private void Lights(float t)
        {
            float best = 0f;
            for (int i = 0; i < flashes.Count; i++)
            {
                Pulse p = flashes[i];
                float age = t - p.time;
                if (age < 0f) continue;
                float value = p.size * Mathf.Exp(-age / p.decay);
                if (value <= best) continue;
                best = value;
                flash.transform.position = p.at;
                flash.range = p.range;
                flash.color = p.colour;
            }
            flash.intensity = best > 0.05f ? best : 0f;
            Vector3 offset = Vector3.zero;
            for (int i = 0; i < shakes.Count; i++)
            {
                float age = t - shakes[i].time;
                if (age < 0f || age > shakes[i].decay * 5f) continue;
                float amount = shakes[i].size * Mathf.Exp(-age / shakes[i].decay);
                offset += amount * new Vector3(Mathf.Sin(t * 53f + i), 0.6f * Mathf.Sin(t * 67f + 2f * i), Mathf.Sin(t * 41f + 3f * i));
            }
            shake = offset;
        }

        private void Flash(Vector3 at, float intensity, float range, float decay, Color colour)
        {
            flashes.Add(new Pulse { time = time, at = at, size = intensity, range = range, decay = decay, colour = colour });
        }

        private void Shake(float amount, float decay)
        {
            shakes.Add(new Pulse { time = time, size = amount, decay = decay });
        }

        /// The number of particles a stream of `rate` per second gives in this step; `stream` keeps the remainder.
        private int Count(int stream, float rate, float dt)
        {
            carry[stream] += rate * dt;
            int n = (int)carry[stream];
            carry[stream] -= n;
            return n;
        }

        private static bool Crossed(float t0, float t1, float at)
        {
            return at >= t0 && at < t1;
        }

        private Transform Node(string name)
        {
            Transform found = Find(building, name);
            if (found == null) throw new InvalidOperationException("SuperweaponFx: the model " + building.name + " has no node " + name);
            return found;
        }

        private static Transform Find(Transform root, string name)
        {
            if (root.name == name) return root;
            for (int i = 0; i < root.childCount; i++)
            {
                Transform found = Find(root.GetChild(i), name);
                if (found != null) return found;
            }
            return null;
        }

        private void Keep(Transform node)
        {
            rests.Add(new Rest(node));
        }

        private Rest RestOf(Transform node)
        {
            foreach (Rest rest in rests) if (rest.node == node) return rest;
            throw new InvalidOperationException("SuperweaponFx: no rest pose kept for " + node.name);
        }

        /// Moves a node from its rest place by `offset` in its parent's space.
        private void Offset(Transform node, Vector3 offset)
        {
            node.localPosition = RestOf(node).localPosition + offset;
        }

        private GameObject Make(string name)
        {
            GameObject thing = new GameObject(name);
            thing.transform.SetParent(building.parent, false);
            made.Add(thing);
            return thing;
        }

        /// A projectile: a holder whose +z is the flight direction, holding the model the caller makes (front along +x, as
        /// every fitted model) or, without one, a dark grey capsule.
        private Transform Projectile(string name, Vector3 size)
        {
            GameObject holder = new GameObject(name);
            holder.transform.SetParent(building.parent, false);
            made.Add(holder);
            if (projectileModel != null)
            {
                Transform model = projectileModel().transform;
                model.SetParent(holder.transform, false);
                model.localPosition = Vector3.zero;
                model.localRotation = Quaternion.Euler(0f, -90f, 0f);
            }
            else
            {
                GameObject body = GameObject.CreatePrimitive(PrimitiveType.Capsule);
                body.name = "Capsule";
                Collider collider = body.GetComponent<Collider>();
                if (collider != null) UnityEngine.Object.Destroy(collider);
                body.transform.SetParent(holder.transform, false);
                body.transform.localScale = size;
                body.transform.localRotation = Quaternion.Euler(90f, 0f, 0f);
                if (projectileMaterial == null)
                {
                    projectileMaterial = new Material(Shader.Find("Universal Render Pipeline/Lit"));
                    projectileMaterial.SetColor("_BaseColor", new Color(0.24f, 0.25f, 0.23f));
                    projectileMaterial.SetFloat("_Smoothness", 0.35f);
                }
                body.GetComponent<Renderer>().sharedMaterial = projectileMaterial;
            }
            holder.SetActive(false);
            return holder.transform;
        }

        private Vector3 OnGround(Vector3 at)
        {
            return new Vector3(at.x, ground == null ? at.y : (float)ground.HeightAt(at.x, at.z), at.z);
        }

        private float Rand() { return fx.Random01(); }

        private Vector3 Jitter(float size)
        {
            return new Vector3(Rand() - 0.5f, Rand() - 0.5f, Rand() - 0.5f) * (2f * size);
        }

        private static Vector3 Flat(Vector3 v) { return new Vector3(v.x, 0f, v.z); }
        private static Color Grey(float v, float a) { return new Color(v, v, v * 0.97f, a); }
        private static float Smooth(float t) { t = Mathf.Clamp01(t); return t * t * (3f - 2f * t); }
        private static float EaseOut(float t) { return 1f - (1f - t) * (1f - t); }

        private static Bounds BoundsOf(Transform node)
        {
            Renderer[] renderers = node.GetComponentsInChildren<Renderer>();
            if (renderers.Length == 0) return new Bounds(node.position, Vector3.zero);
            Bounds bounds = renderers[0].bounds;
            for (int i = 1; i < renderers.Length; i++) bounds.Encapsulate(renderers[i].bounds);
            return bounds;
        }

        /// The box of a node's meshes in the node's own space.
        private static Bounds LocalBounds(Transform node)
        {
            bool any = false;
            Bounds bounds = new Bounds();
            foreach (MeshFilter filter in node.GetComponentsInChildren<MeshFilter>())
            {
                if (filter.sharedMesh == null) continue;
                Bounds mesh = filter.sharedMesh.bounds;
                for (int c = 0; c < 8; c++)
                {
                    Vector3 corner = mesh.center + Vector3.Scale(mesh.extents, new Vector3((c & 1) == 0 ? -1 : 1, (c & 2) == 0 ? -1 : 1, (c & 4) == 0 ? -1 : 1));
                    Vector3 local = node.InverseTransformPoint(filter.transform.TransformPoint(corner));
                    if (!any) { bounds = new Bounds(local, Vector3.zero); any = true; }
                    else bounds.Encapsulate(local);
                }
            }
            return bounds;
        }

        private sealed class Rest
        {
            public readonly Transform node;
            public readonly Vector3 localPosition;
            public readonly Quaternion localRotation;
            public readonly Vector3 localScale;
            public readonly Quaternion rotation;

            public Rest(Transform node)
            {
                this.node = node;
                localPosition = node.localPosition;
                localRotation = node.localRotation;
                localScale = node.localScale;
                rotation = node.rotation;
            }

            public void Restore()
            {
                if (node == null) return;
                node.localPosition = localPosition;
                node.localRotation = localRotation;
                node.localScale = localScale;
                node.gameObject.SetActive(true);
            }
        }

        private struct Pulse
        {
            public float time, size, range, decay;
            public Vector3 at;
            public Color colour;
        }

        /// The warning marker every player sees: a ring at the radius of the effect, a ring that closes on it once a
        /// second, and four ticks, all on the ground. Muted red-orange, not neon.
        private sealed class Marker
        {
            private const int POINTS = 72;
            private readonly LineRenderer ring, closing;
            private readonly LineRenderer[] ticks = new LineRenderer[4];
            private readonly float radius;
            public readonly Material material;

            public Marker(Transform parent, float radius)
            {
                this.radius = radius;
                material = LookMaterials.Make(LookMaterials.FX_ALPHA);
                ring = Line(parent, "Ring", POINTS, true, 0.16f);
                closing = Line(parent, "Closing", POINTS, true, 0.1f);
                for (int i = 0; i < 4; i++) ticks[i] = Line(parent, "Tick" + i, 2, false, 0.16f);
            }

            private LineRenderer Line(Transform parent, string name, int points, bool loop, float width)
            {
                GameObject thing = new GameObject(name);
                thing.transform.SetParent(parent, false);
                LineRenderer line = thing.AddComponent<LineRenderer>();
                line.sharedMaterial = material;
                line.positionCount = points;
                line.loop = loop;
                line.widthMultiplier = width;
                line.useWorldSpace = true;
                line.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                line.receiveShadows = false;
                line.enabled = false;
                return line;
            }

            public void Show(Vector3 at, Heightfield ground, float age, bool visible)
            {
                ring.enabled = closing.enabled = visible;
                foreach (LineRenderer tick in ticks) tick.enabled = visible;
                if (!visible) return;
                float pulse = 0.65f + 0.35f * Mathf.Cos(age * Mathf.PI * 4f);
                Color colour = MARKER;
                colour.a = pulse;
                Circle(ring, at, radius, ground, colour);
                float k = age - Mathf.Floor(age);
                Color fading = MARKER;
                fading.a = 0.8f * (1f - k);
                Circle(closing, at, radius * (1.7f - 0.7f * k), ground, fading);
                for (int i = 0; i < 4; i++)
                {
                    float a = i * Mathf.PI / 2f;
                    Vector3 dir = new Vector3(Mathf.Cos(a), 0f, Mathf.Sin(a));
                    ticks[i].SetPosition(0, Lift(at + dir * radius * 0.35f, ground));
                    ticks[i].SetPosition(1, Lift(at + dir * radius * 0.75f, ground));
                    ticks[i].startColor = ticks[i].endColor = colour;
                }
            }

            private static void Circle(LineRenderer line, Vector3 at, float r, Heightfield ground, Color colour)
            {
                for (int i = 0; i < POINTS; i++)
                {
                    float a = i / (float)POINTS * Mathf.PI * 2f;
                    line.SetPosition(i, Lift(at + new Vector3(Mathf.Cos(a) * r, 0f, Mathf.Sin(a) * r), ground));
                }
                line.startColor = line.endColor = colour;
            }

            private static Vector3 Lift(Vector3 at, Heightfield ground)
            {
                return new Vector3(at.x, (float)ground.HeightAt(at.x, at.z) + 0.15f, at.z);
            }
        }
    }
}
