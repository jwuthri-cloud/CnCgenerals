// Port of src/play/hud-model.ts (docs/unity/port-conventions.md).
// What the command bar and the top bar show, as pure functions of a snapshot (play-spec section 10).
// The button checks repeat checks of the simulation for display only; the simulation decides.
using System;
using System.Collections.Generic;
using System.Globalization;
using static Rts.Sim.Js;
using static Rts.Play.JsNumber;
using Rts.Sim;
using static Rts.Sim.ConstantsModule;

namespace Rts.Play
{
    public static class HudModelModule
    {
        /// The shown name of every type of the match data, by type id (the faction files' `name`).
        /// TS: Object.freeze'd Record<string, string>. Lookups only (TryGetValue); never iterated.
        public static readonly IReadOnlyDictionary<string, string> TYPE_LABELS = TypeLabels();

        private static Dictionary<string, string> TypeLabels()
        {
            Dictionary<string, string> labels = new Dictionary<string, string>();
            for (int t = 0; t < Rts.Data.MatchDataModule.MATCH_UNIT_TYPES.Length; t++)
            {
                labels[Rts.Data.MatchDataModule.MATCH_UNIT_TYPES[t].id] = Rts.Data.MatchDataModule.MATCH_TYPE_NAMES[t];
            }
            return labels;
        }

        /// Hotkeys of the buttons by their position in a list (the Unity HUD's POSITION_HOTKEYS).
        private static readonly string[] HOTKEYS = { "Z", "X", "C", "V", "B", "N", "M", "Q", "W", "E", "R", "T", "Y" };
        /// Ring diameter as a multiple of the unit's body radius.
        private const double RING_SCALE = 2.6;

        public static string LabelOf(UnitTypeDef unitType)
        {
            // TS: TYPE_LABELS[unitType.id] === undefined. A null id has no label (a Dictionary throws on a null key).
            if (unitType.id == null) throw new SimException("hud: no label for type id undefined");
            string label;
            if (!TYPE_LABELS.TryGetValue(unitType.id, out label))
            {
                throw new SimException("hud: no label for type id \"" + unitType.id + "\"");
            }
            return label;
        }

        /// "Rifleman" -> "Riflemen", "Tank" -> "Tanks".
        private static string PluralOf(string label)
        {
            return label.EndsWith("man", StringComparison.Ordinal) ? label.Substring(0, label.Length - 3) + "men" : label + "s";
        }

        private static UnitTypeDef TypeAt(UnitTypeDef[] unitTypes, int typeIndex)
        {
            // TS: unitTypes[typeIndex] === undefined: out of range, or a hole (null in C#).
            if (typeIndex < 0 || typeIndex >= unitTypes.Length || unitTypes[typeIndex] == null)
            {
                throw new SimException("hud: unknown type index " + typeIndex);
            }
            return unitTypes[typeIndex];
        }

        private static BuildDef BuildOf(UnitTypeDef[] unitTypes, int typeIndex)
        {
            BuildDef build = TypeAt(unitTypes, typeIndex).build;
            if (build == null) throw new SimException("hud: type " + unitTypes[typeIndex].id + " has no build block");
            return build;
        }

        private static void CheckPlayer(Snapshot snapshot, int player)
        {
            // JS: Number.isInteger is always true for an int; only the range check is left.
            if (player < 0 || player >= snapshot.credits.Length)
            {
                throw new SimException("hud: player " + player + " is not a player of the snapshot");
            }
        }

        private static void CheckRow(Snapshot snapshot, int row)
        {
            // JS: Number.isInteger is always true for an int; only the range check is left.
            if (row < 0 || row >= snapshot.count)
            {
                throw new SimException("hud: row " + row + " is outside the snapshot (" + snapshot.count + " rows)");
            }
        }

        private static bool IsStructureRow(Snapshot snapshot, int row, UnitTypeDef[] unitTypes)
        {
            return TypeAt(unitTypes, snapshot.typeIndex[row]).structure != null;
        }

        /// Type indices of the complete structures the player owns. TS: Set<number>; used only with Contains.
        private static HashSet<int> CompleteStructureTypes(Snapshot snapshot, int player, UnitTypeDef[] unitTypes)
        {
            HashSet<int> owned = new HashSet<int>();
            for (int row = 0; row < snapshot.count; row++)
            {
                if (snapshot.owner[row] == player && snapshot.constructionLeft[row] == 0 && IsStructureRow(snapshot, row, unitTypes))
                {
                    owned.Add(snapshot.typeIndex[row]);
                }
            }
            return owned;
        }

