// A visual-only preview of the four superweapon animations (SuperweaponFx) on the match map, with the game camera.
// Put it next to a MatchBoot (the menu Rts/Superweapons/Play preview does): it stops the match clock at the start,
// places the four superweapons (and, for the Reserve Depot, a Forward Post and a battle group) in the middle of the map,
// and plays them one after another, in a loop, with the camera over each. Nothing reaches the simulation.
//
// The models are the Codex files of models.json, loaded from the asset database: the preview runs in the editor only.
// The capture (Rts.Tests.Play.SuperweaponCaptureTests) sets `manual` and steps it with a fixed frame time.
using System;
using System.IO;
using Rts.Play;
using Rts.Run;
using UnityEngine;

namespace Rts.Game
{
    [RequireComponent(typeof(MatchBoot))]
    public sealed class SuperweaponPreview : MonoBehaviour
    {
        public const string MAP = "spike-crossing";
        public const int SEED = 4;
        /// Building, target or own structure, and camera radius of each kind, world units (1 tile = 1 unit).
        private static readonly Vector2[] BUILDINGS = { new Vector2(52f, 62f), new Vector2(50f, 62f), new Vector2(52f, 62f), new Vector2(50f, 60f) };
        private static readonly Vector2[] TARGETS = { new Vector2(70f, 67f), new Vector2(70f, 69f), new Vector2(71f, 67f), new Vector2(63f, 62f) };
        private static readonly float[] RADII = { 34f, 38f, 34f, 27f };
        public static readonly string[] MODELS = { "usa-glide-strike-silo-codex", "china-swarm-launcher-codex", "soviet-siege-cannon-codex", "iraq-reserve-depot-codex" };
        /// The projectile of each kind (none for the Reserve Depot).
        public static readonly string[] PROJECTILES = { "usa-glide-body-codex", "china-loitering-munition-codex", "soviet-heavy-shell-codex", null };
        public const string FORWARD_POST = "iraq-forward-post-codex";
        /// The Reserve Depot's battle group (section 3.6: 3 Cavalry Tanks, 2 Launcher Crews, 1 Air Defence Truck): the Iraq tank,
        /// two crews of two soldiers that walk, and the truck.
        public static readonly string[] CONVOY = { "iraq-tank-codex", "iraq-tank-codex", "iraq-tank-codex", CREW, CREW, TRUCK };
        public const string CREW = "iraq-launcher-crew-codex";
        public const string TRUCK = "iraq-air-defence-truck-codex";
        private static readonly float[] CONVOY_SPEEDS = { 4.5f, 4.5f, 4.5f, 1.6f, 1.6f, 4.5f };
        private const float GAP_SECONDS = 1f;
        private static readonly Color TEAM = new Color(0.25f, 0.42f, 0.78f);

        /// When true the preview does not move on its own: the caller calls Advance.
        [NonSerialized] public bool manual;
        /// When true the camera is at its closest zoom over the building instead of over the whole effect.
        [NonSerialized] public bool closeUp;

        public SuperweaponFx current { get; private set; }
        public bool ready { get { return boot != null && boot.app != null && boot.lastOutput != null; } }

        private MatchBoot boot;
        private FxView fx;
        private Transform holder;
        private Transform[] buildings;
        private Transform forwardPost;
        private Transform[] convoy;
        private ModelManifest manifest;
        private Crew[] crews;
        private int next;
        private readonly CameraPose pose = new CameraPose();

        private void Awake()
        {
            boot = GetComponent<MatchBoot>();
            // A watched match whose clock stands still: the map and both bases at the start, and no battle.
            if (boot.options == null)
            {
                boot.options = new MatchBootOptions
                {
                    config = MatchConfig.Create(SEED, MAP, true, MatchConfig.DEFAULT_SPEED, null),
                    clockMs = () => 0.0,
                };
            }
        }

        private void LateUpdate()
        {
            if (!manual) Advance(Time.deltaTime);
        }

        private void OnDestroy()
        {
            if (current != null) current.Dispose();
            if (fx != null) fx.Dispose();
            if (holder != null) Destroy(holder.gameObject);
        }

        /// Starts `kind` from its order (time 0), after removing what the last one left.
        public void Play(SuperweaponKind kind)
        {
            if (!ready) throw new InvalidOperationException("SuperweaponPreview: the match has not started yet.");
            Build();
            if (current != null) current.Dispose();
            fx.Clear();
            int k = (int)kind;
            for (int i = 0; i < buildings.Length; i++) buildings[i].gameObject.SetActive(i == k);
            forwardPost.gameObject.SetActive(kind == SuperweaponKind.ReserveDepot);
            current = new SuperweaponFx(kind, buildings[k], Place(TARGETS[k]), boot.app.ground, fx, SEED + k,
                kind == SuperweaponKind.ReserveDepot ? convoy : null,
                PROJECTILES[k] == null ? (Func<GameObject>)null : () => Spawn(manifest, PROJECTILES[k], false, 1f).gameObject,
                CONVOY_SPEEDS);
            next = (k + 1) % MODELS.Length;
        }

