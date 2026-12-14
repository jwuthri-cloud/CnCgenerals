// The one component of the match scene (docs/unity/unity-layer.md, 7.3 and 7.5).
// Start makes the camera, the sun, the ambient light and the MatchApp. Update runs one MatchApp.Frame
// and copies the output into the camera and the views. Every value comes from Rts.Run: this file only
// copies, and its only conditions are "a field is null", "a hook is set" and "a view is off".
using System;
using System.Collections.Generic;
using Rts.Run;
using UnityEngine;

namespace Rts.Game
{
    /// The input of the next frame, for tests: gets the app and the output of the last frame
    /// (null before the first frame). It must not return null.
    public delegate InputFrame MatchInputSource(MatchApp app, FrameOutput last);

    /// Settings that a test sets right after AddComponent. MatchBoot reads them in Start.
    /// A null field takes its default.
    public sealed class MatchBootOptions
    {
        /// null: the config of the Inspector settings of MatchBoot.
        public MatchConfig config;
        /// null: the camera draws to the screen. The caller owns the target and releases it.
        public RenderTexture target;
        /// null: the real time in milliseconds (ClockMs), and the simulation runs on its own thread (SimThread), as in
        /// live play. A test clock keeps the simulation in the frame, one wake per frame, so that the test sees every
        /// tick in step with its frames and may touch the world between frames. The same clock goes to MatchApp.
        public Func<double> clockMs;
        /// null: the mouse and the keyboard through InputReader.
        public MatchInputSource input;
    }

    public sealed class MatchBoot : MonoBehaviour
    {
        /// The keys of the view guards. A view that throws is switched off for this match, and what it drew goes.
        public const string VIEW_CAMERA = "view.camera";
        public const string VIEW_TERRAIN = "view.terrain";
        public const string VIEW_FOG = "view.fog";
        // The light of the Unity look: a bright, high-key desert noon. A strong warm sun high enough (42 degrees) for
        // crisp shadows that still reach out, lifted shadows (strength 0.62), a warm bounce fill from the other side
        // without shadows, and a bright warm sky ambient, so shadowed ground stays sand and not grey murk.
        private const float LOOK_SUN_GAIN = 1.95f;
        private const float LOOK_SUN_ELEVATION_DEGREES = 42f;
        private const float LOOK_SHADOW_STRENGTH = 0.62f;
        private static readonly Color LOOK_SUN_COLOR = new Color(1f, 0.92f, 0.78f);
        private static readonly Color LOOK_FILL_COLOR = new Color(0.86f, 0.8f, 0.7f);
        private const float LOOK_FILL_INTENSITY = 0.3f;
        // Trilight ambient (sRGB values, as RenderSettings takes them): a pale sky from above, sand bounce from the sides and below.
        private static readonly Color LOOK_AMBIENT_SKY = new Color(0.62f, 0.68f, 0.76f);
        private static readonly Color LOOK_AMBIENT_EQUATOR = new Color(0.6f, 0.56f, 0.5f);
        private static readonly Color LOOK_AMBIENT_GROUND = new Color(0.46f, 0.4f, 0.33f);
        public const string VIEW_ENTITIES = "view.entities";
        public const string VIEW_RESOURCES = "view.resources";
        public const string VIEW_OVERLAY = "view.overlay";
        public const string VIEW_HUD = "view.hud";
        public const string VIEW_INPUT = "view.input";
        public const string VIEW_PROPS = "view.props";
        public const string VIEW_FX = "view.fx";
        public const string VIEW_SOUND = "view.sound";

        /// The look: a high, wide battlefield view, the classic strategy camera. The eye 52 degrees above the ground
        /// (the browser: 50) with a 38 degree field of view (the browser: 46): the sides of buildings and vehicles still
        /// show, and a whole base and the ground around it fit on screen. The person's start radius 32 (the browser:
        /// 45; was 44, too far to read units at 1920 x 1080): the base and its units read, the wheel goes out to 95.
        /// H and Space come back to it. The watch view 72 (was 88), close enough that tanks read at a glance.
        public const double LOOK_BETA_DEGREES = 52;
        public const double LOOK_FOV_DEGREES = 38;
        public const double LOOK_START_RADIUS = 32;
        public const double LOOK_WATCH_RADIUS = 72;