        /// Live units that are not structures plus every queue entry of the player: what the unit cap counts.
        public static int UnitsTowardCap(Snapshot snapshot, int player, UnitTypeDef[] unitTypes)
        {
            int total = 0;
            for (int row = 0; row < snapshot.count; row++)
            {
                if (snapshot.owner[row] != player) continue;
                // A tech building queues only research, which is not a unit (section 3.3).
                StructureDef structure = TypeAt(unitTypes, snapshot.typeIndex[row]).structure;
                if (structure == null) total += 1;
                else if ((structure.researches?.Length ?? 0) == 0) total += snapshot.queueLength[row];
            }
            return total;
        }

        private static string HotkeyAt(int position)
        {
            // TS: HOTKEYS[position] === undefined
            if (position < 0 || position >= HOTKEYS.Length)
            {
                throw new SimException("hud: no hotkey for button " + (position + 1) + "; at most " + HOTKEYS.Length + " buttons fit");
            }
            return HOTKEYS[position];
        }

        /// What the player pays now for the type: the snapshot's cost after production learning, else the list price.
        private static int CostOf(Snapshot snapshot, int player, UnitTypeDef[] unitTypes, int typeIndex)
        {
            int at = player * unitTypes.Length + typeIndex;
            // TS: snapshot.unitCosts?.[at] ?? buildOf(...).cost (an index past the end is undefined).
            if (snapshot.unitCosts != null && at < snapshot.unitCosts.Length) return snapshot.unitCosts[at];
            return BuildOf(unitTypes, typeIndex).cost;
        }

        /// `reason`: a ButtonReason text or null.
        private static ButtonState Button(UnitTypeDef[] unitTypes, int typeIndex, int position, int cost, string reason, string[] missing)
        {
            UnitTypeDef unitType = TypeAt(unitTypes, typeIndex);
            BuildDef build = BuildOf(unitTypes, typeIndex);
            // Initializer in the order of the TS literal: LabelOf may throw before HotkeyAt.
            // Seconds: Math.ceil of a real division (451 ticks give 16).
            return new ButtonState
            {
                typeIndex = typeIndex,
                id = unitType.id,
                label = LabelOf(unitType),
                cost = cost,
                seconds = (int)JsNumber.Ceil((double)build.ticks / TICKS_PER_SECOND),
                hotkey = HotkeyAt(position),
                enabled = reason == null,
                reason = reason,
                missing = missing,
            };
        }

        private static string[] MissingLabels(BuildDef build, HashSet<int> owned, UnitTypeDef[] unitTypes)
        {
            // TS: build.requires.filter((required) => !owned.has(required)).map(...). The filter has no side
            // effect, so one loop keeps the order of the calls that can throw.
            List<string> labels = new List<string>();
            int[] requires = build.requires;
            for (int i = 0; i < requires.Length; i++)
            {
                int required = requires[i];
                if (!owned.Contains(required)) labels.Add(LabelOf(TypeAt(unitTypes, required)));
            }
            return labels.ToArray();
        }

        /// Checks 3 and 4 of match-spec 4.4, in that order, after the superweapon limit (section 3.6: one per
        /// player). With the match option `superweapons` off, superweapons have no button.
        public static List<ButtonState> BuildButtons(Snapshot snapshot, int player, UnitTypeDef[] unitTypes)
        {
            CheckPlayer(snapshot, player);
            HashSet<int> owned = CompleteStructureTypes(snapshot, player, unitTypes);
            bool ownsSuperweapon = false;
            foreach (int k in SuperweaponRows(snapshot)) if (snapshot.superweapons[k + 1] == player) ownsSuperweapon = true;
            int credits = snapshot.credits[player];
            bool anyRow;
            int? faction = FactionOf(snapshot, player, unitTypes, out anyRow);
            if (!anyRow) return new List<ButtonState>();
            List<ButtonState> buttons = new List<ButtonState>();
            // TS: unitTypes.forEach((unitType, typeIndex) => { ... return; ... })
            for (int typeIndex = 0; typeIndex < unitTypes.Length; typeIndex++)
            {
                UnitTypeDef unitType = unitTypes[typeIndex];
                if (unitType.structure == null || unitType.build == null) continue;
                if (faction != null && unitType.faction != null && unitType.faction.Value != faction.Value) continue;
                bool superweapon = unitType.structure.superweapon != null;
                if (superweapon && snapshot.superweaponsOff) continue;
                string[] missing = MissingLabels(unitType.build, owned, unitTypes);
                int cost = CostOf(snapshot, player, unitTypes, typeIndex);
                string reason = missing.Length > 0 ? "requires" : credits < cost ? "credits" : null;
                if (superweapon && ownsSuperweapon) reason = "limit";
                buttons.Add(Button(unitTypes, typeIndex, buttons.Count, cost, reason, missing));
            }
            return buttons;
        }

