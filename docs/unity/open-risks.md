# Unity calls that no page confirms: what the first test round will show

Date: 2026-12-08. This list comes from a read of `Game/`, `Editor/`, `Tests/Editor/` and `Tests/Play/` against the API declarations of `dotnet/UnityStubs/` and the pages of Unity's documentation listed at the end. Read it before you read the report of a test round ([README.md](README.md)): it says what each fault looks like. "Decision N" is a decision of [match-decisions.md](match-decisions.md). When a test round settles an entry, write under the title of the entry what the round showed and in which round. Keep the entry and its number: other files cite the numbers.

Order: by how much of the match depends on the call. A fault high in the list hides the ones below it (for example, no picture means no visual check). Each entry says what the page does say, what it does not, and what the round shows if the guess is wrong. "PT" = `Tests/Play/PlayMatchTests.cs`, "step" = a `BatchEntry` step file under `unity/Report/steps/`.

## A. Everything depends on these

1. **URP standard render request into an sRGB target, then `ReadPixels`** (`Game/FrameCapture.cs`).
   - Page: `RenderPipeline.SubmitRenderRequest` renders "to the render destination specified in the RequestData"; URP supports `StandardRequest` "only for Base Cameras". `ReadPixels`: "The render target and the texture must use the same format"; origin lower left.
   - Not on a page: that `new Texture2D(w, h, RGBA32, false, false).graphicsFormat` is `R8G8B8A8_SRGB` (the code compares it and throws); that the request honours `msaaSamples = 1` and depth 24; that the camera's own `targetTexture` (also set in the tests) does not interfere; how the request treats the HUD canvas (see 8).
   - If wrong: every `Picture` call throws `FrameCapture.WritePng: the read-back texture has the format ...` or `... does not support a standard render request`. All three play tests fail at their first picture; `watch-start.png` is missing.

2. **`Camera.pixelWidth` / `pixelHeight` follow `Camera.targetTexture`** (`MatchBoot.PixelWidth` without a target, `InputReader`, PT `CheckCameraSize`, `FrameCapture` aspect check, PT projection scale).
   - Page: "How wide is the camera in pixels" (viewport); `targetTexture` is not named.
   - If wrong: PT throws at start `the match camera draws <W> x <H> pixels into the 1920 x 1080 target` (W x H = the Game view). All play tests stop before any picture. Without a target (menu play) the screen size is used, so the menu match is not affected.

3. **`Time.realtimeSinceStartupAsDouble` advances inside one frame** (the max-speed budget of `MatchRunner`, decision 24; watched match of PT test 1).
   - Page: the property is documented; the design took from it that the value changes within a frame.
   - If wrong: at speed max the runner sees no time pass, so one wake runs no tick or never stops. Test 1 either hits `WATCH_MAX_FRAMES` with a low tick, or the editor hangs until the 15-minute `Timeout`.

4. **Material assets: `Shader.Find("Universal Render Pipeline/Lit")`, `Sprites/Default`, and the property names `_BaseColor`, `_Smoothness`, `_Color`** (`Editor/MatchAssets.cs`, decision 55).
   - Page: `Material.HasProperty` exists; no page names these properties.
   - If wrong: step `match` fails with `the shader "..." has no property _BaseColor (material Ground)` (or `_Smoothness`, `_Color`), or `the shader "..." was not found`. No materials means `MatchResources.LoadMaterial` throws in play mode: terrain, fog, entities, resources and overlay parts are off from frame 0, and every play test fails on logged errors.

5. **`Resources.Load` finds assets that the same editor session just wrote under `Assets/Rts/Generated/Resources/`** (`MatchResources.LoadPrefab`, `LoadMaterial`).
   - Page: the path rules (relative to a `Resources` folder, no extension, forward slashes) and "returns null when not found". It says nothing about assets created in the same session before a refresh.
   - If wrong: `MatchResources: there is no prefab for the type ...` or `there is no material ...` in the first frame; the entity or terrain view switches off; the play tests fail on logged errors. A second run of the round passes, which points to this cause.

## B. The picture is wrong but the tests may pass

6. **`Material.mainTexture` on URP Lit sets the base map** (`TerrainView`, `FogView`).
   - Page: `mainTexture` is "the texture named `_MainTex` or marked `[MainTexture]`". That URP Lit marks `_BaseMap` with `[MainTexture]` is not on a Unity page.
   - If wrong: the ground is plain white (Ground) and the fog sheet is plain white or transparent; no error is logged. Visible in every picture.