        /// The one-time hint of the camera controls at the start of the person's first match.
        public const string CONTROLS_HINT = "Scroll or + / - to zoom   \u00B7   Middle drag to turn   \u00B7   H for your base";
        /// PlayerPrefs key: 1 once the hint has shown.
        public const string CONTROLS_HINT_SEEN = "rts.hint.controls";

        /// True the first time only (it marks the hint as seen in PlayerPrefs).
        public static bool TakeControlsHint()
        {
            if (PlayerPrefs.GetInt(CONTROLS_HINT_SEEN, 0) == 1) return false;
            PlayerPrefs.SetInt(CONTROLS_HINT_SEEN, 1);
            PlayerPrefs.Save();
            return true;
        }

        private const string ROOT_NAME = "Match";
        private const string CAMERA_NAME = "Match Camera";
        private const string SUN_NAME = "Sun";
        private const double MILLISECONDS_PER_SECOND = 1000;

        /// The Inspector settings of the match. MatchConfig.Create checks them in Start;
        /// a bad value is a start error. They are not read when options.config is set.
        public int seed = (int)MatchConfig.DEFAULT_SEED;
        public bool watch = false;
        public int speed = MatchConfig.DEFAULT_SPEED;
        /// The map folder under StreamingAssets/Maps, e.g. "paris". The round and the oracle use the default.
        public string map = MatchConfig.DEFAULT_MAP;
        /// The setting "Resources per deposit", in percent of the map's amounts (10 to 400; 100 = the map's own).
        /// MatchSetupScreen starts at this value.
        public int resourcePercent = Rts.Matches.SetupModule.RESOURCE_PERCENT_DEFAULT;
        /// The match option `superweapons` (milestone-1 section 3.6); the setup screen can turn it off.
        public bool superweapons = true;
        /// The factions of player 0 (the person) and player 1, as faction ids ("usa", "china", "soviet", "iraq").
        /// Both empty: the session's default (MatchConfig.factions null). MatchSetupScreen starts at these values.
        public string faction = "";
        public string enemyFaction = "";

        /// The factions of the Inspector values: null when both are empty, else both ("usa" for an empty one).
        public string[] InspectorFactions()
        {
            if (faction == "" && enemyFaction == "") return null;
            return new[] { faction == "" ? Rts.Data.MatchDataModule.DEFAULT_FACTION : faction, enemyFaction == "" ? Rts.Data.MatchDataModule.DEFAULT_FACTION : enemyFaction };
        }

        /// False hides the heads-up display (the menu background, the shell's end screen).
        [NonSerialized] public bool hud = true;
        /// False: the match is silent (the main menu's background match).
        [NonSerialized] public bool sound = true;
        /// True gives the match an empty input frame: a menu of the shell is open over it.
        [NonSerialized] public bool inputBlocked;

        /// Set by a test right after AddComponent; read in Start. Unity does not serialize it.
        [NonSerialized] public MatchBootOptions options;

        /// The running match; null before Start, after a start error and after MatchApp.Frame threw.
        public MatchApp app { get; private set; }
        /// The output of the last frame; null before the first frame of a match.
        public FrameOutput lastOutput { get; private set; }
        /// The MatchApp.Frame calls that returned, over every match of this component.
        public int frames { get; private set; }
        public Camera matchCamera { get; private set; }
        /// The text of the error that stopped the start of a match; null while no start failed.
        public string startError { get; private set; }
        /// The Debug.LogError calls made by this component.
        public int loggedErrors { get; private set; }

        private readonly HashSet<string> viewsOff = new HashSet<string>();
        private Func<double> clock;
        /// True: the simulation runs on a SimThread (a real clock); false: in the frame (a test clock).
        private bool threaded;
        private MatchInputSource inputSource;
        private InputReader reader;
        private InputFrame inputFrame;
        private RenderTexture target;
        private GameObject root;
        private GameObject cameraObject;
        private GameObject sunObject;