        /// The headquarters: a structure that trains a harvester (each faction's start structure).
        public static bool IsHeadquarters(UnitTypeDef unitType, UnitTypeDef[] unitTypes)
        {
            if (unitType.structure == null) return false;
            // TS: produces.some(...): stops at the first harvester.
            foreach (int typeIndex in unitType.structure.produces)
            {
                if (TypeAt(unitTypes, typeIndex).harvester != null) return true;
            }
            return false;
        }

        /// The build buttons the command bar shows for a selection: all of them with nothing selected or
        /// the headquarters selected, none for units or another structure. Milestone 1 has no builder
        /// units: structures go up within the build range, so they belong on the headquarters.
        /// selectionKind: "none", "units" or "structure"; `structureRow` is the selected structure's row
        /// when the selection is a structure, else -1.
        public static List<ButtonState> ShownBuildButtons(Snapshot snapshot, int player, UnitTypeDef[] unitTypes, string selectionKind, int structureRow)
        {
            if (selectionKind == "units") return new List<ButtonState>();
            if (selectionKind == "structure")
            {
                if (structureRow < 0) return new List<ButtonState>();
                CheckRow(snapshot, structureRow);
                if (!IsHeadquarters(TypeAt(unitTypes, snapshot.typeIndex[structureRow]), unitTypes)) return new List<ButtonState>();
            }
            return BuildButtons(snapshot, player, unitTypes);
        }

        /// The player's faction: the faction of the type of its first own row (a player sees all its own
        /// entities); null when that type carries no faction. anyRow false (TS: null) when the player has no
        /// entity (it is defeated, or the snapshot is empty) and so builds nothing.
        private static int? FactionOf(Snapshot snapshot, int player, UnitTypeDef[] unitTypes, out bool anyRow)
        {
            for (int row = 0; row < snapshot.count; row++)
            {
                if (snapshot.owner[row] == player)
                {
                    anyRow = true;
                    return TypeAt(unitTypes, snapshot.typeIndex[row]).faction;
                }
            }
            anyRow = false;
            return null;
        }

        /// Checks 4 to 7 of match-spec 4.5, in that order. Empty for a row that is not a complete structure of the player.
        public static List<ButtonState> TrainButtons(Snapshot snapshot, int player, UnitTypeDef[] unitTypes, int maxUnitsPerPlayer, int structureRow)
        {
            CheckPlayer(snapshot, player);
            CheckRow(snapshot, structureRow);
            StructureDef structure = TypeAt(unitTypes, snapshot.typeIndex[structureRow]).structure;
            if (structure == null || snapshot.owner[structureRow] != player || snapshot.constructionLeft[structureRow] != 0)
            {
                return new List<ButtonState>();
            }
            HashSet<int> owned = CompleteStructureTypes(snapshot, player, unitTypes);
            int credits = snapshot.credits[player];
            bool queueFull = snapshot.queueLength[structureRow] >= QUEUE_LIMIT;
            bool atCap = UnitsTowardCap(snapshot, player, unitTypes) >= maxUnitsPerPlayer;
            int[] researches = structure.researches ?? new int[0];
            if (researches.Length > 0)
            {
                List<ButtonState> research = new List<ButtonState>();
                for (int position = 0; position < researches.Length; position++) research.Add(ResearchButton(snapshot, player, unitTypes, researches[position], position, queueFull));
                return research;
            }
            // TS: structure.produces.map((typeIndex, position) => ...)
            int[] produces = structure.produces;
            List<ButtonState> buttons = new List<ButtonState>();
            for (int position = 0; position < produces.Length; position++)
            {
                int typeIndex = produces[position];
                BuildDef build = BuildOf(unitTypes, typeIndex);
                string[] missing = MissingLabels(build, owned, unitTypes);
                int cost = CostOf(snapshot, player, unitTypes, typeIndex);
                string reason = null;
                if (missing.Length > 0) reason = "requires";
                // A jet needs a free pad of this building (section 3.5); a hand-made snapshot without pads has none to check.
                else if (TypeAt(unitTypes, typeIndex).air != null && TypeAt(unitTypes, typeIndex).air.jet && snapshot.freePads != null && snapshot.freePads[structureRow] == 0) reason = "pads-full";
                else if (credits < cost) reason = "credits";
                else if (queueFull) reason = "queue-full";
                else if (atCap) reason = "unit-cap";
                buttons.Add(Button(unitTypes, typeIndex, position, cost, reason, missing));
            }
            return buttons;
        }

