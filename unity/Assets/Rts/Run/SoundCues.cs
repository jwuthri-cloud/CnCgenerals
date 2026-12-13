// The sound cues of the match that come from the play layer (docs/audio/sound-shortlist.md). Hand-written, pure:
// it reads snapshots, intents, notices and the selection, never the simulation, and plays nothing. The view layer
// (Rts.Game.MatchAudio) plays FrameOutput.sounds. Weapon fire, impacts and explosions are cued by the view layer
// itself (Rts.Game.FxView), where the shots are drawn, so that a flash and its sound go together.
using System.Collections.Generic;
using Rts.Matches;
using Rts.Play;
using Rts.Sim;

namespace Rts.Run
{
    /// Every sound of the game. The view layer keeps one clip set per cue.
    public enum SoundCue
    {
        // Weapons, by damage type of the match data (bullet, cannon, rocket, blast, flak).
        FireBullet, FireCannon, FireRocket, FireBlast, FireFlak,
        ImpactBullet, ImpactShell,
        ExplodeSmall, ExplodeLarge,
        // Buildings and production.
        BuildStart, BuildDone, UnitReady, ResearchDone,
        // Acknowledgements: short and wordless.
        Select, AckMove, AckAttack,
        // Interface and alerts.
        Click, Denied, LowPower, PointTaken, PointLost, Victory, Defeat,
        // Loops.
        Wind, Music,
    }

    public sealed class SoundCues
    {
        /// The cues of this frame, in the order they happened. Cleared by BeginFrame.
        public readonly List<SoundCue> cues = new List<SoundCue>();

        private readonly UnitTypeDef[] unitTypes;
        private readonly int? viewer;
        private readonly EntityRef scratch = new EntityRef();
        private EntityRef[] lastSelection;

        public SoundCues(UnitTypeDef[] unitTypes, int? viewer)
        {
            if (unitTypes == null) throw new SimException("sound cues: unitTypes is null");
            this.unitTypes = unitTypes;
            this.viewer = viewer;
        }

        public void BeginFrame()
        {
            cues.Clear();
        }

        /// Call after MatchView.Push. Cues of the viewer only: a spectator hears no base cues.
        public void OnSnapshot(MatchView view)
        {
            if (view == null) throw new SimException("sound cues: OnSnapshot needs a view");
            Snapshot before = view.previous;
            Snapshot now = view.latest;
            if (before == null || now == null || viewer == null) return;
            int me = viewer.Value;
            for (int row = 0; row < now.count; row++)
            {
                if (now.owner[row] != me) continue;
                scratch.id = now.id[row];
                scratch.serial = now.serial[row];
                int old = RowIn(before, scratch);
                bool structure = TypeOf(now, row).structure != null;
                if (old < 0)
                {
                    if (!structure) Add(SoundCue.UnitReady);
                    else if (now.constructionLeft[row] > 0) Add(SoundCue.BuildStart);
                }
                else if (structure && before.constructionLeft[old] > 0 && now.constructionLeft[row] == 0)
                {
                    Add(SoundCue.BuildDone);
                }
            }
            if (now.upgrades != null && before.upgrades != null && now.upgrades.Length == before.upgrades.Length && now.credits.Length > 0)
            {
                int perPlayer = now.upgrades.Length / now.credits.Length;
                for (int u = me * perPlayer; u < (me + 1) * perPlayer && u < now.upgrades.Length; u++)
                {
                    if (before.upgrades[u] != UpgradesModule.RESEARCH_DONE && now.upgrades[u] == UpgradesModule.RESEARCH_DONE) Add(SoundCue.ResearchDone);
                }
            }
            if (now.power != null && before.power != null)
            {
                // Field 3: the effective level (POWER_NORMAL, POWER_SHORT, POWER_BLACKOUT).
                int at = me * ProtocolModule.POWER_FIELDS + 3;
                if (at < now.power.Length && at < before.power.Length && now.power[at] > ConstantsModule.POWER_NORMAL && now.power[at] > before.power[at])
                {
                    Add(SoundCue.LowPower);
                }
            }
            if (now.points != null && before.points != null && now.points.Length == before.points.Length)
            {
                // Field 3: the owner, -1 = neutral.
                for (int at = 3; at < now.points.Length; at += ProtocolModule.POINT_FIELDS)
                {
                    if (now.points[at] == before.points[at]) continue;
                    if (now.points[at] == me) Add(SoundCue.PointTaken);
                    else if (before.points[at] == me) Add(SoundCue.PointLost);
                }
            }
        }

        /// An order of the viewer that went to the runner.
        public void OnIntent(PlayerIntent intent)
        {
            if (intent == null) return;
            switch (intent.type)
            {
                case "move":
                case "capture":
                case "rally":
                case "stop":
                case "hold":
                case "guard":
                case "patrol":
                    Add(SoundCue.AckMove);
                    break;
                case "waypoint":
                    Add(intent.order == ConstantsModule.WAYPOINT_ATTACK || intent.order == ConstantsModule.WAYPOINT_ATTACK_MOVE ? SoundCue.AckAttack : SoundCue.AckMove);
                    break;
                case "attackMove":
                case "fire":
                case "attack":
                case "attackGround":
                    Add(SoundCue.AckAttack);
                    break;
                // "build": the construction start comes with the snapshot that has the new structure. "train" and
                // "cancel": the HUD press already clicked.
            }
        }

        /// A notice of the controller: "rejected" or "cannot-place".
        public void OnNotice(string notice)
        {
            Add(SoundCue.Denied);
        }

        /// The controller's selection after this frame's input; a new non-empty selection chirps.
        public void OnSelection(EntityRef[] selection)
        {
            if (selection == lastSelection) return;
            bool grew = selection != null && selection.Length > 0 && !Same(selection, lastSelection);
            lastSelection = selection;
            if (grew) Add(SoundCue.Select);
        }

        /// A press of an enabled HUD button (enabled = true), or of a disabled one (false).
        public void OnHudPress(bool enabled)
        {
            Add(enabled ? SoundCue.Click : SoundCue.Denied);
        }

        /// The end of the match: victory or defeat for a player, the victory sting for a spectator with a winner.
        public void OnEnd(MatchResult result)
        {
            if (result == null) return;
            bool won = viewer == null ? result.winner != null : result.winner == viewer;
            Add(won ? SoundCue.Victory : SoundCue.Defeat);
        }

        private void Add(SoundCue cue)
        {
            cues.Add(cue);
        }

        private UnitTypeDef TypeOf(Snapshot snapshot, int row)
        {
            int t = snapshot.typeIndex[row];
            if (t >= unitTypes.Length) throw new SimException("sound cues: row " + row + " has unknown type index " + t);
            return unitTypes[t];
        }

        // ponytail: linear scan, O(rows^2) per snapshot; a few hundred rows at 10 snapshots/s is cheap. Use a key map if it shows in the profiler.
        private static int RowIn(Snapshot snapshot, EntityRef entity)
        {
            for (int row = 0; row < snapshot.count; row++)
            {
                if (snapshot.id[row] == entity.id && snapshot.serial[row] == entity.serial) return row;
            }
            return -1;
        }

        private static bool Same(EntityRef[] a, EntityRef[] b)
        {
            if (a == null || b == null || a.Length != b.Length) return false;
            for (int i = 0; i < a.Length; i++)
            {
                if (a[i].id != b[i].id || a[i].serial != b[i].serial) return false;
            }
            return true;
        }
    }
}