        private TerrainView terrainView;
        private FogView fogView;
        private EntityViews entityViews;
        private ResourceViews resourceViews;
        private PointViews pointViews;
        private OverlayView overlayView;
        private HudView hudView;
        private PropsView propsView;
        /// The city plan of the map (null for a map that is not a city) and the city in place of the props.
        private CityLayout cityLayout;
        private CityView cityView;
        /// The look of the map past what the simulation knows (crags, skirt, roads); made with the terrain view.
        private MapShape mapShape;
        /// The haze of the land past the map edge, the camera background and the scene fog: one colour, so the
        /// world fades out instead of ending in a black void.
        private static readonly Color HAZE = new Color(0.74f, 0.76f, 0.76f);
        private FxView fxView;
        private PlacementView placementView;
        private MatchAudio matchAudio;
        private SuperweaponViews superweaponViews;
        private PowerViews powerViews;
        private GameObject lookVolume;
        private UnityEngine.Rendering.VolumeProfile lookProfile;
        private double lastFrameMs = -1;

        private void Start()
        {
            try
            {
                MatchConfig config = options != null && options.config != null
                    ? options.config
                    : MatchConfig.Create(seed, map, watch, speed, null, resourcePercent, InspectorFactions(), superweapons);
                threaded = options == null || options.clockMs == null;
                clock = threaded ? new Func<double>(ClockMs) : options.clockMs;
                target = options != null ? options.target : null;
                inputSource = options != null ? options.input : null;

                root = MakeChild(ROOT_NAME);

                cameraObject = MakeChild(CAMERA_NAME);
                matchCamera = cameraObject.AddComponent<Camera>();
                matchCamera.clearFlags = CameraClearFlags.SolidColor;
                matchCamera.backgroundColor = HAZE;
                RenderSettings.fog = true;
                RenderSettings.fogMode = FogMode.Linear;
                RenderSettings.fogColor = HAZE;
                // Aerial haze: the far side of the view grows paler and bluer, so the land has depth (a third of the
                // way to the haze colour at the far edge of the watch view).
                RenderSettings.fogStartDistance = 60f;
                RenderSettings.fogEndDistance = 470f;
                if (target != null) matchCamera.targetTexture = target;
                matchCamera.cullingMask = ~(1 << UnitIcons.ICON_LAYER);
                lookVolume = LookPost.Make(transform, matchCamera, out lookProfile);
                // With anisotropic filtering forced on (ProjectSetup), every texture gets at least 8x.
                Texture.SetGlobalAnisotropicFilteringLimits(8, 16);

                sunObject = MakeChild(SUN_NAME);
                Light sun = sunObject.AddComponent<Light>();
                sun.type = LightType.Directional;
                sun.color = LOOK_SUN_COLOR;
                // The look pass: a brighter sun and sky than the browser's start values, so the whole map reads.
                sun.intensity = (float)MatchLook.SUN_INTENSITY * LOOK_SUN_GAIN;
                sun.shadows = LightShadows.Soft;
                sun.shadowStrength = LOOK_SHADOW_STRENGTH;
                // The browser's sun direction across the ground, lowered to LOOK_SUN_ELEVATION_DEGREES.
                Vector3 across = new Vector3((float)MatchLook.SUN_DIRECTION_X, 0f, (float)MatchLook.SUN_DIRECTION_Z).normalized;
                float elevation = LOOK_SUN_ELEVATION_DEGREES * Mathf.Deg2Rad;
                Vector3 sunDirection = across * Mathf.Cos(elevation) + Vector3.down * Mathf.Sin(elevation);
                sunObject.transform.rotation = Quaternion.LookRotation(sunDirection, Vector3.up);
                // The fill: a child of the sun, so it goes with it.
                GameObject fillObject = new GameObject("Fill");
                fillObject.transform.SetParent(sunObject.transform, false);
                fillObject.transform.rotation = Quaternion.LookRotation(-across * 0.85f + Vector3.down * 0.5f, Vector3.up);
                Light fill = fillObject.AddComponent<Light>();
                fill.type = LightType.Directional;
                fill.color = LOOK_FILL_COLOR;
                fill.intensity = LOOK_FILL_INTENSITY;
                fill.shadows = LightShadows.None;

                RenderSettings.ambientMode = UnityEngine.Rendering.AmbientMode.Trilight;
                RenderSettings.ambientSkyColor = LOOK_AMBIENT_SKY;
                RenderSettings.ambientEquatorColor = LOOK_AMBIENT_EQUATOR;
                RenderSettings.ambientGroundColor = LOOK_AMBIENT_GROUND;

                // The frame for the reader, and the empty frame while the input view is off.
                inputFrame = new InputFrame();
                if (inputSource == null) reader = new InputReader();

                NewApp(config);
                if (cityLayout != null) CityLook.Apply(matchCamera, sun, fill, lookProfile);
            }
            catch (Exception error)
            {
                FailStart(error);
            }
        }