        /// A research button of a tech building (section 3.3): the upgrade's name, cost, time and exact
        /// effect text; disabled when researched, queued, too dear or the queue is full, in that order.
        private static ButtonState ResearchButton(Snapshot snapshot, int player, UnitTypeDef[] unitTypes, int u, int position, bool queueFull)
        {
            UpgradeDef[] upgrades = Rts.Data.MatchDataModule.MATCH_DATA.upgrades;
            if (u < 0 || u >= upgrades.Length) throw new SimException("hud: unknown upgrade " + u);
            UpgradeDef upgrade = upgrades[u];
            int at = player * upgrades.Length + u;
            // TS: snapshot.upgrades?.[at] ?? RESEARCH_NONE.
            int research = snapshot.upgrades != null && at < snapshot.upgrades.Length ? snapshot.upgrades[at] : UpgradesModule.RESEARCH_NONE;
            string reason = null;
            if (research == UpgradesModule.RESEARCH_DONE) reason = "researched";
            else if (research == UpgradesModule.RESEARCH_QUEUED) reason = "researching";
            else if (snapshot.credits[player] < upgrade.cost) reason = "credits";
            else if (queueFull) reason = "queue-full";
            return new ButtonState
            {
                typeIndex = unitTypes.Length + u,
                id = upgrade.id,
                label = Rts.Data.MatchDataModule.MATCH_DATA.upgradeNames[u],
                cost = upgrade.cost,
                seconds = (int)JsNumber.Ceil((double)upgrade.ticks / TICKS_PER_SECOND),
                hotkey = HotkeyAt(position),
                enabled = reason == null,
                reason = reason,
                missing = new string[0],
                effect = Rts.Data.MatchDataModule.MATCH_DATA.upgradeTexts[u],
            };
        }

        /// Label of a queue entry: a unit type, or types + u for the research of upgrade u.
        private static string EntryLabel(UnitTypeDef[] unitTypes, int entry)
        {
            if (entry < unitTypes.Length) return LabelOf(TypeAt(unitTypes, entry));
            int u = entry - unitTypes.Length;
            if (u >= Rts.Data.MatchDataModule.MATCH_DATA.upgrades.Length) throw new SimException("hud: unknown queue entry " + entry);
            return Rts.Data.MatchDataModule.MATCH_DATA.upgradeNames[u];
        }

        /// Ticks of a queue entry: a unit type's build ticks, or an upgrade's research ticks.
        private static int EntryTicks(UnitTypeDef[] unitTypes, int entry)
        {
            if (entry < unitTypes.Length) return BuildOf(unitTypes, entry).ticks;
            int u = entry - unitTypes.Length;
            if (u >= Rts.Data.MatchDataModule.MATCH_DATA.upgrades.Length) throw new SimException("hud: unknown queue entry " + entry);
            return Rts.Data.MatchDataModule.MATCH_DATA.upgrades[u].ticks;
        }

        /// Max hit points of a row: the snapshot's (with upgrades), else the type's.
        public static int MaxHpOf(Snapshot snapshot, int row, UnitTypeDef unitType)
        {
            return snapshot.maxHp != null && row < snapshot.maxHp.Length ? snapshot.maxHp[row] : unitType.maxHp;
        }

        public static QueueView QueueOf(Snapshot snapshot, int structureRow, UnitTypeDef[] unitTypes)
        {
            CheckRow(snapshot, structureRow);
            int length = snapshot.queueLength[structureRow];
            List<QueueEntry> entries = new List<QueueEntry>();
            for (int slot = 0; slot < length; slot++)
            {
                int typeIndex = snapshot.queueTypes[structureRow * QUEUE_LIMIT + slot];
                entries.Add(new QueueEntry { typeIndex = typeIndex, label = EntryLabel(unitTypes, typeIndex) });
            }
            if (entries.Count == 0) return new QueueView { entries = entries, progress = 0, waiting = false };
            int ticksLeft = snapshot.queueTicksLeft[structureRow];
            return new QueueView
            {
                entries = entries,
                // Real division: 1 - 63 / 210 is 0.7.
                progress = 1 - (double)ticksLeft / EntryTicks(unitTypes, entries[0].typeIndex),
                waiting = ticksLeft == 0,
            };
        }

        private static string SummaryTitle(List<SelectionGroup> groups)
        {
            if (groups.Count == 0) return "";
            if (groups.Count > 1)
            {
                // TS: groups.reduce((sum, group) => sum + group.count, 0)
                int sum = 0;
                for (int i = 0; i < groups.Count; i++) sum = sum + groups[i].count;
                return sum.ToString(CultureInfo.InvariantCulture) + " units";
            }
            SelectionGroup group = groups[0];
            return group.count == 1 ? group.label : group.count.ToString(CultureInfo.InvariantCulture) + " " + PluralOf(group.label);
        }

        /// Names of the veterancy levels 0 to 3 (section 3.4); level 0 has none.
        public static readonly string[] LEVEL_NAMES = { "", "Seasoned", "Proven", "Ace" };

        /// TS: snapshot.level?.[row] ?? 0.
        public static int LevelAt(Snapshot snapshot, int row)
        {
            return snapshot.level != null && row < snapshot.level.Length ? snapshot.level[row] : 0;
        }

