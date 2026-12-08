// What a test reads from MatchApp (hand-written): the twin of PlayState and window.__play.state() of
// src/web/play-page.ts:71-87 and :447-471, plus the frame count, the errors and the intents of this build.
// Plain data: MatchApp.State() makes a new copy on every call.
using System.Collections.Generic;
using Rts.Matches;
using Rts.Play;

namespace Rts.Run
{
    public sealed class MatchState
    {
        public string status;            // as FrameOutput.status
        public int frame;                // Frame calls done
        public int tick;                 // view.latest.tick
        public bool over;                // view.latest.over
        public MatchResult result;       // null until the runner reported the end
        public int? viewer;              // MatchConfig.HUMAN_PLAYER, or null in watch mode
        public int? sightViewer;         // sight.viewer: null in watch mode and with fog off
        public int speed;                // view.speed: 1, 2, 4, 8 or ProtocolModule.SPEED_MAX
        public bool paused;              // the person's pause (not the start hold)
        public PlayerState[] players;    // one per player; index = player
        public SelectedEntity[] selection; // empty in watch mode
        public string selectionKind;     // "none", "units", "structure"; null in watch mode
        public Mode mode;                // controller.mode (the controller replaces it, never changes it); null in watch mode
        public CameraState camera;
        public FrameTimeStats frameTime; // null before the second frame
        public int intentsSent;          // intents that the controller sent to the runner
        public string[] partsOff;        // keys of the switched-off parts, in the order they failed
        public List<PartError> errors;   // every error so far, also those of the display driver
    }

    public sealed class PlayerState
    {
        public int credits;
        public int units;      // HudModelModule.PlayerStats_(...).units
        public int structures;
        public bool defeated;
        public int rejected;   // snapshot.rejected[player]
    }

    public sealed class SelectedEntity
    {
        public int id;
        public uint serial;
        public string type;    // UnitTypeDef.id
        public double x;       // world units: ConvertModule.ToWorld(snapshot.x[row]) of the latest snapshot
        public double z;       // world units: ConvertModule.ToWorld(snapshot.y[row])
    }

    public sealed class CameraState
    {
        public double x;       // camera.target.x, world units
        public double z;       // camera.target.z
        public double radius;  // the match camera's radius, world units
    }
}