7. **`Texture2D.SetPixelData` row order: row 0 of the data is the bottom row** (terrain colour texture, fog texels, minimap).
   - Page: the data size and format must match; the row order is not stated.
   - If wrong: the ground colours and the fog are mirrored along z against the height mesh (lakes and cliffs painted in the wrong place, fog holes away from the units); the minimap is upside down. Compare `watch-start.png` with the browser build's picture of the same seed.

8. **HUD canvas size and scale in "screen space, camera" while drawing into a render target** (`HudView`, `FrameCapture`).
   - Page: `updateRectTransformForStandalone` applies to "a manual Camera.Render call"; the render request is not named. `CanvasScaler.matchWidthOrHeight` refers to "the current screen resolution". `Canvas.ForceUpdateCanvases` is documented.
   - If wrong: in the PNGs the HUD is laid out for the Game view size, not 1920 x 1080: panels too large, too small or cut off; the minimap is out of place. Hit tests stay right (Rts.Run does them), so the scripted test can still pass while the picture is wrong.

9. **Render order of the overlay against the HUD** (fog queue 2900, overlay queue 2950, set below the UI shader's queue; match-decisions, last section).
   - Page: transparent sorting is by render queue before distance (sortingcriteria). The queue of the built-in UI material (taken to be 3000) is not on an opened page.
   - If wrong: rings, bars and markers show on top of the panels and the minimap where they overlap. No error. Look at the bottom panels in `scripted-tick-000900.png`.

10. **`Sprites/Default` on a `MeshRenderer` with vertex colours under URP** (fog, overlay; decision 84).
    - Page: none (built-in shader source only; URP draws a pass without `LightMode` as `SRPDefaultUnlit`, page opened by the ground group).
    - If wrong: fog and overlay are invisible or magenta. Fog: the whole map shows with no fog; overlay: no rings, bars or ghost. The overlay mesh has zero UVs, so the shader samples its default white texture; if the default is not white, every overlay quad is tinted.

11. **Linear-space colours: `Canvas.vertexColorAlwaysGammaSpace`, `Material.SetColor` with sRGB values, vertex colours as linear bytes (decision 57)**.
    - Page: `vertexColorAlwaysGammaSpace` keeps vertex colours in gamma space for the built-in UI shaders. Whether `SetColor` converts sRGB input is not stated on an opened page.
    - If wrong: HUD text and panels too dark or washed out; slabs, water and crystals a shade off the browser build. No error.

12. **`Image` with a null sprite draws a plain rectangle of its colour** (`HudView`, every panel and button).
    - Page: the Image page does not describe a null sprite.
    - If wrong: the HUD shows text with no panels or buttons behind it. No error.

13. **`RawImage.uvRect` with a negative height flips the picture** (`HudView` minimap, `new Rect(0, 1, 1, -1)`).
    - Page: `uvRect` is "UV rectangle used by the texture"; negative sizes are not described.
    - If wrong: the minimap is upside down or empty. With item 7 also wrong, the two flips cancel.

14. **`Font.CreateDynamicFontFromOSFont(string[], int)` in the editor on the test machine** (`HudView`, decision 44).
    - Page: the first installed font of the list that has the character is used; nothing on a missing font.
    - If wrong: `HudStyle.PickFonts` throws when none of Arial, Helvetica, Liberation Sans, DejaVu Sans, Noto Sans is installed: the hud view is off, the error is logged, all play tests fail. If the font is made but has no glyphs, the HUD shows boxes with no text.

15. **Ground winding: clockwise from above is the front face** (`TerrainData.indices` swaps two indices; decision 58).
    - Page: the mesh manual (opened for the design of the ground) says Unity's front faces are clockwise.
    - If wrong: the ground and the water are culled: only the surround colour, units floating over nothing.

16. **Legacy clips on the Animation of a prefab: `AddClip`, `Play`, `CrossFade`, `this[name]`, `speed = 0`, `time` set each frame** (`EntityViews`).
    - Page: `Play` finds only clips marked Legacy; `CrossFade` and `AnimationState` members are documented; speed 0 and setting `time` while playing are not described.
    - If wrong: units stand in the bind pose or play at the import speed, out of step with the feed. No error, unless `Play` cannot find a clip (then nothing plays). Compare two pictures of the scripted test.

17. **`Quaternion` product order and `Transform.InverseTransformDirection` for the turret** (`EntityViews.PlaceUnit`).
    - Page: `operator *` does not state the order of the product.
    - If wrong: tank turrets point the wrong way while the body turns. Visible in pictures only.

18. **`Material(Material)` copy and `renderQueue` set at run time** (`MatchResources.CopyMaterial`, decision 56).
    - Page: the copy takes "all properties"; the render queue is not named.
    - If wrong: the code sets the queue on the copy anyway. The step file `match.json` shows the queue read back from each asset; a value other than 2900 / 2950 for Fog / Overlay means the pipeline changed it.

19. **Camera background and lights under URP: `Camera.clearFlags = SolidColor`, `backgroundColor`, `Light.shadows = Soft`, `RenderSettings.ambientMode = Trilight`** (`MatchBoot`).
    - Page: each member is documented for the engine; their use by URP is not stated.
    - If wrong: a sky box instead of the dark surround, no shadows, or flat ambient light. No error.

20. **16-bit index buffer for 65,536 overlay vertices** (`OverlayView`, `QuadBatch.MAX_VERTICES = 65536`; the default index format is not set).
    - Page: `SetIndices` is documented; the limit of the default format is not on an opened page.
    - If wrong: only when the batch fills up (large battles): Unity logs an index error and the overlay view switches off.

## C. Input (menu play only; the play tests use input sources)

21. **`Mouse.position` is in pixels with the origin at the bottom left, in the same space as `Camera.pixelWidth`** (`InputReader`, `InputFrame.SetPointerFromScreen`).
    - Page: "window space"; the origin and pixels versus points are not stated.
    - If wrong: clicks land at the mirrored y, or at half or double the position on a high-density display. Seen only in menu play (`Rts > Play Match`).
    - On a Mac with a high-density display this item decides the whole of menu play. With points against pixels, everything that uses the pointer is wrong in the same way: clicks, the drag box, the hover of the buttons and the edge pan all land at half the distance from the bottom left corner, and only that quarter of the view answers. Unity's page of the Game view names the option "Low Resolution Aspect Ratios" (it needs a chosen aspect): if the fault goes away when the option is turned on, this item is the cause. Say in the report of the fault whether the option was on.

22. **`Mouse.scroll.y` is 1 per notch with positive = away from the user** (`InputFrame.SetWheelFromScroll`).
    - Page: the Mouse page gives no unit or sign (the InputSettings page gives the -1..1 default range).
    - If wrong: the wheel zooms the wrong way, or one notch zooms by a fraction of a step.
    - On a Mac the setting "natural scrolling" of the system turns the direction for every program, the browser build included. Compare the direction with the browser build on the same machine before you call it a fault.
    - A trackpad and a mouse with a touch surface send many small values, and more after the fingers lift. The code takes at most one notch per frame, so a fast swipe can zoom from one end to the other in a fraction of a second. No page gives the size of these values: the zoom speed on a trackpad is not known before a person tries it.

23. **`Keyboard.this[Key]` for every key of `InputReader.KEYS`, and `wasPressedThisFrame` on the first read** (`InputReader`).
    - Page: the indexer throws `ArgumentOutOfRangeException` for a key that is not valid; the first read may miss fast presses. All 106 names exist on the Key page (checked).
    - If wrong: a keyboard layout without one of the keys makes the indexer throw; the input view switches off with the error logged. The first frame may miss a key.

24. **`Screen.fullScreen` toggle** (`MatchBoot.ApplyFullScreen`). In the editor and in batch mode it may do nothing. No test uses it.

## D. Editor steps

25. **`new EditorBuildSettingsScene(string, bool)`** (`MatchAssets.BuildList`). The class page lists no constructor; the example of `EditorBuildSettings.scenes` calls it. If it does not exist, the editor assembly does not compile: the first step of the round fails with error CS1729 in `MatchAssets.cs`. The save of the build list to disk is not described on a page; `AssetDatabase.SaveAssets` is called for it. If not saved, `ProjectSettings/EditorBuildSettings.asset` keeps the old first scene: `match.json` reports the first build scene.

26. **`EditorApplication.EnterPlaymode()` right after `EditorSceneManager.OpenScene`** (menu `Rts > Play Match`). The page does not say when play mode starts. If the scene is not yet the active one, play mode opens the old scene: no match starts.

27. **`Object.Destroy(Object)` with one argument.** The page shows only `Destroy(Object obj, float t)`; its examples call one argument. The stub declares `float t = 0f`. No compile risk: Unity compiles the one-argument call. `EntityViews.RemoveOld` relies on destruction after `Update` and before rendering; this review did not confirm that sentence on the page. If wrong: a removed unit shows for one more frame. No test sees it.

28. **`[Timeout]` on `[UnityTest]` and the framework's default limit.** No page gives the default limit. If the default is lower and `Timeout` is not honoured, test 1 and 2 stop early: the states file says `the test framework stopped the test before its end, for example at its time limit; see the result file`.

29. **`UnityEditor.ShaderUtil.allowAsyncCompilation = false`** (PT `[SetUp]`). If shaders still compile in the background in batch mode, the first picture of a test shows cyan placeholder shading. Compare `watch-start.png` with `watch-end.png`.

30. **`LogAssert.ignoreFailingMessages = true` holds for the running test only** (PT, first statement of each test's drive). No page of the Test Framework 1.6 says how long the setting lasts. The tests need it so that a logged error of one part does not stop the match: they count the error logs themselves and fail at the end. If the framework ignores the setting there, the first error log stops the test; the tear-down still writes the states file with the fault.

31. **`Application.logMessageReceivedThreaded` counts every error log of the editor while a test runs** (PT). An error log that does not come from the match (the editor, a package) fails the test with `N error(s) were logged`. The result file of the play-mode run names the log.

32. **Shadows at every zoom** (`ProjectSetup`: the pipeline asset gets a shadow distance of 200 and 4 cascades). The page of the pipeline asset measures the distance from the camera. At the largest radius (95) the far corners of a 16:9 picture are about 194 away; a wider picture loses the shadows in its far corners. Look at the far edge of `watch-start.png`.

33. **The packages** (`unity/Packages/manifest.json`). Checked on Unity's package registry on 2026-12-08: `com.unity.cloud.gltfast` 6.21.0 and `com.unity.inputsystem` 1.20.1 exist. The render pipeline 17.3.0, the UI package 2.0.0 and the test framework 1.6.0 are not on the registry: they come with the editor, and the editor decides their version. If the step `open` fails on a package, its error names the package and the version that the editor wants.

## E. The machine

34. **A display that sleeps, or a locked screen, while a step draws** (the steps `shot` and `playtests`; macOS). On a Mac the round holds off the sleep of the system, not of the display (`tools/unity/run.mjs`, `keepAwake`).
    - Page: none says whether the editor in batch mode draws into a render target while the display sleeps or the screen is locked.
    - If wrong: the pictures from that moment on are black or missing, or the step waits until its time limit. The time of the step in the report tells when. Then run the round again and keep the display on.

## Pages opened in this review (Unity 6.3 script reference unless named)

`object/destroy`, `unityeditor/editorbuildsettingsscene`, `unityeditor/editorbuildsettings/scenes`, `mesh/setindices`, `mesh/setvertices`, `mesh/setuvs`, `mesh/setcolors`, `mesh/clear`, `texture2d/setpixeldata`, `texture2d/ctor`, `texture2d/readpixels`, `texture2d/apply`, `rendertexturedescriptor/ctor`, `canvas`, `canvas/updaterecttransformforstandalone`, `canvas/vertexcoloralwaysgammaspace`, `standalonerenderresize`, `rendering/renderpipeline/submitrenderrequest`, `rendering/renderpipeline/supportsrenderrequest`, `rendering/renderpipeline/standardrequest`, `rendering/graphicssettings/currentrenderpipeline`, `font/createdynamicfontfromosfont`, `animation/play`, `animation/crossfade`, `animationstate`, `unityeditor/scenemanagement/editorscenemanager/savescene`, `unityeditor/editorapplication/enterplaymode`, `camera/pixelwidth`, `light/shadows`, `light/shadowstrength`, `resources/load`, `material/ctor`, `object/instantiate`; uGUI 2.0: `Graphic`, `Image`, `RawImage`, `Text`, `CanvasScaler`, `CanvasScaler.ScaleMode`, `CanvasScaler.ScreenMatchMode`; Input System 1.20: `Keyboard`, `Mouse`, `Pointer`, `Key`, `Controls.ButtonControl`, `InputControl-1`; Test Framework 1.6: `UnityTestAttribute`, `UnityTearDownAttribute`, `LogAssert`, namespace `UnityEngine.TestTools`; manual: `workflow-create-test-assembly`, `edit-mode-vs-play-mode-tests`.

For the items 21, 22 and 34 (2026-12-08): the manual page of the Game view (`unity-editor/editor-windows-views-reference/game-view`: "Play Maximized", "Low Resolution Aspect Ratios", and that the play mode settings of the view cannot change in play mode), the page of the Input System's `Key` (keys are named by their place on a US keyboard), and the manual page of `caffeinate` on macOS.