        private static SelectionSingle SingleDetails(Snapshot snapshot, int row, UnitTypeDef[] unitTypes)
        {
            UnitTypeDef unitType = TypeAt(unitTypes, snapshot.typeIndex[row]);
            int constructionLeft = snapshot.constructionLeft[row];
            return new SelectionSingle
            {
                hp = snapshot.hp[row],
                maxHp = MaxHpOf(snapshot, row, unitType),
                level = LevelAt(snapshot, row),
                levelName = LEVEL_NAMES[LevelAt(snapshot, row)],
                cargo = unitType.harvester == null ? null : new SelectionCargo { carried = snapshot.cargo[row], capacity = unitType.harvester.capacity },
                // Real division; BuildOf only for a structure under construction.
                construction = constructionLeft > 0 ? 1 - (double)constructionLeft / BuildOf(unitTypes, snapshot.typeIndex[row]).ticks : (double?)null,
            };
        }

        public static SelectionSummary Summarize(Snapshot snapshot, int[] rows, UnitTypeDef[] unitTypes)
        {
            // TS: Map<number, group>, read back in insertion order. C#: a Dictionary for the lookups and a List
            // in insertion order (the same group objects); the Dictionary is never iterated.
            Dictionary<int, SelectionGroup> byType = new Dictionary<int, SelectionGroup>();
            List<SelectionGroup> groups = new List<SelectionGroup>();
            for (int i = 0; i < rows.Length; i++)
            {
                int row = rows[i];
                CheckRow(snapshot, row);
                int typeIndex = snapshot.typeIndex[row];
                UnitTypeDef unitType = TypeAt(unitTypes, typeIndex);
                SelectionGroup group;
                if (!byType.TryGetValue(typeIndex, out group))
                {
                    group = new SelectionGroup { typeIndex = typeIndex, label = LabelOf(unitType), count = 0, hp = 0, maxHp = 0 };
                    byType.Add(typeIndex, group);
                    groups.Add(group);
                }
                group.count += 1;
                group.hp += snapshot.hp[row];
                group.maxHp += MaxHpOf(snapshot, row, unitType);
            }
            // TS: [...byType.values()].sort((a, b) => a.typeIndex - b.typeIndex)
            Js.StableSort(groups, (a, b) => Js.Compare(a.typeIndex, b.typeIndex));
            return new SelectionSummary
            {
                title = SummaryTitle(groups),
                groups = groups,
                single = rows.Length == 1 ? SingleDetails(snapshot, rows[0], unitTypes) : null,
            };
        }

        /// `units` counts live units that are not structures; `unitCap` is the match's cap.
        /// TS: playerStats; the name clashes with the type PlayerStats.
        public static PlayerStats PlayerStats_(Snapshot snapshot, int player, UnitTypeDef[] unitTypes, int maxUnitsPerPlayer)
        {
            CheckPlayer(snapshot, player);
            int units = 0;
            int structures = 0;
            for (int row = 0; row < snapshot.count; row++)
            {
                if (snapshot.owner[row] != player) continue;
                if (IsStructureRow(snapshot, row, unitTypes)) structures++;
                else units++;
            }
            return new PlayerStats
            {
                credits = snapshot.credits[player],
                units = units,
                unitCap = maxUnitsPerPlayer,
                structures = structures,
                defeated = snapshot.defeated[player] == 1,
            };
        }

        /// The power levels by code (POWER_NORMAL, POWER_SHORT, POWER_BLACKOUT of ConstantsModule).
        private static readonly string[] POWER_LEVELS = { "normal", "short", "blackout" };
        /// What a power level other than normal switches off (section 3.1), in the tooltip's order. Read only.
        public static readonly string[] POWER_SWITCH_OFFS = { "Powered defences", "Minimap", "Superweapon countdown" };
        private static readonly string[] NOTHING_OFF = new string[0];

        public static PowerView PowerView_(Snapshot snapshot, int player)
        {
            CheckPlayer(snapshot, player);
            int at = player * ProtocolModule.POWER_FIELDS;
            int[] p = snapshot.power;
            int supply = p[at];
            int demand = p[at + 1];
            int switchedOff = p[at + 6];
            return new PowerView
            {
                shown = supply > 0 || demand > 0,
                supply = supply,
                demand = demand,
                level = POWER_LEVELS[p[at + 2]],
                // TS: Math.ceil(graceTicks / TICKS_PER_SECOND) of a non-negative int: (a + b - 1) / b.
                graceSeconds = (p[at + 4] + TICKS_PER_SECOND - 1) / TICKS_PER_SECOND,
                speed = p[at + 5],
                switchedOff = switchedOff == 1 ? POWER_SWITCH_OFFS : NOTHING_OFF,
                minimap = switchedOff == 0,
            };
        }