        private void Update()
        {
            if (app == null) return;
            double nowMs;
            try
            {
                nowMs = clock();
            }
            catch (Exception error)
            {
                StopMatch("the clock threw", error);
                return;
            }
            InputFrame input = ReadInput();
            FrameOutput output;
            try
            {
                output = app.Frame(input, nowMs);
            }
            catch (Exception error)
            {
                StopMatch("MatchApp.Frame threw", error);
                return;
            }
            lastOutput = output;
            frames++;
            if (frames == 30 && inputSource == null)
            {
                // What live play renders at, to compare with the round's pictures (1920 x 1080, MSAA 4).
                Debug.Log("MatchBoot: live view " + matchCamera.pixelWidth + " x " + matchCamera.pixelHeight + " px, screen "
                    + Screen.width + " x " + Screen.height + ", MSAA " + QualitySettings.antiAliasing + "/" + UnityEngine.Rendering.GraphicsSettings.currentRenderPipeline?.name
                    + ", quality " + QualitySettings.names[QualitySettings.GetQualityLevel()] + ", dpi " + Screen.dpi);
            }
            if (inputSource == null)
            {
                try
                {
                    // The cursor is drawn at the frame's own pointer point: the one that the click and the hover ring pick at.
                    if (input.pointerInside && input.focused) MatchCursors.Show(app.CursorKind(input.pointerX, input.pointerY, input.ctrl || input.meta), input.pointerX, input.pointerY);
                    else MatchCursors.Hide();
                }
                catch (Exception error) { LogError("MatchBoot: the cursor failed. " + error); }
            }
            for (int i = 0; i < output.newErrors.Count; i++) LogError(output.newErrors[i].Text());

            if (Usable(VIEW_CAMERA))
            {
                try { ApplyPose(output.cameraPose); } catch (Exception error) { FailView(VIEW_CAMERA, error); }
            }
            if (Usable(VIEW_TERRAIN))
            {
                try { ApplyTerrain(output); } catch (Exception error) { FailView(VIEW_TERRAIN, error); }
            }
            if (Usable(VIEW_FOG))
            {
                try { ApplyFog(output); } catch (Exception error) { FailView(VIEW_FOG, error); }
            }
            if (Usable(VIEW_ENTITIES))
            {
                try { ApplyEntities(output); } catch (Exception error) { FailView(VIEW_ENTITIES, error); }
            }
            if (Usable(VIEW_RESOURCES))
            {
                try { ApplyResources(output); } catch (Exception error) { FailView(VIEW_RESOURCES, error); }
            }
            if (Usable(VIEW_OVERLAY))
            {
                try { ApplyOverlay(output); } catch (Exception error) { FailView(VIEW_OVERLAY, error); }
            }
            if (Usable(VIEW_PROPS))
            {
                try { ApplyProps(output); } catch (Exception error) { FailView(VIEW_PROPS, error); }
            }
            if (Usable(VIEW_FX))
            {
                try { ApplyFx(output, nowMs); } catch (Exception error) { FailView(VIEW_FX, error); }
            }
            if (sound && Usable(VIEW_SOUND))
            {
                try { ApplySound(output); } catch (Exception error) { FailView(VIEW_SOUND, error); }
            }
            if (Usable(VIEW_HUD))
            {
                try { ApplyHud(output); } catch (Exception error) { FailView(VIEW_HUD, error); }
            }
            if (Usable(VIEW_INPUT))
            {
                try { ApplyFullScreen(output); } catch (Exception error) { FailView(VIEW_INPUT, error); }
            }

            if (output.nextMatch != null) StartNextMatch(output.nextMatch);
        }