        /// Moves the animation on by `dt` seconds, draws its particles and puts the camera over it.
        public void Advance(float dt)
        {
            if (!ready) return;
            if (current == null) Play(SuperweaponKind.GlideStrike);
            else if (!manual && current.time > current.duration + GAP_SECONDS) Play((SuperweaponKind)next);
            current.Advance(dt);
            foreach (Crew crew in crews) crew.Animate(dt, current.time);
            int k = (int)current.kind;
            Vector2 middle = closeUp ? BUILDINGS[k] : (BUILDINGS[k] + TARGETS[k]) * 0.5f;
            MatchCamera camera = boot.app.camera;
            camera.LookAt(middle.x, middle.y);
            camera.SetRadius(closeUp ? MatchCamera.MIN_RADIUS : RADII[k]);
            camera.WritePose(pose);
            boot.ApplyPose(pose);
            boot.matchCamera.transform.position += current.shake;
            fx.Run(boot.matchCamera, dt);
        }

        // ---- the models

        private void Build()
        {
            if (holder != null) return;
            holder = new GameObject("SuperweaponPreview").transform;
            holder.SetParent(transform, false);
            fx = new FxView(holder, boot.app.ground);
            manifest = ReadManifest();
            buildings = new Transform[MODELS.Length];
            for (int i = 0; i < MODELS.Length; i++)
            {
                buildings[i] = Spawn(manifest, MODELS[i], true, 1f);
                buildings[i].position = Place(BUILDINGS[i]);
            }
            forwardPost = Spawn(manifest, FORWARD_POST, true, 1f);
            forwardPost.position = Place(TARGETS[(int)SuperweaponKind.ReserveDepot]);
            convoy = new Transform[CONVOY.Length];
            System.Collections.Generic.List<Crew> made = new System.Collections.Generic.List<Crew>();
            for (int i = 0; i < CONVOY.Length; i++)
            {
                if (CONVOY[i] == CREW)
                {
                    Crew crew = new Crew(holder, manifest, this);
                    made.Add(crew);
                    convoy[i] = crew.root;
                }
                else convoy[i] = Spawn(manifest, CONVOY[i], false, LookModels.VEHICLE_LOOK_SCALE);
                convoy[i].gameObject.SetActive(false);
            }
            crews = made.ToArray();
        }

        /// A Launcher Crew: two soldiers side by side under one root (which faces +x like a fitted model), playing their
        /// walk clip while the root moves and their idle clip when it stands.
        private sealed class Crew
        {
            public readonly Transform root;
            private readonly GameObject[] soldiers = new GameObject[2];
            private readonly AnimationClip walk, idle;
            private Vector3 last;
            private float walked;

            public Crew(Transform parent, ModelManifest manifest, SuperweaponPreview preview)
            {
                root = new GameObject("LauncherCrew").transform;
                root.SetParent(parent, false);
                for (int s = 0; s < 2; s++)
                {
                    Transform soldier = preview.Spawn(manifest, CREW, false, LookModels.INFANTRY_LOOK_SCALE);
                    soldier.SetParent(root, false);
                    soldier.localPosition = new Vector3(-0.3f * s, 0f, s == 0 ? 0.32f : -0.32f);
                    // The model instance under the fit: the object the clips are relative to.
                    soldiers[s] = soldier.GetChild(0).GetChild(0).gameObject;
                }
                ModelEntry entry = manifest.Find(CREW);
                walk = Clip(entry, entry.walkClip);
                idle = Clip(entry, entry.idleClip);
            }

            public void Animate(float dt, float time)
            {
                if (!root.gameObject.activeInHierarchy) { last = root.position; return; }
                bool moving = (root.position - last).sqrMagnitude > 1e-6f;
                last = root.position;
                if (moving) walked += dt;
                AnimationClip clip = moving ? walk : idle;
                if (clip == null) return;
                for (int s = 0; s < 2; s++) clip.SampleAnimation(soldiers[s], ((moving ? walked : time) + 0.37f * s) % clip.length);
            }

