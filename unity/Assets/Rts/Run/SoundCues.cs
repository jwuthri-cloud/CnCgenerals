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
        BuildStart, BuildDone, ResearchDone,
        // Selection, by sound class (SoundClass). A new unit of yours plays its class's Select cue too.
        SelectInfantry, SelectVehicle, SelectTank, SelectHelicopter, SelectJet, SelectHarvester,
        SelectHQ, SelectBarracks, SelectFactory, SelectAirfield, SelectPower, SelectTech, SelectDefence, SelectSuperweapon, SelectIncome,
        // Orders, by sound class: move (move, stop, hold, guard, patrol, capture) and attack (attack, attack-move, force fire).
        MoveInfantry, MoveVehicle, MoveTank, MoveHelicopter, MoveJet, MoveHarvester,
        AttackInfantry, AttackVehicle, AttackTank, AttackHelicopter, AttackJet,
        // Interface and alerts.
        Click, Denied, LowPower, PointTaken, PointLost, Victory, Defeat,
        // Loops.
        Wind, Music,
    }

    /// What a unit type sounds like when it is selected or ordered: its role in the match data, never its id.
    public enum SoundClass
    {
        None, Infantry, Vehicle, Tank, Helicopter, Jet, Harvester,
        HQ, Barracks, Factory, Airfield, Power, Tech, Defence, Superweapon, Income,
    }

    public sealed class SoundCues
    {
        /// A selection cue of a class plays at most once in this time; a click on the same selection plays nothing.
        public const double SELECT_COOLDOWN_MS = 2500;
        /// An order cue of a class plays at most once in this time.
        public const double ORDER_COOLDOWN_MS = 1500;

        /// The cues of this frame, in the order they happened. Cleared by BeginFrame.
        public readonly List<SoundCue> cues = new List<SoundCue>();

        private readonly UnitTypeDef[] unitTypes;
        private readonly SoundClass[] classOfType;
        private readonly int? viewer;
        private readonly EntityRef scratch = new EntityRef();
        private readonly Dictionary<SoundCue, double> lastMs = new Dictionary<SoundCue, double>();
        private readonly int[] classCount = new int[System.Enum.GetValues(typeof(SoundClass)).Length];
        private EntityRef[] lastSelection;
        private Snapshot latest;
        private double nowMs;

        public SoundCues(UnitTypeDef[] unitTypes, int? viewer)
        {
            if (unitTypes == null) throw new SimException("sound cues: unitTypes is null");
            this.unitTypes = unitTypes;
            this.viewer = viewer;
            classOfType = new SoundClass[unitTypes.Length];
            for (int t = 0; t < unitTypes.Length; t++) classOfType[t] = ClassOf(unitTypes, t);
        }

        /// nowMs: the frame's display clock, for the cooldowns.
        public void BeginFrame(double nowMs)
        {
            cues.Clear();
            this.nowMs = nowMs;
        }

        /// The sound class of a unit type, from its role: what it is, trains, researches or gives.
        public static SoundClass ClassOf(UnitTypeDef[] types, int typeIndex)
        {
            UnitTypeDef type = types[typeIndex];
            StructureDef s = type.structure;
            if (s == null)
            {
                if (type.air != null) return type.air.jet ? SoundClass.Jet : SoundClass.Helicopter;
                if (type.harvester != null) return SoundClass.Harvester;
                // ponytail: no wheeled/tracked flag in the data; armour stands in (every tank and heavy track has 330+ hp,
                // every car and truck less). Add a flag to the data if a heavy wheeled unit sounds wrong.
                if (type.vehicle == true) return type.maxHp >= 330 ? SoundClass.Tank : SoundClass.Vehicle;
                return SoundClass.Infantry;
            }
            if (s.superweapon != null) return SoundClass.Superweapon;
            if (s.researches != null && s.researches.Length > 0) return SoundClass.Tech;
            if (type.weapon != null) return SoundClass.Defence;
            if (s.income != null) return SoundClass.Income;
            bool air = (s.pads ?? 0) > 0, harvester = false, infantry = false;
            foreach (int p in s.produces ?? new int[0])
            {
                air |= types[p].air != null;
                harvester |= types[p].harvester != null;
                infantry |= types[p].vehicle != true && types[p].air == null;
            }
            if (harvester) return SoundClass.HQ;
            if (air) return SoundClass.Airfield;
            if (infantry) return SoundClass.Barracks;
            if (s.produces != null && s.produces.Length > 0) return SoundClass.Factory;
            if ((type.power ?? 0) > 0) return SoundClass.Power;
            return SoundClass.None;
        }

        /// The selection cue of a class, or null for a class that makes no sound.
        public static SoundCue? SelectCue(SoundClass c)
        {
            switch (c)
            {
                case SoundClass.Infantry: return SoundCue.SelectInfantry;
                case SoundClass.Vehicle: return SoundCue.SelectVehicle;
                case SoundClass.Tank: return SoundCue.SelectTank;
                case SoundClass.Helicopter: return SoundCue.SelectHelicopter;
                case SoundClass.Jet: return SoundCue.SelectJet;
                case SoundClass.Harvester: return SoundCue.SelectHarvester;
                case SoundClass.HQ: return SoundCue.SelectHQ;
                case SoundClass.Barracks: return SoundCue.SelectBarracks;
                case SoundClass.Factory: return SoundCue.SelectFactory;
                case SoundClass.Airfield: return SoundCue.SelectAirfield;
                case SoundClass.Power: return SoundCue.SelectPower;
                case SoundClass.Tech: return SoundCue.SelectTech;
                case SoundClass.Defence: return SoundCue.SelectDefence;
                case SoundClass.Superweapon: return SoundCue.SelectSuperweapon;
                case SoundClass.Income: return SoundCue.SelectIncome;
                default: return null;
            }
        }

        /// The order cue of a unit class, or null (a structure, or an attack by a harvester).
        public static SoundCue? OrderCue(SoundClass c, bool attack)
        {
            switch (c)
            {
                case SoundClass.Infantry: return attack ? SoundCue.AttackInfantry : SoundCue.MoveInfantry;
                case SoundClass.Vehicle: return attack ? SoundCue.AttackVehicle : SoundCue.MoveVehicle;
                case SoundClass.Tank: return attack ? SoundCue.AttackTank : SoundCue.MoveTank;
                case SoundClass.Helicopter: return attack ? SoundCue.AttackHelicopter : SoundCue.MoveHelicopter;
                case SoundClass.Jet: return attack ? SoundCue.AttackJet : SoundCue.MoveJet;
                case SoundClass.Harvester: return attack ? (SoundCue?)null : SoundCue.MoveHarvester;
                default: return null;
            }
        }

        /// Call after MatchView.Push. Cues of the viewer only: a spectator hears no base cues.
        public void OnSnapshot(MatchView view)
        {
            if (view == null) throw new SimException("sound cues: OnSnapshot needs a view");
            Snapshot before = view.previous;
            Snapshot now = view.latest;
            latest = now;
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
                    if (!structure) Cooled(SelectCue(classOfType[now.typeIndex[row]]), SELECT_COOLDOWN_MS);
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

        /// An order of the viewer that went to the runner: one cue, of the class most of its units belong to.
        public void OnIntent(PlayerIntent intent)
        {
            if (intent == null) return;
            bool attack;
            switch (intent.type)
            {
                case "move":
                case "capture":
                case "stop":
                case "hold":
                case "guard":
                case "patrol":
                    attack = false;
                    break;
                case "waypoint":
                    attack = intent.order == ConstantsModule.WAYPOINT_ATTACK || intent.order == ConstantsModule.WAYPOINT_ATTACK_MOVE;
                    break;
                case "attackMove":
                case "attack":
                case "attackGround":
                    attack = true;
                    break;
                case "rally":
                    Add(SoundCue.Click);
                    return;
                // "fire" (a superweapon): its warning is the sound. "build": the construction start comes with the
                // snapshot that has the new structure. "train" and "cancel": the HUD press already clicked.
                default:
                    return;
            }
            Cooled(OrderCue(MainClass(intent.units), attack), ORDER_COOLDOWN_MS);
        }

        /// A notice of the controller: "rejected" or "cannot-place".
        public void OnNotice(string notice)
        {
            Add(SoundCue.Denied);
        }

        /// The controller's selection after this frame's input. A selection with a unit that was not selected before
        /// plays one cue, of the class most of the selection belongs to (a box of 20 plays one sound); the same
        /// selection again, a smaller one (a unit died or was dropped) or an empty one plays nothing.
        public void OnSelection(EntityRef[] selection)
        {
            if (selection == lastSelection) return;
            bool picked = selection != null && HasNew(selection, lastSelection);
            lastSelection = selection;
            if (picked) Cooled(SelectCue(MainClass(selection)), SELECT_COOLDOWN_MS);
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

        /// Adds the cue unless it played within cooldownMs.
        private void Cooled(SoundCue? cue, double cooldownMs)
        {
            if (cue == null) return;
            double last;
            if (lastMs.TryGetValue(cue.Value, out last) && nowMs - last < cooldownMs) return;
            lastMs[cue.Value] = nowMs;
            Add(cue.Value);
        }

        /// The class most of these entities belong to, in the latest snapshot; a tie goes to the class seen first.
        private SoundClass MainClass(EntityRef[] entities)
        {
            if (entities == null || latest == null) return SoundClass.None;
            System.Array.Clear(classCount, 0, classCount.Length);
            SoundClass best = SoundClass.None;
            foreach (EntityRef entity in entities)
            {
                int row = RowIn(latest, entity);
                if (row < 0) continue;
                SoundClass c = classOfType[latest.typeIndex[row]];
                classCount[(int)c]++;
                if (best == SoundClass.None || classCount[(int)c] > classCount[(int)best]) best = c;
            }
            return best;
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

        /// `now` holds an entity that `before` does not.
        private static bool HasNew(EntityRef[] now, EntityRef[] before)
        {
            foreach (EntityRef a in now)
            {
                bool found = false;
                if (before != null) foreach (EntityRef b in before) found |= a.id == b.id && a.serial == b.serial;
                if (!found) return true;
            }
            return false;
        }
    }
}