        private void OnDestroy()
        {
            if (inputSource == null) MatchCursors.Dispose();
            DisposeViews();
            if (root != null) Destroy(root);
            if (sunObject != null) Destroy(sunObject);
            if (lookVolume != null) Destroy(lookVolume);
            if (lookProfile != null) Destroy(lookProfile);
            LookModels.Dispose();
            if (cameraObject != null) Destroy(cameraObject);
            root = null;
            sunObject = null;
            cameraObject = null;
            matchCamera = null;
            DropApp();
        }

        /// The real time in ms since the first read: Stopwatch, which the sim thread may also read (no Unity API).
        private static double ClockMs()
        {
            return (System.Diagnostics.Stopwatch.GetTimestamp() - CLOCK_START) * MILLISECONDS_PER_SECOND / System.Diagnostics.Stopwatch.Frequency;
        }

        private static readonly long CLOCK_START = System.Diagnostics.Stopwatch.GetTimestamp();

        /// Ends the match: its sim thread stops and is joined.
        private void DropApp()
        {
            MatchApp old = app;
            app = null;
            if (old != null) old.Dispose();
        }

        private GameObject MakeChild(string name)
        {
            GameObject child = new GameObject(name);
            child.transform.SetParent(transform, false);
            return child;
        }

        /// The pixel size that the camera draws: the target's size when there is a target, else the camera's.
        private int PixelWidth()
        {
            return target != null ? target.width : matchCamera.pixelWidth;
        }

        private int PixelHeight()
        {
            return target != null ? target.height : matchCamera.pixelHeight;
        }

        /// Makes the MatchApp of `config` with the client width of the size that the camera draws.
        private void NewApp(MatchConfig config)
        {
            double clientWidth = InputFrame.ClientWidthOf(PixelWidth(), PixelHeight());
            app = threaded
                ? new MatchApp(config, MatchResources.ReadMapFiles(config.mapName), clientWidth, clock, runner => new SimThread(runner, clock))
                : new MatchApp(config, MatchResources.ReadMapFiles(config.mapName), clientWidth, clock);
            try
            {
                cityLayout = CityLayout.Load(config.mapName);
            }
            catch (Exception error)
            {
                cityLayout = null;
                LogError("MatchBoot: the city plan of " + config.mapName + " could not be read; the map is drawn without it. " + error);
            }
            app.ShowOverlayEffects(false); // FxView draws the effects
            // MatchApp placed the camera; the look brings it closer. A camera part that is off keeps its radius.
            try
            {
                app.camera.SetLens(LOOK_BETA_DEGREES * Math.PI / 180, LOOK_FOV_DEGREES * Math.PI / 180);
                app.camera.homeRadius = app.viewer.HasValue ? LOOK_START_RADIUS : LOOK_WATCH_RADIUS;
                app.camera.SetRadius(app.camera.homeRadius);
            }
            catch (Exception error)
            {
                LogError("MatchBoot: the look could not set the camera radius. " + error);
            }
            // The camera controls, once, at the start of the person's first match (not in tests or batch runs).
            if (app.viewer.HasValue && app.hud != null && inputSource == null && !Application.isBatchMode && TakeControlsHint()) app.hud.ShowHint(CONTROLS_HINT);
        }