            private static AnimationClip Clip(ModelEntry entry, string name)
            {
#if UNITY_EDITOR
                foreach (UnityEngine.Object asset in UnityEditor.AssetDatabase.LoadAllAssetsAtPath("Assets/Rts/Models/" + entry.file))
                {
                    AnimationClip clip = asset as AnimationClip;
                    if (clip != null && clip.name == name) return clip;
                }
#endif
                return null;
            }
        }

        private Vector3 Place(Vector2 at)
        {
            return new Vector3(at.x, (float)boot.app.ground.HeightAt(at.x, at.y), at.y);
        }

        private static ModelManifest ReadManifest()
        {
            string folder = Path.Combine(Path.Combine(Application.dataPath, "Rts"), "Models");
            return ModelManifest.Parse(File.ReadAllText(Path.Combine(folder, ModelManifest.MODELS_FILE)), File.ReadAllText(Path.Combine(folder, ModelManifest.UNITS_FILE)));
        }

        /// One model fitted as the model pipeline fits it (ModelPipeline.BuildModel: the turn of yawDegrees, one scale for
        /// lengthTiles or heightTiles, the box centred with its foot at 0), with the game's materials and the army colour.
        /// Scaffold and Rubble are hidden. Its root faces game +x.
        private Transform Spawn(ModelManifest manifest, string modelId, bool structure, float lookScale)
        {
            ModelEntry entry = manifest.Find(modelId);
            if (entry == null) throw new InvalidOperationException("SuperweaponPreview: models.json has no model " + modelId);
#if UNITY_EDITOR
            string path = "Assets/Rts/Models/" + entry.file;
            GameObject asset = UnityEditor.AssetDatabase.LoadAssetAtPath<GameObject>(path);
            // A glTF file imported while the built-in pipeline was still active has glTFast's built-in shader
            // (glTF/...), which the Universal pipeline draws magenta. Import it again under the current pipeline.
            Renderer first = asset == null ? null : asset.GetComponentInChildren<Renderer>(true);
            if (first != null && first.sharedMaterial != null && first.sharedMaterial.shader.name.StartsWith("glTF/", StringComparison.Ordinal))
            {
                UnityEditor.AssetDatabase.ImportAsset(path, UnityEditor.ImportAssetOptions.ForceUpdate);
                asset = UnityEditor.AssetDatabase.LoadAssetAtPath<GameObject>(path);
            }
#else
            GameObject asset = null;
#endif
            if (asset == null) throw new InvalidOperationException("SuperweaponPreview: cannot load Assets/Rts/Models/" + entry.file + " (the preview runs in the editor only)");
            GameObject root = new GameObject(modelId);
            root.transform.SetParent(holder, false);
            Transform fit = new GameObject("Fit").transform;
            fit.SetParent(root.transform, false);
            fit.localRotation = Quaternion.Euler(0f, 90f - entry.yawDegrees, 0f);
            GameObject model = Instantiate(asset, fit, false);
            model.name = asset.name;
            foreach (Transform node in model.GetComponentsInChildren<Transform>(true))
            {
                if (node.name == "Scaffold" || node.name == "Rubble") node.gameObject.SetActive(false);
            }
            Bounds box = new Bounds();
            bool any = false;
            foreach (Renderer renderer in model.GetComponentsInChildren<Renderer>())
            {
                if (!any) { box = renderer.bounds; any = true; }
                else box.Encapsulate(renderer.bounds);
            }
            Vector3 size = box.size;
            float scale = entry.heightTiles > 0f ? entry.heightTiles / size.y : (entry.lengthTiles > 0f ? entry.lengthTiles : 4f) / Mathf.Max(size.x, size.z);
            scale *= lookScale;
            fit.localScale = Vector3.one * scale;
            fit.localPosition = new Vector3(-scale * box.center.x, -scale * box.min.y, -scale * box.center.z);

            UnitVisual visual = root.AddComponent<UnitVisual>();
            System.Collections.Generic.List<Renderer> teamRenderers = new System.Collections.Generic.List<Renderer>();
            System.Collections.Generic.List<int> slots = new System.Collections.Generic.List<int>();
            foreach (Renderer renderer in model.GetComponentsInChildren<Renderer>(true))
            {
                Material[] materials = renderer.sharedMaterials;
                for (int slot = 0; slot < materials.Length; slot++)
                {
                    if (materials[slot] == null || Array.IndexOf(entry.teamMaterials, materials[slot].name) < 0) continue;
                    teamRenderers.Add(renderer);
                    slots.Add(slot);
                }
            }
            visual.teamRenderers = teamRenderers.ToArray();
            visual.teamMaterialIndices = slots.ToArray();
            LookModels.Apply(root, structure);
            visual.SetTeamColor(TEAM);
            return root.transform;
        }
    }
}
