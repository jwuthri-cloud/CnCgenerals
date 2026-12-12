// Greybox of the Paris map (docs/design/map-paris.md): blocks as boxes, the Seine, bridges as flat decks and the
// landmarks as labelled placeholder shapes, built from maps/paris/layout.json and map.json of the repository.
// It saves the scene to Assets/Rts/Generated/Scenes/ParisGreybox.unity (made by code, not committed) and writes a
// top-down picture and game-camera pictures to Report/paris/. Nothing here is part of the match or the round.
//
// Usage: Unity -batchmode -projectPath unity -executeMethod Rts.Editor.MapGreybox.Paris -logFile <file>
// (no -nographics: the pictures need a graphics device).
using System;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace Rts.Editor
{
    public static class MapGreybox
    {
        private const string MAP = "paris";
        private const string SCENE_PATH = "Assets/Rts/Generated/Scenes/ParisGreybox.unity";
        private const string MATERIAL_FOLDER = "Assets/Rts/Generated/Greybox";
        // World heights: the game's HEIGHT_SCALE is 0.1 per height step (street 100, river bed 32, water 48).
        private const float STREET_Y = 10f;
        private const float WATER_Y = 4.75f;
        private const float BED_Y = 3.2f;
        private const float BLOCK_TOP = 14.5f;
        private const float ROOF_TOP = 15.4f;
        // The game camera (MatchBoot.LOOK_*): 52 degrees from the vertical, field of view 38, looking north (+z).
        private const float BETA_DEGREES = 52f;
        private const float FOV_DEGREES = 38f;

        [Serializable] private class Box { public string name; public int x, y, w, h; }
        [Serializable] private class Point { public string kind, near; public int tileX, tileY; }
        [Serializable] private class Layout { public int size; public string[] rows; public Box[] landmarks; public Box[] bridges; public Point[] capturePoints; }
        [Serializable] private class Tile { public int tileX, tileY, amount; }
        [Serializable] private class MapFile { public Tile[] players; public Tile[] resources; }

        private static readonly Dictionary<string, Material> materials = new Dictionary<string, Material>();
        private static readonly List<TextMesh> labels = new List<TextMesh>();
        private static Font font;

        public static void Paris()
        {
            int code = 0;
            try
            {
                CheckMatch();
                Build();
            }
            catch (Exception error)
            {
                Debug.LogError("MapGreybox: " + error);
                code = 1;
            }
            EditorApplication.Exit(code);
        }

        /// A real match on Paris (watch, seed 4) driven in the editor: MatchBoot's Start and Update are called by hand
        /// with a fake clock, and the match camera is drawn at chosen places into Report/paris/match-*.png. Run after a
        /// round (the match step makes the materials and CityAssets the city prefabs).
        /// Usage: Unity -batchmode -projectPath unity -executeMethod Rts.Editor.MapGreybox.ParisMatch -logFile <file>
        public static void ParisMatch()
        {
            int code = 0;
            try
            {
                ShootMatch();
            }
            catch (Exception error)
            {
                Debug.LogError("MapGreybox: " + error);
                code = 1;
            }
            EditorApplication.Exit(code);
        }

        /// Imports every model again. A worktree whose first import ran before the glTF shaders were ready draws the
        /// unit models magenta until they are imported again (a local cache fault, not a fault of the files).
        /// Usage: Unity -batchmode -projectPath unity -executeMethod Rts.Editor.MapGreybox.ReimportModels -logFile <file>
        public static void ReimportModels()
        {
            AssetDatabase.ImportAsset("Assets/Rts/Models", ImportAssetOptions.ImportRecursive | ImportAssetOptions.ForceUpdate);
            AssetDatabase.Refresh();
            EditorApplication.Exit(0);
        }

        private static void ShootMatch()
        {
            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            const int W = 1920, H = 1080;
            RenderTexture target = new RenderTexture(W, H, 24, RenderTextureFormat.ARGB32);
            target.Create();
            double clock = 0;
            Rts.Run.InputFrame frame = new Rts.Run.InputFrame();
            GameObject holder = new GameObject("Paris match");
            Rts.Game.MatchBoot boot = holder.AddComponent<Rts.Game.MatchBoot>();
            boot.options = new Rts.Game.MatchBootOptions
            {
                config = Rts.Run.MatchConfig.Create(4, MAP, true, 8, null),
                target = target,
                clockMs = () => clock,
                input = (app, last) => { frame.Clear(); frame.SetScreen(W, H); return frame; },
            };
            System.Reflection.MethodInfo start = typeof(Rts.Game.MatchBoot).GetMethod("Start", System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic);
            System.Reflection.MethodInfo update = typeof(Rts.Game.MatchBoot).GetMethod("Update", System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic);
            start.Invoke(boot, null);
            if (boot.startError != null) throw new InvalidOperationException("the match did not start: " + boot.startError);
            Action step = () => { clock += 50; update.Invoke(boot, null); };
            for (int i = 0; i < 10; i++) step();
            string folder = Path.Combine(Path.GetDirectoryName(Application.dataPath), "Report", MAP);
            Directory.CreateDirectory(folder);
            Action<string, double, double, double> shoot = (name, x, z, radius) =>
            {
                boot.app.camera.LookAt(x, z);
                boot.app.camera.SetRadius(radius);
                for (int i = 0; i < 3; i++) step();
                Shots.Capture(boot.matchCamera, W, H, Path.Combine(folder, "match-" + name + ".png"));
            };
            shoot("start-p0", 18, 28, 44);
            shoot("cite", 104, 74, 72);
            shoot("bridges-west", 52, 66, 72);
            shoot("overview", 80, 72, 95);
            // Each landmark, close: the target sits a little south of it, so the camera (looking north) frames it.
            shoot("eiffel", 40.5f, 26, 40);
            shoot("arc", 40.5f, 117, 32);
            shoot("invalides", 76.5f, 51, 30);
            shoot("obelisk", 76.5f, 97, 30);
            shoot("notre-dame", 114.5f, 74, 30);
            // Later in the match: the armies out in the streets.
            for (int i = 0; i < 600; i++) step();
            shoot("later-cite", 100, 70, 72);
            shoot("later-p1", 30, 120, 72);
            Debug.Log("MapGreybox: match pictures in " + folder + ", tick of the latest snapshot " + (boot.lastOutput != null ? boot.lastOutput.frame : -1));
            UnityEngine.Object.DestroyImmediate(holder);
            target.Release();
        }

        /// The game's own path loads the map (MatchApp: map files, heightfield, terrain), and the C# port plays the
        /// match of seed 4 to its end, so its result can be compared with the TypeScript build.
        public static void CheckMatch()
        {
            Rts.Run.MatchConfig config = Rts.Run.MatchConfig.Create(4, MAP, true, Rts.Play.ProtocolModule.SPEED_MAX, null);
            double clock = 0;
            Rts.Run.MatchApp app = new Rts.Run.MatchApp(config, Rts.Game.MatchResources.ReadMapFiles(MAP), 1920, () => clock += 16);
            Debug.Log("MapGreybox: MatchApp loaded " + MAP + " (" + (app != null ? "ok" : "null") + ")");

            string repo = Path.GetDirectoryName(Path.GetDirectoryName(Application.dataPath));
            Rts.Sim.JsonValue json = Rts.Sim.JsonValue.Parse(File.ReadAllText(Path.Combine(repo, "maps", MAP, "map.json")));
            Rts.Matches.MatchOptions options = new Rts.Matches.MatchOptions { seed = 4, map = Rts.Matches.MapFileModule.ParseMapFile(json), maxTicks = 54000 };
            Rts.Matches.Match match = Rts.Matches.MatchModule.CreateMatch(options, Rts.Ai.IndexModule.CreateAiPlayer);
            while (!match.over) match.Step();
            Rts.Matches.MatchResult result = match.Result();
            Debug.Log("MapGreybox: match " + MAP + " seed 4: winner " + (result.winner.HasValue ? result.winner.Value.ToString() : "none")
                + " | " + result.reason + " | " + result.ticks + " | " + result.finalHash);
        }

        public static void Build()
        {
            string repo = Path.GetDirectoryName(Path.GetDirectoryName(Application.dataPath));
            string folder = Path.Combine(repo, "maps", MAP);
            Layout layout = JsonUtility.FromJson<Layout>(File.ReadAllText(Path.Combine(folder, "layout.json")));
            MapFile map = JsonUtility.FromJson<MapFile>(File.ReadAllText(Path.Combine(folder, "map.json")));
            if (layout == null || layout.rows == null || layout.rows.Length != layout.size) throw new InvalidOperationException("layout.json has no rows");

            materials.Clear();
            labels.Clear();
            AssetDatabase.DeleteAsset(MATERIAL_FOLDER);
            Directory.CreateDirectory(MATERIAL_FOLDER);
            Directory.CreateDirectory(Path.GetDirectoryName(SCENE_PATH));
            AssetDatabase.Refresh();
            font = Resources.Load<Font>("Rts/Fonts/BarlowCondensed-Bold");
            Scene scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            GameObject root = new GameObject("Paris greybox");

            Ground(root.transform, layout);
            foreach (Box landmark in layout.landmarks) Landmark(root.transform, landmark);
            foreach (Box bridge in layout.bridges) Label(root.transform, bridge.name, bridge.x + bridge.w / 2f, bridge.y + bridge.h / 2f, STREET_Y + 2f, 2.2f, Color.white);
            Markers(root.transform, layout, map);
            AddSun(root.transform);

            string reportFolder = Path.Combine(Path.GetDirectoryName(Application.dataPath), "Report", MAP);
            Directory.CreateDirectory(reportFolder);
            Camera camera = new GameObject("Greybox camera").AddComponent<Camera>();
            camera.transform.SetParent(root.transform, false);
            camera.clearFlags = CameraClearFlags.SolidColor;
            camera.backgroundColor = new Color(0.72f, 0.76f, 0.8f);
            camera.farClipPlane = 1000f;

            // Top-down: north (+z) up, east (+x) right.
            camera.orthographic = true;
            camera.orthographicSize = layout.size / 2f + 1f;
            camera.transform.position = new Vector3(layout.size / 2f, 300f, layout.size / 2f);
            camera.transform.rotation = Quaternion.Euler(90f, 0f, 0f);
            FaceLabels(Quaternion.Euler(90f, 0f, 0f), 1f);
            Shots.Capture(camera, 2048, 2048, Path.Combine(reportFolder, "top-down.png"));

            // Game camera views (the watch radius 72, and the start radius 44 at player 0's headquarters).
            camera.orthographic = false;
            camera.fieldOfView = FOV_DEGREES;
            GameView(camera, reportFolder, "game-cite.png", new Vector3(104f, STREET_Y, 72f), 72f);
            GameView(camera, reportFolder, "game-bridges-west.png", new Vector3(52f, STREET_Y, 66f), 72f);
            Tile start = map.players[0];
            GameView(camera, reportFolder, "game-start-p0.png", new Vector3(start.tileX + 2f, STREET_Y, start.tileY + 12f), 44f);
            GameView(camera, reportFolder, "game-overview.png", new Vector3(80f, STREET_Y, 62f), 170f);

            EditorSceneManager.SaveScene(scene, SCENE_PATH);
            Debug.Log("MapGreybox: wrote " + reportFolder + " and " + SCENE_PATH);
        }

        private static void GameView(Camera camera, string folder, string file, Vector3 target, float radius)
        {
            float beta = BETA_DEGREES * Mathf.Deg2Rad;
            camera.transform.position = target + new Vector3(0f, radius * Mathf.Cos(beta), -radius * Mathf.Sin(beta));
            camera.transform.LookAt(target, Vector3.up);
            FaceLabels(camera.transform.rotation, radius / 72f);
            Shots.Capture(camera, 1920, 1080, Path.Combine(folder, file));
        }

        // ---- the ground: greedy rectangles of one tile class each

        private static void Ground(Transform parent, Layout layout)
        {
            int size = layout.size;
            bool[] used = new bool[size * size];
            GameObject ground = new GameObject("Ground");
            ground.transform.SetParent(parent, false);
            // The river bed and the water surface under the whole map; the land slabs stand on them.
            Slab(ground.transform, "River bed", 0, 0, size, size, 0f, BED_Y, "bed");
            Slab(ground.transform, "Water", 0, 0, size, size, BED_Y, WATER_Y, "water");
            for (int y = 0; y < size; y++)
            {
                for (int x = 0; x < size; x++)
                {
                    if (used[y * size + x]) continue;
                    char kind = layout.rows[y][x];
                    int w = 1;
                    while (x + w < size && !used[y * size + x + w] && layout.rows[y][x + w] == kind) w++;
                    int h = 1;
                    while (y + h < size && RowMatches(layout, used, x, y + h, w, kind)) h++;
                    for (int ty = y; ty < y + h; ty++) for (int tx = x; tx < x + w; tx++) used[ty * size + tx] = true;
                    Rect(ground.transform, kind, x, y, w, h);
                }
            }
        }

        private static bool RowMatches(Layout layout, bool[] used, int x, int y, int w, char kind)
        {
            for (int tx = x; tx < x + w; tx++) if (used[y * layout.size + tx] || layout.rows[y][tx] != kind) return false;
            return true;
        }

        private static void Rect(Transform parent, char kind, int x, int y, int w, int h)
        {
            switch (kind)
            {
                case 'w': return; // the water surface is already there
                case 's': Slab(parent, "Street", x, y, w, h, WATER_Y, STREET_Y, "street"); return;
                case 'o': Slab(parent, "Open", x, y, w, h, WATER_Y, STREET_Y, "open"); return;
                case 'l': Slab(parent, "Landmark ground", x, y, w, h, WATER_Y, STREET_Y, "parvis"); return;
                case 'd': Slab(parent, "Bridge deck", x, y, w, h, STREET_Y - 1.2f, STREET_Y, "bridge"); return;
                case 'b':
                    Slab(parent, "Block", x, y, w, h, WATER_Y, BLOCK_TOP, "block");
                    if (w > 2 && h > 2) Slab(parent, "Roof", x + 0.5f, y + 0.5f, w - 1f, h - 1f, BLOCK_TOP, ROOF_TOP, "roof");
                    return;
                default: throw new InvalidOperationException("layout.json: unknown tile class '" + kind + "'");
            }
        }

        // ---- set pieces

        private static void Landmark(Transform parent, Box box)
        {
            GameObject group = new GameObject(box.name);
            group.transform.SetParent(parent, false);
            Transform t = group.transform;
            float cx = box.x + box.w / 2f, cz = box.y + box.h / 2f;
            float top;
            switch (box.name)
            {
                case "Eiffel Tower":
                    Block(t, cx, cz, 5f, 5f, STREET_Y, STREET_Y + 4f, "iron");
                    Block(t, cx, cz, 3f, 3f, STREET_Y + 4f, STREET_Y + 10f, "iron");
                    Block(t, cx, cz, 1.6f, 1.6f, STREET_Y + 10f, STREET_Y + 17f, "iron");
                    Block(t, cx, cz, 0.6f, 0.6f, STREET_Y + 17f, STREET_Y + 24f, "iron");
                    top = STREET_Y + 24f;
                    break;
                case "Arc de Triomphe":
                    Block(t, cx - 1.5f, cz, 2f, 3f, STREET_Y, STREET_Y + 4f, "stone");
                    Block(t, cx + 1.5f, cz, 2f, 3f, STREET_Y, STREET_Y + 4f, "stone");
                    Block(t, cx, cz, 5f, 3f, STREET_Y + 4f, STREET_Y + 6f, "stone");
                    top = STREET_Y + 6f;
                    break;
                case "Invalides dome":
                    Block(t, cx, cz, 5f, 5f, STREET_Y, STREET_Y + 4f, "stone");
                    Shape(t, PrimitiveType.Cylinder, new Vector3(cx, STREET_Y + 5f, cz), new Vector3(3.2f, 1f, 3.2f), "stone");
                    Shape(t, PrimitiveType.Sphere, new Vector3(cx, STREET_Y + 6.2f, cz), new Vector3(3.2f, 3.4f, 3.2f), "gold");
                    top = STREET_Y + 9f;
                    break;
                case "Obelisk and fountains":
                    Block(t, cx, cz, 5f, 5f, STREET_Y, STREET_Y + 0.5f, "fountain");
                    Block(t, cx, cz, 0.8f, 0.8f, STREET_Y + 0.5f, STREET_Y + 8f, "granite");
                    top = STREET_Y + 8f;
                    break;
                case "Notre-Dame":
                    Block(t, cx + 1f, cz, box.w - 2f, box.h - 1f, STREET_Y, STREET_Y + 6f, "stone");
                    Block(t, box.x + 1f, cz - 1.6f, 2f, 2f, STREET_Y, STREET_Y + 10f, "stone");
                    Block(t, box.x + 1f, cz + 1.6f, 2f, 2f, STREET_Y, STREET_Y + 10f, "stone");
                    Block(t, cx + 2.5f, cz, 0.5f, 0.5f, STREET_Y + 6f, STREET_Y + 11f, "roof");
                    top = STREET_Y + 11f;
                    break;
                default:
                    Block(t, cx, cz, box.w, box.h, STREET_Y, STREET_Y + 5f, "stone");
                    top = STREET_Y + 5f;
                    break;
            }
            Label(t, box.name, cx, cz, top + 3f, 3.2f, new Color(1f, 0.95f, 0.6f));
        }

        private static void Markers(Transform parent, Layout layout, MapFile map)
        {
            GameObject group = new GameObject("Markers");
            group.transform.SetParent(parent, false);
            Transform t = group.transform;
            string[] owners = { "Player 0 HQ", "Player 1 HQ" };
            for (int i = 0; i < map.players.Length; i++)
            {
                Tile p = map.players[i];
                Block(t, p.tileX + 2f, p.tileY + 2f, 4f, 4f, STREET_Y, STREET_Y + 2.5f, i == 0 ? "p0" : "p1");
                Label(t, i < owners.Length ? owners[i] : "Player " + i, p.tileX + 2f, p.tileY + 2f, STREET_Y + 6f, 3f, Color.white);
            }
            foreach (Tile r in map.resources)
            {
                float scale = 0.8f + r.amount / 20000f;
                Shape(t, PrimitiveType.Cylinder, new Vector3(r.tileX + 0.5f, STREET_Y + 0.6f, r.tileY + 0.5f), new Vector3(scale, 0.6f, scale), "ore");
            }
            foreach (Point c in layout.capturePoints)
            {
                string material = c.kind == "Radar Mast" ? "radar" : "pump";
                Shape(t, PrimitiveType.Cylinder, new Vector3(c.tileX + 0.5f, STREET_Y + 1.5f, c.tileY + 0.5f), new Vector3(1.2f, 1.5f, 1.2f), material);
                Label(t, c.kind, c.tileX + 0.5f, c.tileY + 0.5f, STREET_Y + 4.5f, 1.8f, c.kind == "Radar Mast" ? new Color(1f, 0.6f, 1f) : new Color(0.6f, 1f, 1f));
            }
        }

        private static void AddSun(Transform parent)
        {
            Light sun = new GameObject("Sun").AddComponent<Light>();
            sun.transform.SetParent(parent, false);
            sun.type = LightType.Directional;
            sun.color = new Color(0.92f, 0.94f, 1f);
            sun.intensity = 1.3f;
            sun.shadows = LightShadows.Soft;
            sun.transform.rotation = Quaternion.Euler(48f, -35f, 0f);
            RenderSettings.ambientMode = UnityEngine.Rendering.AmbientMode.Flat;
            RenderSettings.ambientLight = new Color(0.5f, 0.53f, 0.58f);
            RenderSettings.fog = false;
        }

        // ---- primitives

        /// A box over tiles [x, x + w) x [y, y + h) from height bottom to top.
        private static void Slab(Transform parent, string name, float x, float y, float w, float h, float bottom, float top, string material)
        {
            GameObject box = Shape(parent, PrimitiveType.Cube, new Vector3(x + w / 2f, (bottom + top) / 2f, y + h / 2f), new Vector3(w, top - bottom, h), material);
            box.name = name;
        }

        private static void Block(Transform parent, float cx, float cz, float w, float d, float bottom, float top, string material)
        {
            Shape(parent, PrimitiveType.Cube, new Vector3(cx, (bottom + top) / 2f, cz), new Vector3(w, top - bottom, d), material);
        }

        private static GameObject Shape(Transform parent, PrimitiveType type, Vector3 position, Vector3 scale, string material)
        {
            GameObject shape = GameObject.CreatePrimitive(type);
            UnityEngine.Object.DestroyImmediate(shape.GetComponent<Collider>());
            shape.transform.SetParent(parent, false);
            shape.transform.localPosition = position;
            shape.transform.localScale = scale;
            shape.GetComponent<Renderer>().sharedMaterial = Mat(material);
            return shape;
        }

        private static void Label(Transform parent, string text, float x, float z, float height, float size, Color color)
        {
            if (font == null) return;
            GameObject label = new GameObject("Label " + text);
            label.transform.SetParent(parent, false);
            label.transform.localPosition = new Vector3(x, height, z);
            TextMesh mesh = label.AddComponent<TextMesh>();
            mesh.font = font;
            mesh.text = text;
            mesh.fontSize = 64;
            mesh.characterSize = size / 64f * 10f;
            mesh.anchor = TextAnchor.MiddleCenter;
            mesh.alignment = TextAlignment.Center;
            mesh.color = color;
            label.GetComponent<MeshRenderer>().sharedMaterial = font.material;
            labels.Add(mesh);
        }

        private static void FaceLabels(Quaternion rotation, float scale)
        {
            foreach (TextMesh label in labels)
            {
                label.transform.rotation = rotation;
                label.transform.localScale = Vector3.one * Mathf.Clamp(scale, 0.6f, 2.2f);
            }
        }

        private static Material Mat(string name)
        {
            if (materials.TryGetValue(name, out Material found)) return found;
            Color color;
            switch (name)
            {
                case "street": color = new Color(0.5f, 0.5f, 0.52f); break;
                case "open": color = new Color(0.47f, 0.58f, 0.4f); break;
                case "parvis": color = new Color(0.7f, 0.68f, 0.62f); break;
                case "block": color = new Color(0.86f, 0.82f, 0.72f); break;
                case "roof": color = new Color(0.42f, 0.46f, 0.52f); break;
                case "bridge": color = new Color(0.78f, 0.7f, 0.56f); break;
                case "water": color = new Color(0.24f, 0.38f, 0.5f); break;
                case "bed": color = new Color(0.2f, 0.24f, 0.26f); break;
                case "stone": color = new Color(0.9f, 0.86f, 0.74f); break;
                case "iron": color = new Color(0.36f, 0.3f, 0.26f); break;
                case "gold": color = new Color(0.85f, 0.7f, 0.3f); break;
                case "granite": color = new Color(0.72f, 0.5f, 0.45f); break;
                case "fountain": color = new Color(0.55f, 0.65f, 0.72f); break;
                case "p0": color = new Color(0.2f, 0.45f, 0.95f); break;
                case "p1": color = new Color(0.9f, 0.25f, 0.2f); break;
                case "ore": color = new Color(0.95f, 0.8f, 0.15f); break;
                case "pump": color = new Color(0.2f, 0.85f, 0.85f); break;
                case "radar": color = new Color(0.85f, 0.3f, 0.85f); break;
                default: throw new InvalidOperationException("MapGreybox: no colour for " + name);
            }
            Shader shader = Shader.Find("Universal Render Pipeline/Lit");
            if (shader == null) throw new InvalidOperationException("MapGreybox: the URP Lit shader is missing");
            Material material = new Material(shader) { name = "Greybox " + name };
            material.SetColor("_BaseColor", color);
            material.SetFloat("_Smoothness", name == "water" ? 0.7f : 0.15f);
            // Saved as assets so that the saved greybox scene keeps its colours.
            AssetDatabase.CreateAsset(material, MATERIAL_FOLDER + "/" + name + ".mat");
            materials[name] = material;
            return material;
        }
    }
}