        /// "Play again": the views and the root of the old match go, a new root and a new MatchApp come.
        /// The camera, the sun and the ambient light stay.
        private void StartNextMatch(MatchConfig config)
        {
            DisposeViews();
            if (root != null) Destroy(root);
            root = null;
            viewsOff.Clear();
            // The last output belongs to the old app; the input source of the new app must not see it.
            lastOutput = null;
            DropApp();
            try
            {
                root = MakeChild(ROOT_NAME);
                NewApp(config);
            }
            catch (Exception error)
            {
                FailStart(error);
            }
        }

        private void FailStart(Exception error)
        {
            DropApp();
            startError = error.ToString();
            LogError("MatchBoot: the match could not start. " + startError);
        }

        /// A fault outside every guard: the match stops, and Update does nothing more until a new MatchBoot starts.
        private void StopMatch(string what, Exception error)
        {
            LogError("MatchBoot: " + what + ", so the match stops. " + error);
            DropApp();
            if (inputSource == null) MatchCursors.Hide();
        }

        /// The input of this frame: from the source of the options, else from the reader. When the input view is
        /// off, an empty frame of the camera's pixel size.
        private InputFrame ReadInput()
        {
            if (Usable(VIEW_INPUT) && !inputBlocked)
            {
                try
                {
                    if (inputSource == null)
                    {
                        reader.Read(inputFrame, matchCamera);
                        return inputFrame;
                    }
                    InputFrame given = inputSource(app, lastOutput);
                    if (given == null)
                    {
                        throw new InvalidOperationException("MatchBoot: the input source of MatchBootOptions returned null. It must return an InputFrame.");
                    }
                    return given;
                }
                catch (Exception error)
                {
                    FailView(VIEW_INPUT, error);
                }
            }
            inputFrame.Clear();
            inputFrame.SetScreen(PixelWidth(), PixelHeight());
            return inputFrame;
        }

        /// Puts the Unity camera at `pose`. Public for the close-up picture of the play-mode tests.
        public void ApplyPose(CameraPose pose)
        {
            Vector3 eye = new Vector3((float)pose.eyeX, (float)pose.eyeY, (float)pose.eyeZ);
            Vector3 forward = new Vector3((float)pose.forwardX, (float)pose.forwardY, (float)pose.forwardZ);
            Vector3 up = new Vector3((float)pose.upX, (float)pose.upY, (float)pose.upZ);
            matchCamera.transform.SetPositionAndRotation(eye, Quaternion.LookRotation(forward, up));
            matchCamera.fieldOfView = (float)pose.fieldOfViewDegrees;
            matchCamera.aspect = (float)pose.aspect;
            matchCamera.nearClipPlane = (float)pose.near;
            matchCamera.farClipPlane = (float)pose.far;
        }

        /// The terrain is built once; its view is made in the first frame that has it and never changes.
        private void ApplyTerrain(FrameOutput output)
        {
            if (terrainView == null && output.terrain != null)
            {
                System.Diagnostics.Stopwatch watch = System.Diagnostics.Stopwatch.StartNew();
                if (mapShape == null) mapShape = new MapShape(app.map, app.ground, app.view.latest, app.unitTypes, output.resources, cityLayout);
                long shapeMs = watch.ElapsedMilliseconds;
                terrainView = new TerrainView(root.transform, output.terrain, app.map, mapShape);
                Debug.Log("[look] map shape " + shapeMs + " ms, terrain view " + (watch.ElapsedMilliseconds - shapeMs) + " ms");
            }
            if (terrainView != null) terrainView.Animate(clock() / MILLISECONDS_PER_SECOND);
        }

        private void ApplyFog(FrameOutput output)
        {
            if (fogView == null && output.fog != null)
            {
                if (output.terrain == null)
                {
                    throw new InvalidOperationException("MatchBoot: the fog view needs the terrain data, and the terrain part is off. See the first error of the part \""
                        + PartKeys.TERRAIN + "\".");
                }
                fogView = new FogView(root.transform, output.terrain, output.fog, mapShape);
            }
            if (fogView != null) fogView.Apply(output.fog);
        }