        // ---- Superweapons (section 3.6) ----

        /// Offsets into snapshot.superweapons of each entry.
        private static List<int> SuperweaponRows(Snapshot snapshot)
        {
            List<int> offsets = new List<int>();
            int[] list = snapshot.superweapons;
            if (list != null) for (int k = 0; k < list.Length; k += ProtocolModule.SUPERWEAPON_FIELDS) offsets.Add(k);
            return offsets;
        }

        private static string CountdownState(int charge, int paused, int building)
        {
            if (building > 0) return "building";
            if (charge == 0) return "ready";
            return paused == 1 ? "paused" : "charging";
        }

        /// TS: Math.ceil(ticks / TICKS_PER_SECOND) of a non-negative int.
        private static int CeilSeconds(int ticks)
        {
            return (ticks + TICKS_PER_SECOND - 1) / TICKS_PER_SECOND;
        }

        /// Every superweapon of every player, for the top bar: public (section 3.6). In the snapshot's order.
        public static List<SuperweaponCountdown> SuperweaponCountdowns(Snapshot snapshot)
        {
            List<SuperweaponCountdown> list = new List<SuperweaponCountdown>();
            int[] s = snapshot.superweapons;
            foreach (int k in SuperweaponRows(snapshot))
            {
                list.Add(new SuperweaponCountdown
                {
                    owner = s[k + 1],
                    typeIndex = s[k + 2],
                    label = LabelOf(TypeAt(Rts.Data.MatchDataModule.MATCH_UNIT_TYPES, s[k + 2])),
                    seconds = CeilSeconds(s[k + 3]),
                    state = CountdownState(s[k + 3], s[k + 4], s[k + 5]),
                });
            }
            return list;
        }

        /// The countdown warnings of section 3.6, in seconds of charge left. Read only.
        public static readonly int[] SUPERWEAPON_WARNING_SECONDS = { 60, 10 };

        /// The warnings every player hears when a charging superweapon passes 60 s and 10 s left between two
        /// snapshots, and when one is fired: "Enemy Glide Strike Silo: 60 seconds", "Our Siege Cannon: 10
        /// seconds", "Enemy Swarm Launcher fired". In the snapshot's order.
        public static List<string> SuperweaponWarnings(Snapshot previous, Snapshot latest, int viewer)
        {
            List<string> texts = new List<string>();
            if (previous == null) return texts;
            Dictionary<int, int> before = new Dictionary<int, int>();
            foreach (int k in SuperweaponRows(previous)) before[previous.superweapons[k]] = previous.superweapons[k + 3];
            int[] s = latest.superweapons;
            foreach (int k in SuperweaponRows(latest))
            {
                int was;
                if (!before.TryGetValue(s[k], out was) || s[k + 5] > 0) continue;
                int charge = s[k + 3];
                string who = s[k + 1] == viewer ? "Our" : "Enemy";
                string label = LabelOf(TypeAt(Rts.Data.MatchDataModule.MATCH_UNIT_TYPES, s[k + 2]));
                if (charge > was) texts.Add(who + " " + label + " fired");
                foreach (int seconds in SUPERWEAPON_WARNING_SECONDS)
                {
                    int at = seconds * TICKS_PER_SECOND;
                    if (was > at && charge <= at) texts.Add(who + " " + label + ": " + seconds.ToString(CultureInfo.InvariantCulture) + " seconds");
                }
            }
            return texts;
        }

        /// The public marker of every superweapon use under way, in world units.
        public static List<StrikeMarker> StrikeMarkers(Snapshot snapshot)
        {
            List<StrikeMarker> markers = new List<StrikeMarker>();
            int[] list = snapshot.strikes;
            if (list == null) return markers;
            for (int k = 0; k < list.Length; k += ProtocolModule.STRIKE_FIELDS)
            {
                int typeIndex = list[k + 1];
                SuperweaponDef sw = TypeAt(Rts.Data.MatchDataModule.MATCH_UNIT_TYPES, typeIndex).structure?.superweapon;
                if (sw == null) throw new SimException("hud: type " + typeIndex + " is not a superweapon");
                // A reinforce shows the footprint of the structure it targets; a strike, what it can reach.
                int reach = sw.aim == SW_AIM_REINFORCE ? 2 * FP_ONE : sw.radius + sw.spread;
                int shotsLeft = list[k + 5];
                markers.Add(new StrikeMarker
                {
                    owner = list[k],
                    typeIndex = typeIndex,
                    x = (double)list[k + 2] / FP_ONE,
                    z = (double)list[k + 3] / FP_ONE,
                    radius = (double)reach / FP_ONE,
                    seconds = CeilSeconds(list[k + 4]),
                    shotsLeft = shotsLeft,
                    started = sw.aim != SW_AIM_REINFORCE && shotsLeft < sw.shots,
                });
            }
            return markers;
        }

