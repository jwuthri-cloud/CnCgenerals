// What MatchApp gives the display driver after each frame, and the errors of its parts (hand-written; see
// docs/unity/unity-layer.md, sections 7.3 and 7.4). The status texts follow the page status of
// src/web/page-ui.ts and src/web/play-page.ts:278-284 and :496-502.
using System;
using System.Collections.Generic;
using Rts.Matches;

namespace Rts.Run
{
    /// The keys of the guards of MatchApp: one per piece of work that can be switched off.
    /// The display driver reports its own errors with keys that start with "view.".
    public static class PartKeys
    {
        public const string RUNNER = "runner";   // MatchRunner.Pump, MatchView.Push, Sight.Update, speed, pause, intents, probes
        public const string INPUT = "input";     // MatchInput.Update, Controller.OnSnapshot, Controller.OnProbe
        public const string CAMERA = "camera";   // MatchCamera.SetViewport, Update and WritePose
        public const string FEED = "feed";       // MatchFeed.Update
        public const string TERRAIN = "terrain"; // TerrainData, made once at start
        public const string FOG = "fog";         // FogTexture (only when the sight has a viewer)
        public const string OVERLAY = "overlay"; // Overlay: rings, ghost, markers, bars, effects
        public const string HUD = "hud";         // Hud: layout, notices, end screen
        public const string FRAMES = "frames";   // FrameTimes.Add and FrameRate
        public const string SOUND = "sound";     // SoundCues: the cues of the play layer
    }

    /// One error of one part. The part is switched off after its first error.
    public sealed class PartError
    {
        public string part;     // a PartKeys value or a "view.*" key
        public string message;  // one line
        public string detail;   // exception.ToString(), or the detail that the display driver gave
        public int frame;       // index of the frame in which it happened; -1 = in the MatchApp constructor
        public int tick;        // tick of the latest snapshot when it happened; 0 before the first snapshot

        /// "[<part>] frame <frame> tick <tick>: <detail>": the text for the log of the display driver.
        public string Text()
        {
            return "[" + part + "] frame " + frame + " tick " + tick + ": " + detail;
        }
    }

    /// One object, owned by MatchApp and overwritten by each Frame call: every reference it holds is valid until
    /// the next Frame call. A field of a part that is off is null.
    public sealed class FrameOutput
    {
        public int frame;                // index of this frame; 0 for the first Frame call
        public double clientWidth;       // client units; the client height is InputFrame.CLIENT_HEIGHT
        public int tick;                 // view.latest.tick
        public bool over;                // view.latest.over
        public MatchResult result;       // null until the runner reported the end
        public string status;            // "RUNNING", "DONE: <reason>, winner <w|none>", "ERROR: <part>: <message>"
        public readonly CameraPose cameraPose = new CameraPose(); // never null; keeps its last values when the camera is off
        public TerrainData terrain;      // the same object in every frame
        public FogTexture fog;           // the same object in every frame; null without a sight viewer
        public FeedUnits units;
        public FeedStructures structures;
        public FeedResources resources;
        public PointFeed points;         // MatchApp.points: the same object in every frame
        public double animationSeconds;  // MatchFeed.animationSeconds; 0 when the feed is off
        public QuadBatch overlay;        // Overlay.batch
        public List<DeathEvent> deaths;  // Overlay.deaths: grows during a match; null when the overlay is off
        public HudFrame hud;
        public List<SoundCue> sounds;    // SoundCues.cues of this frame; null when the sound part is off
        public bool toggleFullScreen;    // the full-screen key was pressed in this frame
        /// The errors of this frame; in frame 0 also those of the parts that failed in the constructor.
        public readonly List<PartError> newErrors = new List<PartError>();
        public MatchConfig nextMatch;    // non-null in the one frame after "Play again"
    }
}