        private void ApplyEntities(FrameOutput output)
        {
            if (entityViews == null && output.units != null)
            {
                MatchFeed feed = app.feed;
                if (feed == null)
                {
                    throw new InvalidOperationException("MatchBoot: the frame has units but MatchApp.feed is null, so the entity view has no type ids.");
                }
                entityViews = new EntityViews(root.transform, feed.typeIds);
            }
            if (entityViews != null)
            {
                entityViews.Apply(output.units, output.structures, output.animationSeconds);
                app.SetStructureTops(entityViews.structureTop);
                app.SetUnitSizes(entityViews.unitRadius, entityViews.unitHeight);
            }
        }

        private void ApplyResources(FrameOutput output)
        {
            if (resourceViews == null && output.resources != null) resourceViews = new ResourceViews(root.transform, cityLayout != null);
            if (resourceViews != null) resourceViews.Apply(output.resources);
            if (pointViews == null && output.points != null && output.points.count > 0) pointViews = new PointViews(root.transform);
            if (pointViews != null)
            {
                pointViews.Apply(output.points);
                pointViews.ShowSeeps(app.seeps, app.ground);
            }
        }

        private void ApplyOverlay(FrameOutput output)
        {
            if (overlayView == null && output.overlay != null) overlayView = new OverlayView(root.transform, output.overlay);
            if (overlayView != null) overlayView.Apply(output.overlay);
            // The see-through building while placing (the overlay draws its footprint and the build range).
            if (placementView == null && app.controller != null && app.feed != null) placementView = new PlacementView(root.transform, app.feed.typeIds);
            if (placementView != null) placementView.Apply(app.controller.mode, app.ground);
        }

        /// The props stand on the map of this match; they are made once, in the first frame.
        private void ApplyProps(FrameOutput output)
        {
            if (cityLayout != null)
            {
                if (cityView == null && output.terrain != null)
                {
                    if (mapShape == null) mapShape = new MapShape(app.map, app.ground, app.view.latest, app.unitTypes, output.resources, cityLayout);
                    System.Diagnostics.Stopwatch cityWatch = System.Diagnostics.Stopwatch.StartNew();
                    cityView = new CityView(root.transform, mapShape);
                    Debug.Log("[look] city view " + cityWatch.ElapsedMilliseconds + " ms, " + cityView.count + " pieces, " + cityView.boxes + " boxes");
                }
                return;
            }
            if (propsView == null && output.terrain != null)
            {
                if (mapShape == null) mapShape = new MapShape(app.map, app.ground, app.view.latest, app.unitTypes, output.resources, cityLayout);
                System.Diagnostics.Stopwatch watch = System.Diagnostics.Stopwatch.StartNew();
                propsView = new PropsView(root.transform, mapShape);
                Debug.Log("[look] props view " + watch.ElapsedMilliseconds + " ms, " + propsView.count + " props, " + propsView.chimneys.Count + " smokestacks");
            }
            if (propsView != null) propsView.Apply(app.sight, matchCamera);
        }

        private void ApplyFx(FrameOutput output, double nowMs)
        {
            if (fxView == null) fxView = new FxView(root.transform, app.ground);
            float dt = lastFrameMs < 0 ? 0f : (float)((nowMs - lastFrameMs) / MILLISECONDS_PER_SECOND);
            lastFrameMs = nowMs;
            fxView.Apply(output, matchCamera, dt);
            // The superweapon animations (slice 10) draw into the same FxView.
            if (superweaponViews == null) superweaponViews = new SuperweaponViews();
            superweaponViews.Apply(app.view.latest, entityViews, fxView, app.ground, dt);
            // The rank power effects (slice 9) too.
            if (powerViews == null) powerViews = new PowerViews();
            powerViews.Apply(app.view.latest, fxView, app.ground);
            if (propsView != null) fxView.Chimneys(propsView.chimneys, propsView.Shown, dt);
        }