        /// The fire button of a selected own superweapon structure; null for any other row.
        public static FireButton FireButton_(Snapshot snapshot, int player, int row)
        {
            CheckPlayer(snapshot, player);
            CheckRow(snapshot, row);
            if (snapshot.owner[row] != player) return null;
            int[] s = snapshot.superweapons;
            foreach (int k in SuperweaponRows(snapshot))
            {
                if (s[k] != snapshot.id[row]) continue;
                string state = CountdownState(s[k + 3], s[k + 4], s[k + 5]);
                SuperweaponDef sw = TypeAt(Rts.Data.MatchDataModule.MATCH_UNIT_TYPES, s[k + 2]).structure.superweapon;
                return new FireButton
                {
                    label = sw.aim == SW_AIM_REINFORCE ? "Call reserves" : "Fire",
                    enabled = state == "ready",
                    seconds = CeilSeconds(s[k + 3]),
                    reason = state == "ready" ? null : state,
                    reinforce = sw.aim == SW_AIM_REINFORCE,
                };
            }
            return null;
        }

        // ---- Player rank and rank powers (section 3.4) ----

        /// Hotkeys of the four power buttons, in data order (docs/unity/README.md, controls).
        public static readonly string[] POWER_HOTKEYS = { "F5", "F6", "F7", "F8" };

        /// The viewer's rank panel; rank 1 with nothing when the snapshot has no ranks.
        public static RankPanel RankPanel_(Snapshot snapshot, int player)
        {
            CheckPlayer(snapshot, player);
            int[] merits = Rts.Data.MatchDataModule.MATCH_DATA.rankMerit;
            int[] ranks = snapshot.ranks;
            int merit = ranks == null ? 0 : ranks[player * ProtocolModule.RANK_FIELDS];
            int rank = ranks == null ? 1 : ranks[player * ProtocolModule.RANK_FIELDS + 1];
            return new RankPanel
            {
                rank = rank,
                topRank = merits.Length,
                merit = merit,
                nextMerit = rank < merits.Length ? merits[rank] : (int?)null,
                points = ranks == null ? 0 : ranks[player * ProtocolModule.RANK_FIELDS + 2],
            };
        }

        private static readonly string[] AIM_NAMES = { "none", "any", "known", "units" };

        /// The rank powers of the viewer's faction, in data order; none while the viewer has no entity.
        public static List<PowerButton> PowerButtons(Snapshot snapshot, int player)
        {
            CheckPlayer(snapshot, player);
            List<PowerButton> buttons = new List<PowerButton>();
            bool anyRow;
            int? faction = FactionOf(snapshot, player, Rts.Data.MatchDataModule.MATCH_UNIT_TYPES, out anyRow);
            if (!anyRow || faction == null) return buttons;
            RankPanel panel = RankPanel_(snapshot, player);
            PowerDef[] powers = Rts.Data.MatchDataModule.MATCH_POWERS;
            for (int power = 0; power < powers.Length; power++)
            {
                PowerDef def = powers[power];
                if (def.faction != faction.Value) continue;
                int at = (player * powers.Length + power) * ProtocolModule.POWER_STATE_FIELDS;
                bool owned = snapshot.powers != null && snapshot.powers[at] == 1;
                int cooldown = owned ? snapshot.powers[at + 1] : 0;
                string state;
                if (owned) state = cooldown == 0 ? "ready" : "cooldown";
                else if (panel.rank < def.rank) state = "rank";
                else state = panel.points > 0 ? "buy" : "points";
                bool aimed = def.aim == POWER_AIM_ANY || def.aim == POWER_AIM_KNOWN;
                buttons.Add(new PowerButton
                {
                    power = power,
                    id = def.id,
                    label = Rts.Data.MatchDataModule.MATCH_DATA.powerNames[power],
                    text = Rts.Data.MatchDataModule.MATCH_DATA.powerTexts[power],
                    hotkey = buttons.Count < POWER_HOTKEYS.Length ? POWER_HOTKEYS[buttons.Count] : "",
                    rank = def.rank,
                    state = state,
                    seconds = CeilSeconds(cooldown),
                    cooldownSeconds = CeilSeconds(def.cooldownTicks),
                    aim = AIM_NAMES[def.aim],
                    radius = aimed ? MarkerRadius(power) : 0,
                });
            }
            return buttons;
        }

        /// World units of the circle drawn for power `power`: its radius, or the spread of the units it summons.
        private static double MarkerRadius(int power)
        {
            PowerDef def = Rts.Data.MatchDataModule.MATCH_POWERS[power];
            return (def.radius > 0 ? def.radius : 2 * FP_ONE) / (double)FP_ONE;
        }