        private void ApplySound(FrameOutput output)
        {
            if (matchAudio == null) matchAudio = new MatchAudio(SoundPlayer.Shared, matchCamera, app.unitTypes, Rts.Data.MatchDataModule.MATCH_DATA.damageTypes);
            if (fxView != null && fxView.shotSound == null)
            {
                fxView.shotSound = matchAudio.Shot;
                fxView.impactSound = matchAudio.Impact;
                fxView.blastSound = matchAudio.Blast;
            }
            matchAudio.Apply(output);
        }

        private void ApplyHud(FrameOutput output)
        {
            if (hudView == null && output.hud != null && hud) hudView = new HudView(root.transform, matchCamera);
            if (hudView != null) hudView.Apply(hud ? output.hud : null);
        }

        private void ApplyFullScreen(FrameOutput output)
        {
            if (output.toggleFullScreen) Screen.fullScreen = !Screen.fullScreen;
        }

        private bool Usable(string view)
        {
            return !viewsOff.Contains(view);
        }

        /// Switches the view off for this match, logs the error, removes what the view drew,
        /// and gives the error to the app for the status line.
        private void FailView(string view, Exception error)
        {
            viewsOff.Add(view);
            LogError("[" + view + "] " + error);
            DisposeViewOf(view);
            app.ReportDisplayError(view, error.ToString());
        }

        /// Disposes every view that exists. A Dispose that throws is logged, and the others still run.
        private void DisposeViews()
        {
            DisposeViewOf(VIEW_TERRAIN);
            DisposeViewOf(VIEW_FOG);
            DisposeViewOf(VIEW_ENTITIES);
            DisposeViewOf(VIEW_RESOURCES);
            DisposeViewOf(VIEW_OVERLAY);
            DisposeViewOf(VIEW_HUD);
            DisposeViewOf(VIEW_PROPS);
            DisposeViewOf(VIEW_FX);
            DisposeViewOf(VIEW_SOUND);
        }

        /// Disposes the view of one key when it exists. The keys view.camera and view.input have no view object.
        private void DisposeViewOf(string view)
        {
            switch (view)
            {
                case VIEW_TERRAIN:
                    if (terrainView != null) DisposeView(view, terrainView.Dispose);
                    terrainView = null;
                    mapShape = null;
                    break;
                case VIEW_FOG:
                    if (fogView != null) DisposeView(view, fogView.Dispose);
                    fogView = null;
                    break;
                case VIEW_ENTITIES:
                    if (entityViews != null) DisposeView(view, entityViews.Dispose);
                    entityViews = null;
                    break;
                case VIEW_RESOURCES:
                    if (resourceViews != null) DisposeView(view, resourceViews.Dispose);
                    resourceViews = null;
                    if (pointViews != null) DisposeView(view, pointViews.Dispose);
                    pointViews = null;
                    break;
                case VIEW_OVERLAY:
                    if (overlayView != null) DisposeView(view, overlayView.Dispose);
                    overlayView = null;
                    if (placementView != null) DisposeView(view, placementView.Dispose);
                    placementView = null;
                    break;
                case VIEW_PROPS:
                    if (propsView != null) DisposeView(view, propsView.Dispose);
                    propsView = null;
                    if (cityView != null) DisposeView(view, cityView.Dispose);
                    cityView = null;
                    break;
                case VIEW_SOUND:
                    if (matchAudio != null) DisposeView(view, matchAudio.Dispose);
                    matchAudio = null;
                    if (fxView != null) fxView.shotSound = null;
                    break;
                case VIEW_FX:
                    if (superweaponViews != null) superweaponViews.Dispose();
                    superweaponViews = null;
                    powerViews = null;
                    if (fxView != null) DisposeView(view, fxView.Dispose);
                    fxView = null;
                    lastFrameMs = -1;
                    break;
                case VIEW_HUD:
                    if (hudView != null) DisposeView(view, hudView.Dispose);
                    hudView = null;
                    break;
            }
        }

        private void DisposeView(string view, Action dispose)
        {
            try
            {
                dispose();
            }
            catch (Exception error)
            {
                LogError("[" + view + "] Dispose threw. " + error);
            }
        }

        private void LogError(string text)
        {
            Debug.LogError(text);
            loggedErrors++;
        }
    }
}