        private static string ZoneKind(int kind)
        {
            if (kind == POWER_STRIKE) return "strike";
            if (kind == POWER_JAM) return "jam";
            if (kind == POWER_SMOKE) return "smoke";
            if (kind == POWER_HEAL) return "heal";
            return null;
        }

        /// Every power effect at a point under way, in cast order: public to every player.
        public static List<PowerMarker> PowerMarkers(Snapshot snapshot)
        {
            int[] list = snapshot.zones;
            List<PowerMarker> markers = new List<PowerMarker>();
            if (list == null) return markers;
            for (int k = 0; k < list.Length; k += ProtocolModule.ZONE_FIELDS)
            {
                int owner = list[k];
                int power = list[k + 1];
                int left = list[k + 4];
                int age = list[k + 5];
                PowerDef def = Rts.Data.MatchDataModule.MATCH_POWERS[power];
                string kind = ZoneKind(def.kind);
                if (kind == null) throw new SimException("hud: power " + def.id + " leaves no zone");
                markers.Add(new PowerMarker
                {
                    owner = owner,
                    power = power,
                    label = Rts.Data.MatchDataModule.MATCH_DATA.powerNames[power],
                    kind = kind,
                    x = list[k + 2] / (double)FP_ONE,
                    z = list[k + 3] / (double)FP_ONE,
                    radius = def.radius / (double)FP_ONE,
                    seconds = CeilSeconds(Js.Max(0, left)),
                    age = age,
                    length = age + Js.Max(0, left),
                });
            }
            return markers;
        }

        /// The viewer knows the fixed-point point (x, y) as the simulation's targeting rule reads it: the
        /// tile under it is seen now, or it lies on a remembered enemy structure. The page checks before it
        /// sends; the simulation decides. A point on a tile boundary counts on its lower tile here.
        public static bool KnowsPoint(Snapshot snapshot, int player, int x, int y, int width, int height)
        {
            int tileX = x >> FP_SHIFT;
            int tileY = y >> FP_SHIFT;
            if (tileX < 0 || tileY < 0 || tileX >= width || tileY >= height) return false;
            if (snapshot.vision[player * width * height + tileY * width + tileX] == VISION_SEEN) return true;
            int[] memory = snapshot.memory;
            for (int k = 0; k < memory.Length; k += ProtocolModule.MEMORY_FIELDS)
            {
                if (memory[k] != player) continue;
                UnitTypeDef type = TypeAt(Rts.Data.MatchDataModule.MATCH_UNIT_TYPES, memory[k + 3]);
                int side = type.structure != null ? type.structure.footprint : 0;
                int left = (memory[k + 5] - type.radius) >> FP_SHIFT;
                int top = (memory[k + 6] - type.radius) >> FP_SHIFT;
                if (tileX >= left && tileX < left + side && tileY >= top && tileY < top + side) return true;
            }
            return false;
        }

        /// Game time as "m:ss".
        public static string FormatClock(int tick)
        {
            // JS: Number.isInteger is always true for an int; only the range check is left.
            if (tick < 0) throw new SimException("hud: tick must be a non-negative integer, got " + tick);
            // Math.floor of a division of two values that are never negative: integer division.
            int seconds = tick / TICKS_PER_SECOND;
            return (seconds / 60).ToString(CultureInfo.InvariantCulture) + ":" + (seconds % 60).ToString(CultureInfo.InvariantCulture).PadLeft(2, '0');
        }

        // TS: module-level scratch point that view.positionOf writes into; shared by every call, as in the TypeScript.
        private static readonly GroundPoint ringPosition = new GroundPoint { x = 0, z = 0 };

        /// A ring per selected unit at its interpolated position; a square per selected structure. Gone entities are skipped.
        public static List<RingItem> SelectionRings(MatchView view, EntityRef[] selection, UnitTypeDef[] unitTypes, double alpha)
        {
            Snapshot snapshot = view.latest;
            if (snapshot == null) return new List<RingItem>();
            List<RingItem> rings = new List<RingItem>();
            foreach (EntityRef ref_ in selection) // ref_: TS `ref` (C# keyword)
            {
                int row = view.RowOf(ref_);
                if (row < 0) continue;
                UnitTypeDef unitType = TypeAt(unitTypes, snapshot.typeIndex[row]);
                view.PositionOf(row, alpha, ringPosition);
                // TS: unitType.structure?.footprint === undefined
                StructureDef structure = unitType.structure;
                rings.Add(
                    structure == null
                        // Multiply, then divide, as the TS (the tank gives 1.4625000000000001).
                        ? new RingItem { x = ringPosition.x, z = ringPosition.z, size = (RING_SCALE * unitType.radius) / FP_ONE, square = false }
                        : new RingItem { x = ringPosition.x, z = ringPosition.z, size = structure.footprint, square = true });
            }
            return rings;
        }
    }
}
