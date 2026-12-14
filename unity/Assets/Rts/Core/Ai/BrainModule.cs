// Port of src/ai/brain.ts (docs/unity/port-conventions.md).
// The scripted computer player (match contract, section 7). It reads its own entities and,
// of the enemy, only what its vision shows (milestone-1 section 3.8, rules 1 and 2), and acts
// only through the command sink it is given. All state is integers and arrays indexed
// by entity or type, so two brains with the same seed and the same world history issue the
// same commands.
using System;
using System.Collections.Generic;
using static Rts.Sim.Js;
using static Rts.Sim.ConstantsModule;
using static Rts.Ai.HabitsModule;
using static Rts.Ai.PlacementModule;
using static Rts.Ai.RandomModule;
using static Rts.Ai.RolesModule;
using static Rts.Ai.ScanModule;
using Rts.Sim;
using Rts.Matches; // AiOptions, StartTile (conventions section 10.1)

namespace Rts.Ai
{
    public static class BrainModule
    {
        public const int THINK_INTERVAL = 15;

        private const int HARVESTER_BASE_TARGET = 4;
        private const int HARVESTER_EXTRA_CHOICES = 3; // seeded 0 to 2 more
        // Harvesters are trained only while the map holds this many times their cost in credits.
        private const int HARVESTER_PAYBACK_FACTOR = 2;
        // Section 4.5 queue limit; the economy may fill a queue, the army keeps it short.
        private const int HARVESTER_QUEUE_LIMIT = 5;
        private const int ARMY_QUEUE_TARGET = 2;

        private const int ATTACK_SIZE_STEP = 4;
        private const int ATTACK_SIZE_LIMIT = 40;
        // An attack ends when the army is below 1/ATTACK_RETREAT_DIVISOR of its size at launch.
        private const int ATTACK_RETREAT_DIVISOR = 3;

        // Staging point: this percentage of the way from the base to the centre of the map.
        private const int STAGING_PERCENT = 30;
        // Idle combat units farther than this from the staging point are sent back to it.
        private const int STAGING_RADIUS = 6 * FP_ONE; // 6144

        // An army at least SUPERIORITY_FACTOR times the enemy combat units it knows of (seen in the
        // last 120 s), and at least regroupSize strong (rule 10), attacks at once: waiting for the attack size would only give a
        // beaten enemy time to rebuild.
        private const int SUPERIORITY_FACTOR = 3;
        // Without army growth for this long, the player attacks with what it has: it is broke,
        // capped or has lost its production, and waiting would never end the match.
        private const int ARMY_STALL_TICKS = 1800;
        // An attack that has not damaged an enemy structure for this long switches to the next
        // nearest one: its target may be out of reach, or the army may idle outside the base.
        private const int ATTACK_STALL_TICKS = 1800;

        private const int NONE = -1;
        // Units sent to the enemy start without a known enemy structure go in groups of this size.
        private const int SEARCH_GROUP = 4;
        // When the enemy start is seen and empty, the search goes on through waypoints this far apart, on rings around the
        // enemy start, nearest ring first: a last building out of sight of the start is found (slice 11 balance pass).
        private const int SEARCH_STEP = 8 * FP_ONE;
        // Rule 6 of milestone-1 section 3.8: early, one infantry unit to each point within this distance
        // of its headquarters; later, one to each point it has owned and lost.
        private const int CAPTURE_REACH = 25 * FP_ONE;

        // A stuck harvester steps this far to its side (a quarter turn from its facing); when that
        // move ends, the simulation sends it back to work by itself (section 4.7).
        private const int SIDESTEP = 2 * FP_ONE;
        // Unit steps of the 8 directions of an angle (0 = +x, 256 = +y, 1024 a full turn).
        private static readonly int[] DIRECTION_DX = { 1, 1, 0, -1, -1, -1, 0, 1 };
        private static readonly int[] DIRECTION_DY = { 0, 1, 1, 1, 0, -1, -1, -1 };
        private const int ANGLE_PER_DIRECTION_SHIFT = 7;
        private const int QUARTER_TURN_DIRECTIONS = 2;

        // TS: Doctrine = 'infantry' | 'vehicles' | 'mixed' (a string in C#)
        private static readonly string[] DOCTRINES = { "infantry", "vehicles", "mixed" };
        private const int FAVOURED_WEIGHT = 3;
        private const int PLAIN_WEIGHT = 1;
        private const int MIXED_WEIGHT = 2;

        public static AiBrain CreateAiBrain(AiOptions options)
        {
            int player = options.player;
            uint seed = options.seed;
            StartTile[] starts = options.starts;
            Rts.Data.FactionData faction = options.faction;
            // TS also refuses a player that is not an integer; an int always is.
            if (player < 0)
            {
                throw new SimException("computer player: player must be a non-negative integer, got " + player);
            }
            AiRandom random = CreateAiRandom(seed);
            // The three draws run in this order: doctrine, harvester target, first attack size.
            string doctrine = DOCTRINES[RandomBelow(random, DOCTRINES.Length)];
            int harvesterTarget = HARVESTER_BASE_TARGET + RandomBelow(random, HARVESTER_EXTRA_CHOICES);
            int firstAttackSize = AI_HABITS.firstAttackMin + RandomBelow(random, AI_HABITS.firstAttackChoices);
            AiProfile profile = new AiProfile
            {
                doctrine = doctrine,
                harvesterTarget = harvesterTarget,
                firstAttackSize = firstAttackSize,
            };
            BrainState state = new BrainState
            {
                player = player,
                profile = profile,
                random = random,
                seq = 0,
                lastThinkTick = NONE,
                bound = null,
                attackSize = profile.firstAttackSize,
                attacking = false,
                launchSize = 0,
                targetSkip = 0,
                lastProgressTick = 0,
                lastEnemyStructureHp = 0,
                defending = false,
                lastArmyCount = 0,
                lastGrowthTick = 0,
                pendingPick = NONE,
                seenEnemyStructure = false,
                scout = NONE,
                searchIndex = 0,
                launched = false,
                threatCount = 0,
                rebuildType = NONE,
                rebuildSince = 0,
                minedOutSince = NONE,
            };
            return new AiBrain(player, profile, (world, issue) => Think(state, starts, faction, world, issue));
        }

        private static void Think(BrainState state, StartTile[] starts, Rts.Data.FactionData faction, WorldState world, IssueCommand issue)
        {
            // Binds before the tick filter, as the TS does: the first call binds (and may throw) on any tick.
            BoundWorld bound = BindWorld(state, starts, faction, world);
            int tick = world.tick;
            if (tick < state.player || (tick - state.player) % THINK_INTERVAL != 0) return;
            if (tick == state.lastThinkTick)
            {
                throw new SimException("computer player " + state.player + ": think called twice at tick " + tick);
            }
            state.lastThinkTick = tick;
            if (world.defeated[state.player] == 1) return;

            WorldScan scan = bound.scan;
            ScanWorld(world, state.player, bound.roles, scan);
            NotePeaks(bound);
            Turn turn = new Turn
            {
                world = world,
                bound = bound,
                issue = issue,
                budget = world.credits[state.player],
                units = scan.units + scan.queued,
            };
            BuildStructures(state, turn);
            TrainHarvesters(state, turn);
            Research(state, turn);
            TrainArmy(state, turn);
            ScoutEnemyStart(state, turn);
            CapturePoints(state, turn);
            FireSuperweapon(state, turn);
            // Rank powers (section 3.4): Ai/PowersModule.cs.
            int enemy = EnemyStartPlayer(state, world);
            PowersModule.UsePowers(
                new PowerContext { world = world, player = state.player, order = faction.powerOrder ?? new int[0], scan = scan, attacking = state.attacking, enemyX = enemy == NONE ? 0 : bound.startX[enemy], enemyY = enemy == NONE ? 0 : bound.startY[enemy] },
                command =>
                {
                    command.seq = state.seq;
                    Send(state, turn, command);
                });
            CommandArmy(state, turn);
            FreeStuckHarvesters(state, turn);
        }

        /// The first think binds the brain to its world; a later think with another world is an error.
        private static BoundWorld BindWorld(BrainState state, StartTile[] starts, Rts.Data.FactionData faction, WorldState world)
        {
            if (state.bound != null)
            {
                if (!object.ReferenceEquals(state.bound.world, world))
                {
                    throw new SimException("computer player " + state.player + ": think called with a different world");
                }
                return state.bound;
            }
            SimConfig config = world.config;
            if (state.player >= config.playerTeams.Length)
            {
                throw new SimException(
                    "computer player: player " + state.player + " is not in a world of " + config.playerTeams.Length + " players");
            }
            if (starts.Length != config.playerTeams.Length)
            {
                throw new SimException("computer player: " + starts.Length + " start tiles for a world of " + config.playerTeams.Length + " players");
            }
            Roles roles = FindRoles(config.unitTypes, faction);
            // The start tile is the top-left tile of a headquarters footprint.
            int half = (roles.footprint[roles.headquartersType] * FP_ONE) >> 1;
            // TS: Int32Array.from(starts, ...). A map tile times 1024 plus a half footprint stays below 2^23: int.
            int[] startX = new int[starts.Length];
            int[] startY = new int[starts.Length];
            for (int p = 0; p < starts.Length; p++)
            {
                startX[p] = starts[p].tileX * FP_ONE + half;
                startY[p] = starts[p].tileY * FP_ONE + half;
            }
            int width = config.map.width;
            int height = config.map.height;
            HomePoint home = HomeTile(world, state.player, roles);
            int centreX = (width * FP_ONE) >> 1;
            int centreY = (height * FP_ONE) >> 1;
            CapturePoint[] points = config.capturePoints ?? new CapturePoint[0];
            int[] pointX = new int[points.Length];
            int[] pointY = new int[points.Length];
            byte[] nearPoint = new byte[points.Length];
            for (int k = 0; k < points.Length; k++)
            {
                pointX[k] = points[k].tileX * FP_ONE + (FP_ONE >> 1);
                pointY[k] = points[k].tileY * FP_ONE + (FP_ONE >> 1);
                long dx = pointX[k] - home.x;
                long dy = pointY[k] - home.y;
                nearPoint[k] = (byte)(dx * dx + dy * dy <= (long)CAPTURE_REACH * CAPTURE_REACH ? 1 : 0);
            }
            // JS: Math.trunc of a quotient that can be negative; C# int '/' cuts toward zero.
            // |(centre - home) * 30| < 2^22 * 30 < 2^27: int.
            state.bound = new BoundWorld
            {
                world = world,
                roles = roles,
                typeWeight = DoctrineWeights(state.profile.doctrine, roles),
                scan = CreateScan(world.capacity, roles.typeCount),
                blocked = new byte[width * height],
                stagingX = home.x + ((centreX - home.x) * STAGING_PERCENT) / 100,
                stagingY = home.y + ((centreY - home.y) * STAGING_PERCENT) / 100,
                startX = startX,
                startY = startY,
                pointX = pointX,
                pointY = pointY,
                nearPoint = nearPoint,
                heldPoint = new byte[points.Length],
                captors = Js.Filled(points.Length, NONE),
                searchX = new int[starts.Length][],
                searchY = new int[starts.Length][],
                memberSerial = new uint[world.capacity],
                peakOfType = new int[roles.typeCount],
                isAir = new byte[config.unitTypes.Length],
                isVital = new byte[config.unitTypes.Length],
            };
            // TS: Uint8Array.from(config.unitTypes, ...).
            for (int t = 0; t < config.unitTypes.Length; t++)
            {
                UnitTypeDef def = config.unitTypes[t];
                state.bound.isAir[t] = (byte)(def.air != null ? 1 : 0);
                // TS: survival is optional, default true (survival !== false).
                state.bound.isVital[t] = (byte)(def.structure != null && def.structure.survival != false ? 1 : 0);
            }
            for (int p = 0; p < starts.Length; p++)
            {
                SearchWaypoints(world, state.bound.startX[p], state.bound.startY[p], out state.bound.searchX[p], out state.bound.searchY[p]);
            }
            return state.bound;
        }

        /// Tile centres on square rings around a start centre (sx, sy), SEARCH_STEP apart, ring by ring from the start
        /// outward, each ring row by row; only passable tiles inside the map. On the far half of the map the offsets turn
        /// with it, so the list of a far start is the half turn of the list of the matching near start.
        private static void SearchWaypoints(WorldState world, int sx, int sy, out int[] xsOut, out int[] ysOut)
        {
            int width = world.config.map.width;
            int height = world.config.map.height;
            byte[] passable = world.config.map.passable;
            int sign = SymmetryModule.IsFarPoint(sx, sy, width, height) ? -1 : 1;
            int rings = (Js.Max(width, height) * FP_ONE + SEARCH_STEP - 1) / SEARCH_STEP;
            List<int> xs = new List<int>();
            List<int> ys = new List<int>();
            for (int r = 0; r <= rings; r++)
            {
                for (int dy = -r; dy <= r; dy++)
                {
                    for (int dx = -r; dx <= r; dx++)
                    {
                        if (dx != -r && dx != r && dy != -r && dy != r) continue; // on ring r only
                        long x = sx + (long)sign * ((long)dx * SEARCH_STEP + (FP_ONE >> 1));
                        long y = sy + (long)sign * ((long)dy * SEARCH_STEP + (FP_ONE >> 1));
                        if (x < 0 || y < 0 || x >= (long)width * FP_ONE || y >= (long)height * FP_ONE) continue;
                        if (passable[(int)(y / FP_ONE) * width + (int)(x / FP_ONE)] != 1) continue;
                        xs.Add((int)x);
                        ys.Add((int)y);
                    }
                }
            }
            xsOut = xs.ToArray();
            ysOut = ys.ToArray();
        }

        /// Centre of the player's first structure at the time of binding: its home for staging.
        private static HomePoint HomeTile(WorldState world, int player, Roles roles)
        {
            for (int i = 0; i < world.highWater; i++)
            {
                if (world.alive[i] == 1 && world.owner[i] == player && roles.isStructure[world.typeIndex[i]] == 1)
                {
                    return new HomePoint { x = world.x[i], y = world.y[i] };
                }
            }
            throw new SimException("computer player " + player + ": owns no structure when it first thinks");
        }

        /// The faction's army weight of each type times the doctrine's weight of its producer's place in
        /// the build order; "infantry" favours the first producer of the order, "vehicles" the second (the
        /// vehicle building; the tech building trains nothing and the air building comes last).
        private static int[] DoctrineWeights(string doctrine, Roles roles)
        {
            int[] weights = new int[roles.typeCount];
            const int vehicles = 1;
            for (int t = 0; t < roles.typeCount; t++)
            {
                int category = roles.category[t];
                if (category == NONE) continue;
                int doctrineWeight = PLAIN_WEIGHT;
                if (doctrine == "mixed") doctrineWeight = MIXED_WEIGHT;
                else if (doctrine == "infantry" ? category == 0 : category == vehicles) doctrineWeight = FAVOURED_WEIGHT;
                // Both factors are at most 100: the product fits an int.
                weights[t] = doctrineWeight * roles.armyWeight[t];
            }
            return weights;
        }

        private static void Send(BrainState state, Turn turn, Command command)
        {
            turn.issue(turn.world, command);
            state.seq += 1;
        }

        // TS: units is ArrayLike<number> (an Int32Array or a number[]); both are int[] here (List<int> callers pass ToArray()).
        private static void AttackMove(BrainState state, Turn turn, int[] units, int count, int x, int y)
        {
            if (count == 0) return;
            int[] list = new int[count];
            for (int k = 0; k < count; k++) list[k] = units[k];
            Send(state, turn, new Command
            {
                tick = turn.world.tick,
                player = state.player,
                seq = state.seq,
                type = "attackMove",
                units = list,
                x = x,
                y = y,
            });
        }

        /// Squared distance from entity i to the fixed-point point (x, y); below 2^53 on any valid map.
        // long: positions are in [0, 2^22) (MAX_MAP_SIDE 4096 tiles), so |dx|, |dy| < 2^22 and the sum
        // of squares stays below 2^45; an int product would overflow in the checked build.
        private static long DistSq(WorldState world, int i, int x, int y)
        {
            int dx = world.x[i] - x;
            int dy = world.y[i] - y;
            return (long)dx * dx + (long)dy * dy;
        }

        private static bool RequirementsMet(Roles roles, WorldScan scan, int typeIndex)
        {
            foreach (int r in roles.requires[typeIndex])
            {
                if (scan.completeOfType[r] == 0) return false;
            }
            return true;
        }

        private static bool UnderUnitCap(Turn turn)
        {
            int? cap = turn.world.config.maxUnitsPerPlayer;
            return cap == null || turn.units < cap.Value;
        }

        // ---- Rule 2: build order ----

        /// The first structure of the build order that the player does not have; NONE when it has them all.
        private static int NextInBuildOrder(Roles roles, WorldScan scan)
        {
            foreach (int t in roles.buildOrder)
            {
                if (scan.liveOfType[t] == 0) return t;
            }
            return NONE;
        }

        /// At most one build per think: a lost key structure first (rule 12, LostKeyStructure), waiting for its credits;
        /// then power, while the ready supply is below the demand plus one consumer (rule 4): one power source at a time,
        /// and no other structure until it is ready; then the next structure of the build order; then the income
        /// buildings, the superweapon, and, once it has attacked, the faction's defences.
        private static void BuildStructures(BrainState state, Turn turn)
        {
            Roles roles = turn.bound.roles;
            WorldScan scan = turn.bound.scan;
            NoteRebuild(state, turn);
            if (scan.anchor == NONE) return;
            int lost = state.rebuildType;
            // While it saves, nothing else is built; a lost structure without a free site (an income building whose seep is
            // taken) does not hold up the rest.
            if (lost != NONE && (TryBuild(state, turn, lost) || (SavingToRebuild(state, turn) && turn.budget < roles.cost[lost]))) return;
            if (roles.powerSource != NONE && scan.readySupply < scan.plannedDemand + PowerMargin(turn))
            {
                if (scan.pendingPower == 0) AddPowerSource(state, turn);
                return;
            }
            int next = NextInBuildOrder(roles, scan);
            if (next != NONE)
            {
                TryBuild(state, turn, next);
                return;
            }
            // Income buildings once the build order stands (section 3.10), the superweapon (section 3.6), then the defences once it has attacked.
            if (scan.liveOfType[roles.income] < roles.incomeCount && TryBuild(state, turn, roles.income)) return;
            if (WantsSuperweapon(turn) && TryBuild(state, turn, roles.superweapon)) return;
            if (state.launched && roles.defence != NONE && scan.liveOfType[roles.defence] < roles.defenceCount) TryBuild(state, turn, roles.defence);
        }

        /// Rule 4's "one consumer": the largest demand of the build order and defence, or the superweapon's once it is next to build.
        private static int PowerMargin(Turn turn)
        {
            Roles roles = turn.bound.roles;
            WorldScan scan = turn.bound.scan;
            bool superweaponNext = WantsSuperweapon(turn) && NextInBuildOrder(roles, scan) == NONE && RequirementsMet(roles, scan, roles.superweapon);
            return superweaponNext ? Js.Max(roles.powerMargin, -roles.power[roles.superweapon]) : roles.powerMargin;
        }

        // ---- Rule 12 of milestone-1 section 3.8: rebuild ----

        /// Keeps, per structure type, the most the player has had at once.
        private static void NotePeaks(BoundWorld bound)
        {
            WorldScan scan = bound.scan;
            int[] peakOfType = bound.peakOfType;
            for (int t = 0; t < peakOfType.Length; t++) peakOfType[t] = Js.Max(peakOfType[t], scan.liveOfType[t]);
        }

        /// The key structure the player has lost and rebuilds first, in this order: the headquarters (the drop-off that
        /// trains harvesters: without it there is no income, and most structures require it), a power structure while power
        /// is short, a production or tech structure of the build order, then an income building. NONE when it has lost none.
        private static int LostKeyStructure(Turn turn)
        {
            Roles roles = turn.bound.roles;
            WorldScan scan = turn.bound.scan;
            int[] peakOfType = turn.bound.peakOfType;
            if (scan.liveOfType[roles.headquartersType] == 0) return roles.headquartersType;
            int power = roles.powerSource;
            if (
                power != NONE &&
                roles.isStructure[power] == 1 &&
                scan.liveOfType[power] < peakOfType[power] &&
                scan.pendingPower == 0 &&
                scan.readySupply < scan.plannedDemand + PowerMargin(turn))
            {
                return power;
            }
            foreach (int t in roles.buildOrder)
            {
                if (scan.liveOfType[t] == 0 && peakOfType[t] > 0) return t;
            }
            if (scan.liveOfType[roles.income] < Js.Min(peakOfType[roles.income], roles.incomeCount)) return roles.income;
            return NONE;
        }

        /// Keeps the lost key structure to rebuild, and the tick it became the one.
        private static void NoteRebuild(BrainState state, Turn turn)
        {
            int lost = LostKeyStructure(turn);
            if (lost == state.rebuildType) return;
            state.rebuildType = lost;
            state.rebuildSince = turn.world.tick;
        }

        /// The army keeps back the cost of a lost key structure for rebuildSaveTicks; after that the structure is rebuilt
        /// only once the credits are there anyway. A player whose income cannot pay for it soon would starve its army for good.
        private static bool SavingToRebuild(BrainState state, Turn turn)
        {
            return state.rebuildType != NONE && turn.world.tick - state.rebuildSince < AI_HABITS.rebuildSaveTicks;
        }

        // ---- Rule 3: upgrades ----

        /// The first upgrade of the faction's order that the player has not researched (it may be queued); NONE when all are done.
        private static int NextUpgrade(BrainState state, Turn turn)
        {
            // A world made without upgrades (tests) researches nothing.
            if (turn.world.config.upgrades == null) return NONE;
            foreach (int u in turn.bound.roles.upgradeOrder)
            {
                if (UpgradesModule.ResearchState(turn.world, state.player, u) != UpgradesModule.RESEARCH_DONE) return u;
            }
            return NONE;
        }

        /// One research at a time, in the faction's order, in a complete tech building, once it can pay.
        private static void Research(BrainState state, Turn turn)
        {
            Roles roles = turn.bound.roles;
            WorldScan scan = turn.bound.scan;
            int u = NextUpgrade(state, turn);
            if (u == NONE || scan.completeOfType[roles.tech] == 0 || UpgradesModule.ResearchState(turn.world, state.player, u) == UpgradesModule.RESEARCH_QUEUED) return;
            int cost = turn.world.config.upgrades[u].cost;
            if (turn.budget < cost) return;
            int lab = ShortestQueue(turn, (structureType) => structureType == roles.tech, QUEUE_LIMIT);
            if (lab == NONE) return;
            Send(state, turn, new Command { tick = turn.world.tick, player = state.player, seq = state.seq, type = "train", structure = lab, typeIndex = roles.typeCount + u });
            turn.budget -= cost;
            scan.queueLength[lab] += 1;
        }

        /// What the army keeps back: a lost key structure for a while (rule 12, SavingToRebuild), else the next structure of
        /// the build order, else the first superweapon once the income buildings stand and it can be built, else the next
        /// upgrade to start.
        private static int ReserveFor(BrainState state, Turn turn)
        {
            Roles roles = turn.bound.roles;
            WorldScan scan = turn.bound.scan;
            if (SavingToRebuild(state, turn)) return roles.cost[state.rebuildType];
            int next = NextInBuildOrder(roles, scan);
            // A lost structure of the build order is saved for only while SavingToRebuild; one never built, always.
            if (next != NONE) return turn.bound.peakOfType[next] == 0 ? roles.cost[next] : 0;
            // Rule 12: only the first superweapon is saved for; a lost one would starve the army again and again.
            bool firstSuperweapon = roles.superweapon != NONE && turn.bound.peakOfType[roles.superweapon] == 0;
            if (firstSuperweapon && WantsSuperweapon(turn) && scan.liveOfType[roles.income] >= roles.incomeCount && RequirementsMet(roles, scan, roles.superweapon))
            {
                return roles.cost[roles.superweapon];
            }
            int u = NextUpgrade(state, turn);
            if (u == NONE || UpgradesModule.ResearchState(turn.world, state.player, u) == UpgradesModule.RESEARCH_QUEUED) return 0;
            return turn.world.config.upgrades[u].cost;
        }

        /// Builds the power structure, or trains the power unit (Iraq's Generator Truck, which stays parked where it appears).
        private static void AddPowerSource(BrainState state, Turn turn)
        {
            Roles roles = turn.bound.roles;
            int type = roles.powerSource;
            if (roles.isStructure[type] == 1)
            {
                TryBuild(state, turn, type);
                return;
            }
            if (turn.budget < roles.cost[type] || !UnderUnitCap(turn)) return;
            int producer = ShortestQueue(turn, structureType => roles.trainsPower[structureType] == 1, HARVESTER_QUEUE_LIMIT);
            if (producer != NONE) Train(state, turn, producer, type);
        }

        private static bool TryBuild(BrainState state, Turn turn, int typeIndex)
        {
            Roles roles = turn.bound.roles;
            WorldScan scan = turn.bound.scan;
            byte[] blocked = turn.bound.blocked;
            int cost = roles.cost[typeIndex];
            if (turn.budget < cost || !RequirementsMet(roles, scan, typeIndex)) return false;
            int site =
                roles.onSeep[typeIndex] == 1
                    ? FindSeepSite(turn.world, state.player, roles, typeIndex, scan.anchor)
                    : FindSite(turn.world, state.player, roles, typeIndex, scan.anchor, blocked);
            if (site == NO_SITE) return false;
            int width = turn.world.config.map.width;
            // JS: Math.floor(site / width); both sides are non-negative here, so C# '/' gives the same.
            Send(state, turn, new Command
            {
                tick = turn.world.tick,
                player = state.player,
                seq = state.seq,
                type = "build",
                typeIndex = typeIndex,
                tileX = site % width,
                tileY = site / width,
            });
            turn.budget -= cost;
            return true;
        }

        // ---- Rule 7 of milestone-1 section 3.8: the superweapon ----

        /// The faction has a superweapon, the match option allows it, and the player has none (at most one each).
        private static bool WantsSuperweapon(Turn turn)
        {
            Roles roles = turn.bound.roles;
            return roles.superweapon != NONE && turn.world.config.superweapons != false && turn.bound.scan.liveOfType[roles.superweapon] == 0;
        }

        /// A charged own superweapon fires: a reinforce at the own anchor structure nearest to a known enemy
        /// structure (else to the enemy start); a strike at the known enemy position worth the most within
        /// its reach (fog rule: structures seen now or remembered, units seen now). No target, no use.
        private static void FireSuperweapon(BrainState state, Turn turn)
        {
            WorldState world = turn.world;
            Roles roles = turn.bound.roles;
            WorldScan scan = turn.bound.scan;
            if (roles.superweapon == NONE) return;
            SuperweaponDef sw = world.config.unitTypes[roles.superweapon].structure.superweapon;
            for (int k = 0; k < scan.structureCount; k++)
            {
                int s = scan.structures[k];
                if (world.typeIndex[s] != roles.superweapon || world.constructionLeft[s] != 0 || SuperweaponsModule.SuperweaponCharge(world, s) != 0) continue;
                int[] target = sw.aim == SW_AIM_REINFORCE ? ReinforceTarget(state, turn, sw) : StrikeTarget(state, turn, sw);
                if (target == null) continue;
                Send(state, turn, new Command { tick = world.tick, player = state.player, seq = state.seq, type = "fire", structure = s, x = target[0], y = target[1] });
            }
        }

        /// The centre of the own complete anchor structure nearest to a known enemy structure (else to the enemy start); ties to the lower index.
        /// TS returns { x, y } | null; C# a pair [x, y] or null.
        private static int[] ReinforceTarget(BrainState state, Turn turn, SuperweaponDef sw)
        {
            WorldState world = turn.world;
            WorldScan scan = turn.bound.scan;
            int enemy = EnemyStartPlayer(state, world);
            int best = NONE;
            long bestDistSq = 0;
            for (int k = 0; k < scan.structureCount; k++)
            {
                int s = scan.structures[k];
                if (world.constructionLeft[s] != 0 || !Includes(sw.anchors, (int)world.typeIndex[s])) continue;
                long d = enemy == NONE ? 0 : DistSq(world, s, turn.bound.startX[enemy], turn.bound.startY[enemy]);
                foreach (StructureMemory m in scan.enemyStructures) d = Js.Min(d, DistSq(world, s, m.x, m.y));
                if (best == NONE || d < bestDistSq)
                {
                    best = s;
                    bestDistSq = d;
                }
            }
            return best == NONE ? null : new[] { world.x[best], world.y[best] };
        }

        /// The known enemy (a structure the player remembers, else a unit it sees now) whose position
        /// scores the most: the summed cost of the known enemies within the superweapon's reach of it. A
        /// unit aim counts and aims at units only. null without a score above 0. Ties to the first found.
        private static int[] StrikeTarget(BrainState state, Turn turn, SuperweaponDef sw)
        {
            WorldState world = turn.world;
            Roles roles = turn.bound.roles;
            WorldScan scan = turn.bound.scan;
            bool unitsOnly = sw.aim == SW_AIM_UNIT;
            long reach = unitsOnly ? sw.spread : (long)sw.radius + sw.spread;
            int[] teams = world.config.playerTeams;
            List<int> seen = new List<int>();
            for (int i = 0; i < world.highWater; i++)
            {
                if (world.alive[i] != 1 || teams[world.owner[i]] == teams[state.player] || roles.isStructure[world.typeIndex[i]] == 1) continue;
                if (VisionModule.SeesEntity(world, state.player, i)) seen.Add(i);
            }
            // Per known enemy: x, y, cost, edge.
            List<int[]> known = new List<int[]>();
            if (!unitsOnly)
            {
                // A remembered structure is aimed at where it was last seen.
                foreach (StructureMemory m in scan.enemyStructures) known.Add(new[] { m.x, m.y, roles.cost[m.typeIndex], (roles.footprint[m.typeIndex] * FP_ONE) >> 1 });
            }
            foreach (int i in seen) known.Add(new[] { world.x[i], world.y[i], roles.cost[world.typeIndex[i]], 0 });
            int best = -1;
            long bestScore = 0;
            for (int c = 0; c < known.Count; c++)
            {
                long score = 0;
                foreach (int[] e in known)
                {
                    long r = reach + e[3];
                    if (PointDistSq(known[c][0], known[c][1], e[0], e[1]) <= r * r) score += e[2];
                }
                if (score > bestScore)
                {
                    best = c;
                    bestScore = score;
                }
            }
            return best == -1 ? null : new[] { known[best][0], known[best][1] };
        }

        // ---- Rule 1: economy ----

        private static void TrainHarvesters(BrainState state, Turn turn)
        {
            Roles roles = turn.bound.roles;
            WorldScan scan = turn.bound.scan;
            int type = roles.harvesterType;
            int cost = roles.cost[type];
            // resourcesLeft is a long (up to ~4.1e12); cost * 2 <= 2e6 is an int.
            if (scan.resourcesLeft < cost * HARVESTER_PAYBACK_FACTOR) return;
            int count = scan.harvesters + scan.queuedHarvesters;
            while (count < state.profile.harvesterTarget && turn.budget >= cost && UnderUnitCap(turn))
            {
                int producer = ShortestQueue(turn, structureType => roles.trainsHarvester[structureType] == 1, HARVESTER_QUEUE_LIMIT);
                if (producer == NONE) return;
                Train(state, turn, producer, type);
                count += 1;
            }
        }

        /// The own complete structure accepted by `accepts` with the shortest queue below `limit`; ties to the lower index.
        private static int ShortestQueue(Turn turn, Func<int, bool> accepts, int limit)
        {
            return ShortestQueue(turn, (structureType, structure) => accepts(structureType), limit);
        }

        /// TS: accepts(structureType, structure); the overload above is the one-argument form.
        private static int ShortestQueue(Turn turn, Func<int, int, bool> accepts, int limit)
        {
            WorldState world = turn.world;
            WorldScan scan = turn.bound.scan;
            int best = NONE;
            for (int k = 0; k < scan.structureCount; k++)
            {
                int s = scan.structures[k];
                if (world.constructionLeft[s] != 0 || !accepts(world.typeIndex[s], s) || scan.queueLength[s] >= limit) continue;
                if (best == NONE || scan.queueLength[s] < scan.queueLength[best]) best = s;
            }
            return best;
        }

        private static void Train(BrainState state, Turn turn, int structure, int typeIndex)
        {
            Send(state, turn, new Command
            {
                tick = turn.world.tick,
                player = state.player,
                seq = state.seq,
                type = "train",
                structure = structure,
                typeIndex = typeIndex,
            });
            turn.budget -= turn.bound.roles.cost[typeIndex];
            turn.units += 1;
            turn.bound.scan.queueLength[structure] += 1;
        }

        // ---- Rule 3: army production ----

        /// While a production structure has fewer than ARMY_QUEUE_TARGET entries, train a combat
        /// unit picked by the doctrine weights, keeping back the cost of the next structure of the
        /// build order or of the next upgrade (ReserveFor). A pick that cannot be paid yet is kept for
        /// the next think, so cheap units do not crowd out expensive ones. Once the map is mined out and no cargo is on its way, a
        /// player without an income building spends what it has left on what it can afford.
        private static void TrainArmy(BrainState state, Turn turn)
        {
            Roles roles = turn.bound.roles;
            WorldScan scan = turn.bound.scan;
            bool broke = scan.resourcesLeft == 0 && scan.cargo == 0;
            int reserve = broke ? 0 : ReserveFor(state, turn);
            List<int> candidates = new List<int>();
            while (UnderUnitCap(turn))
            {
                TrainableCombatTypes(turn, candidates);
                if (candidates.Count == 0) return;
                if (!candidates.Contains(state.pendingPick)) state.pendingPick = WeightedPick(state, turn, candidates);
                int pick = state.pendingPick;
                if (turn.budget - reserve < roles.cost[pick])
                {
                    // An income building still pays: it saves for the pick rather than buy only the cheapest type, an army that
                    // may not be able to fight what is left (ground troops against aircraft).
                    if (!broke || scan.liveOfType[roles.income] > 0) return;
                    // TS: candidates.filter(...), in the same order.
                    List<int> affordable = new List<int>();
                    foreach (int t in candidates)
                    {
                        if (roles.cost[t] <= turn.budget) affordable.Add(t);
                    }
                    if (affordable.Count == 0) return;
                    pick = WeightedPick(state, turn, affordable);
                }
                // The producer is never NONE: pick comes from candidates, which pass the same filter.
                int producer = ShortestQueue(
                    turn,
                    (structureType, s) => Js.Includes(roles.trainsCombat[structureType], pick) && HasPadFor(turn, s, pick),
                    ARMY_QUEUE_TARGET);
                Train(state, turn, producer, pick);
                state.pendingPick = NONE;
            }
        }

        /// Combat types that a complete own structure with a short queue can train now, ascending.
        /// The TS parameter `out` is `out_` here: `out` is a C# keyword.
        private static void TrainableCombatTypes(Turn turn, List<int> out_)
        {
            WorldState world = turn.world;
            Roles roles = turn.bound.roles;
            WorldScan scan = turn.bound.scan;
            out_.Clear();
            for (int k = 0; k < scan.structureCount; k++)
            {
                int s = scan.structures[k];
                if (world.constructionLeft[s] != 0 || scan.queueLength[s] >= ARMY_QUEUE_TARGET) continue;
                foreach (int t in roles.trainsCombat[world.typeIndex[s]])
                {
                    if (!out_.Contains(t) && RequirementsMet(roles, scan, t) && HasPadFor(turn, s, t)) out_.Add(t);
                }
            }
            Js.StableSort(out_, (a, b) => Js.Compare(a, b));
        }

        /// A jet needs a free pad of its building (section 3.5): the pads free in the world, less the
        /// entries this think already added to the queue (counted as jets, to be safe). Other types always fit.
        private static bool HasPadFor(Turn turn, int s, int typeIndex)
        {
            if (turn.bound.roles.clip[typeIndex] == 0) return true;
            int added = turn.bound.scan.queueLength[s] - ProductionModule.ProductionQueueLength(turn.world, s);
            return AirModule.FreePads(turn.world, s) - added > 0;
        }

        private static int WeightedPick(BrainState state, Turn turn, List<int> candidates)
        {
            int[] weights = turn.bound.typeWeight;
            int total = 0;
            foreach (int t in candidates) total += weights[t];
            int roll = RandomBelow(state.random, total);
            foreach (int t in candidates)
            {
                roll -= weights[t];
                if (roll < 0) return t;
            }
            throw new SimException("weightedPick: the roll is outside the total weight");
        }

        // ---- Rules 4 to 6: staging, attack, defence ----

        private static void CommandArmy(BrainState state, Turn turn)
        {
            WorldScan scan = turn.bound.scan;
            int tick = turn.world.tick;
            // Growth counts every own unit but the harvesters: aircraft that leave the army lists to rearm and come back are
            // not growth, or an army with aircraft would never count as stalled.
            int units = scan.units - scan.harvesters;
            if (units > state.lastArmyCount) state.lastGrowthTick = tick;
            state.lastArmyCount = units;

            bool minedOut = scan.resourcesLeft == 0 && scan.cargo == 0;
            if (!minedOut) state.minedOutSince = NONE;
            else if (state.minedOutSince == NONE) state.minedOutSince = tick;
            // Endgame: long after the map ran dry, neither side can save up an army; whoever commits ends the match.
            bool allIn = state.minedOutSince != NONE && tick - state.minedOutSince >= AI_HABITS.allInTicks;
            int threat = allIn && state.attacking ? NONE : NearestThreat(state, turn);
            if (state.attacking)
            {
                int members = ArmySplit(turn).members.Count;
                // Rule 11: a raid at least recallAllPercent of the attack's strength calls the whole attack back.
                if (threat != NONE && state.threatCount * 100 >= members * AI_HABITS.recallAllPercent) EndAttack(state, turn, false);
                else if (members * ATTACK_RETREAT_DIVISOR < state.launchSize) EndAttack(state, turn, threat == NONE);
            }
            if (state.attacking)
            {
                ContinueAttack(state, turn);
                if (threat != NONE) DefendDuringAttack(state, turn, threat);
                else
                {
                    state.defending = false;
                    if (allIn)
                    {
                        List<int> idle = IdleOf(turn.world, ArmySplit(turn).reserves);
                        Join(turn, idle);
                        state.launchSize += idle.Count;
                        SendToTarget(state, turn, idle, ArmySplit(turn).members);
                    }
                    else ReinforceAttack(state, turn);
                }
                return;
            }
            if (threat != NONE)
            {
                Defend(state, turn, threat);
                return;
            }
            state.defending = false;
            int army = scan.combatCount;
            // Rule 13: no attack before firstAttackTick; rule 10: a stalled army waits for regroupSize units, unless the map is
            // mined out and no cargo is on its way: then it cannot grow, and waiting would never end the match.
            bool ready = state.launched || tick >= AI_HABITS.firstAttackTick;
            bool stalled = army > 0 && (army >= AI_HABITS.regroupSize || minedOut) && tick - state.lastGrowthTick >= ARMY_STALL_TICKS;
            // Superiority needs a scouted enemy: an army that has seen nothing knows nothing of the enemy's. Rule 13: it waits
            // for the first attack, so the first few units are not sent across the map.
            bool superior =
                state.launched && state.seenEnemyStructure && army >= AI_HABITS.regroupSize && army >= SUPERIORITY_FACTOR * scan.enemyCombatKnown;
            // Once the map is mined out, failed attacks no longer raise the size it waits for above minedOutAttackSize: a broke
            // army that waits for 40 units never attacks again, and the match never ends.
            int size = minedOut ? Js.Min(state.attackSize, AI_HABITS.minedOutAttackSize) : state.attackSize;
            if (ready && (army >= size || stalled || superior || (allIn && army > 0))) LaunchAttack(state, turn);
            else SendIdleToStaging(state, turn);
        }

        private static bool IsMember(Turn turn, int i)
        {
            uint serial = turn.bound.memberSerial[i];
            return serial != 0 && serial == VisionModule.EntitySerials(turn.world)[i];
        }

        private static ArmySplitResult ArmySplit(Turn turn)
        {
            WorldScan scan = turn.bound.scan;
            List<int> members = new List<int>();
            List<int> reserves = new List<int>();
            for (int k = 0; k < scan.combatCount; k++)
            {
                int i = scan.combat[k];
                if (IsMember(turn, i)) members.Add(i);
                else reserves.Add(i);
            }
            return new ArmySplitResult { members = members, reserves = reserves };
        }

        private static void Join(Turn turn, List<int> units)
        {
            uint[] serials = VisionModule.EntitySerials(turn.world);
            foreach (int i in units) turn.bound.memberSerial[i] = serials[i];
        }

        private static List<int> IdleOf(WorldState world, List<int> units)
        {
            // TS: units.filter(...), in the same order.
            List<int> idle = new List<int>();
            foreach (int i in units)
            {
                if (world.state[i] == STATE_IDLE) idle.Add(i);
            }
            return idle;
        }

        private static void LaunchAttack(BrainState state, Turn turn)
        {
            WorldScan scan = turn.bound.scan;
            state.attacking = true;
            state.launched = true;
            state.defending = false;
            state.launchSize = scan.combatCount;
            state.targetSkip = 0;
            state.lastProgressTick = turn.world.tick;
            state.lastEnemyStructureHp = scan.enemyStructureHp;
            Array.Clear(turn.bound.memberSerial, 0, turn.bound.memberSerial.Length); // TS: memberSerial.fill(0)
            List<int> units = new List<int>();
            for (int k = 0; k < scan.combatCount; k++) units.Add(scan.combat[k]);
            Join(turn, units);
            SendToTarget(state, turn, units, units);
        }

        /// Every think of an attack sends its idle members to the target again, so the army hunts
        /// until no enemy structure is left. Without damage to any enemy structure for
        /// ATTACK_STALL_TICKS, all members move on to the next nearest structure.
        private static void ContinueAttack(BrainState state, Turn turn)
        {
            WorldScan scan = turn.bound.scan;
            int tick = turn.world.tick;
            List<int> members = ArmySplit(turn).members;
            if (scan.enemyStructureHp < state.lastEnemyStructureHp) state.lastProgressTick = tick;
            state.lastEnemyStructureHp = scan.enemyStructureHp;
            if (tick - state.lastProgressTick >= ATTACK_STALL_TICKS)
            {
                state.targetSkip += 1;
                // A search waypoint the army cannot reach or see is given up after the same time.
                if (scan.enemyStructures.Count == 0) state.searchIndex += 1;
                state.lastProgressTick = tick;
                SendToTarget(state, turn, members, members);
                return;
            }
            SendToTarget(state, turn, IdleOf(turn.world, members), members);
        }

        /// Rule 10: units that are not in the attack (new ones, and those back from defending) gather at the staging point,
        /// and join the attack once at least regroupSize of them stand there, and at least as many as the enemy combat units
        /// it knows of: a group smaller than the enemy's army only feeds it.
        private static void ReinforceAttack(BrainState state, Turn turn)
        {
            WorldState world = turn.world;
            int stagingX = turn.bound.stagingX;
            int stagingY = turn.bound.stagingY;
            List<int> idle = IdleOf(world, ArmySplit(turn).reserves);
            // TS: two idle.filter(...) calls, in the same order. STAGING_RADIUS * STAGING_RADIUS fits an int.
            List<int> gathered = new List<int>();
            List<int> far = new List<int>();
            foreach (int i in idle)
            {
                if (DistSq(world, i, stagingX, stagingY) <= STAGING_RADIUS * STAGING_RADIUS) gathered.Add(i);
                else far.Add(i);
            }
            AttackMove(state, turn, far.ToArray(), far.Count, stagingX, stagingY);
            if (gathered.Count < Js.Max(AI_HABITS.regroupSize, turn.bound.scan.enemyCombatKnown)) return;
            Join(turn, gathered);
            state.launchSize += gathered.Count;
            SendToTarget(state, turn, gathered, ArmySplit(turn).members);
        }

        private static void EndAttack(BrainState state, Turn turn, bool toStaging)
        {
            WorldScan scan = turn.bound.scan;
            int stagingX = turn.bound.stagingX;
            int stagingY = turn.bound.stagingY;
            state.attacking = false;
            state.defending = false;
            state.attackSize = Js.Min(ATTACK_SIZE_LIMIT, state.attackSize + ATTACK_SIZE_STEP);
            state.lastGrowthTick = turn.world.tick;
            if (toStaging) AttackMove(state, turn, scan.combat, scan.combatCount, stagingX, stagingY);
        }

        /// Attack-moves `units` to the known enemy structure that is the (targetSkip mod n)-th nearest
        /// to the mean position of `army` (rounded toward the map centre), by centre distance, among those that count for
        /// survival when it knows of any;
        /// ties go to the lower index. With no known enemy structure, to the enemy start, in groups of SEARCH_GROUP; once the
        /// player sees that the start holds nothing, to the next search waypoint it does not see now (SearchWaypoints).
        private static void SendToTarget(BrainState state, Turn turn, List<int> units, List<int> army)
        {
            WorldState world = turn.world;
            WorldScan scan = turn.bound.scan;
            if (units.Count == 0 || army.Count == 0) return;
            List<StructureMemory> known = scan.enemyStructures;
            if (known.Count == 0)
            {
                int enemy = EnemyStartPlayer(state, world);
                if (enemy == NONE) return;
                int[] xs = turn.bound.searchX[enemy];
                int[] ys = turn.bound.searchY[enemy];
                // Skip the waypoints the player sees now (at most one full round of the list).
                for (int k = 0; k < xs.Length && SeesPointNow(world, state.player, xs[state.searchIndex % xs.Length], ys[state.searchIndex % xs.Length]); k++)
                {
                    state.searchIndex += 1;
                }
                int w = state.searchIndex % xs.Length;
                bool atStart = w == 0;
                int x = atStart ? turn.bound.startX[enemy] : xs[w];
                int y = atStart ? turn.bound.startY[enemy] : ys[w];
                // Small groups: a large group stops as far out as its arrival radius, and may never see a structure at the start.
                for (int k = 0; k < units.Count; k += SEARCH_GROUP)
                {
                    int size = Js.Min(SEARCH_GROUP, units.Count - k);
                    int[] group = units.GetRange(k, size).ToArray(); // TS: units.slice(k, k + SEARCH_GROUP)
                    AttackMove(state, turn, group, size, x, y);
                }
                return;
            }
            int width = world.config.map.width;
            int height = world.config.map.height;
            // long: a sum of up to capacity positions below 2^22 each.
            long sumX = 0;
            long sumY = 0;
            foreach (int i in army)
            {
                sumX += world.x[i];
                sumY += world.y[i];
            }
            int meanX = SymmetricMean(sumX, army.Count, (width * FP_ONE) >> 1);
            int meanY = SymmetricMean(sumY, army.Count, (height * FP_ONE) >> 1);
            // Structures that count for survival first: a defence or an income building need not fall for the match to end.
            // TS: known.filter(...), in the same order.
            List<StructureMemory> vital = new List<StructureMemory>();
            foreach (StructureMemory m in known)
            {
                if (turn.bound.isVital[m.typeIndex] == 1) vital.Add(m);
            }
            List<StructureMemory> list = vital.Count > 0 ? vital : known;
            StructureMemory target = RankedNearest(list, meanX, meanY, state.targetSkip % list.Count);
            AttackMove(state, turn, units.ToArray(), units.Count, target.x, target.y);
        }

        private static bool SeesPointNow(WorldState world, int player, int x, int y)
        {
            return VisionModule.VisionAt(world, player, (y / FP_ONE) * world.config.map.width + x / FP_ONE) == VISION_SEEN;
        }

        /// The first undefeated player of another team: whose start the player scouts and attacks. NONE if there is none.
        private static int EnemyStartPlayer(BrainState state, WorldState world)
        {
            int[] teams = world.config.playerTeams;
            for (int p = 0; p < teams.Length; p++)
            {
                if (teams[p] != teams[state.player] && world.defeated[p] == 0) return p;
            }
            return NONE;
        }

        /// The mean of `count` positions whose sum is `sum`, rounded toward the map centre `centre`, so
        /// the mean of half-turned positions is the half-turned mean (Math.floor rounds down on both
        /// halves of the map).
        private static int SymmetricMean(long sum, int count, int centre)
        {
            // JS: Math.trunc of a quotient that can be negative; C# long '/' cuts toward zero.
            // The quotient is a mean of in-map positions minus the centre: it fits an int.
            long numerator = sum - (long)count * centre;
            return centre + (int)(numerator / count);
        }

        /// The structure of `list` at position `rank` when ordered by squared distance to (x, y), then entity index.
        private static StructureMemory RankedNearest(List<StructureMemory> list, int x, int y, int rank)
        {
            // JS: list.toSorted(...), a stable sorted copy. distSq(a) - distSq(b) || a.entity - b.entity;
            // Js.Compare keeps the sign of the long difference.
            List<StructureMemory> order = Js.Sorted(list, (a, b) =>
            {
                int c = Js.Compare(PointDistSq(a.x, a.y, x, y), PointDistSq(b.x, b.y, x, y));
                return c != 0 ? c : Js.Compare(a.entity, b.entity);
            });
            return order[rank];
        }

        // long: positions are in [0, 2^22), so the sum of squares stays below 2^45 (as DistSq).
        private static long PointDistSq(int ax, int ay, int bx, int by)
        {
            long dx = ax - bx;
            long dy = ay - by;
            return dx * dx + dy * dy;
        }

        // ---- Rule 2 of milestone-1 section 3.8: scouting ----

        /// Until the player has seen an enemy structure, its fastest combat unit (ties to the lower
        /// index) moves to the enemy start, and the army leaves it alone. A scout that stops before it
        /// gets there is sent again.
        private static void ScoutEnemyStart(BrainState state, Turn turn)
        {
            WorldState world = turn.world;
            Roles roles = turn.bound.roles;
            WorldScan scan = turn.bound.scan;
            if (scan.enemyStructures.Count > 0) state.seenEnemyStructure = true;
            if (state.seenEnemyStructure)
            {
                state.scout = NONE;
                return;
            }
            int enemy = EnemyStartPlayer(state, world);
            if (enemy == NONE) return;
            int scout = state.scout;
            bool kept = scout != NONE && world.alive[scout] == 1 && world.owner[scout] == state.player && roles.isCombat[world.typeIndex[scout]] == 1;
            if (!kept) state.scout = FastestCombatUnit(world, roles, scan);
            if (state.scout == NONE) return;
            if (!kept || world.state[state.scout] == STATE_IDLE)
            {
                int x = turn.bound.startX[enemy];
                int y = turn.bound.startY[enemy];
                Send(state, turn, new Command
                {
                    tick = world.tick,
                    player = state.player,
                    seq = state.seq,
                    type = "move",
                    units = new int[] { state.scout },
                    x = x,
                    y = y,
                });
            }
            LeaveArmy(world, scan, state.scout);
        }

        // ---- Rule 6 of milestone-1 section 3.8: capture points ----

        /// Each point it does not own and that is near its home or was once its own gets one infantry
        /// unit, the nearest of the army (ties to the lower index), kept from think to think; the unit is
        /// ordered again when it no longer has the capture order, and leaves the army while it captures.
        /// It reads only its own units and which points it owns, so it obeys the fog (rule 1).
        private static void CapturePoints(BrainState state, Turn turn)
        {
            WorldState world = turn.world;
            Roles roles = turn.bound.roles;
            WorldScan scan = turn.bound.scan;
            int[] captors = turn.bound.captors;
            for (int k = 0; k < captors.Length; k++)
            {
                if (world.pointOwner[k] == state.player)
                {
                    turn.bound.heldPoint[k] = 1;
                    captors[k] = NONE;
                    continue;
                }
                if (turn.bound.nearPoint[k] == 0 && turn.bound.heldPoint[k] == 0) continue;
                bool kept = captors[k] != NONE && roles.isInfantry[world.typeIndex[captors[k]]] == 1 && InArmy(scan, captors[k]);
                if (!kept) captors[k] = NearestInfantry(world, roles, scan, turn.bound.pointX[k], turn.bound.pointY[k]);
                int captor = captors[k];
                if (captor == NONE) continue;
                if (!kept || world.capturePoint[captor] != k)
                {
                    Send(state, turn, new Command
                    {
                        tick = world.tick,
                        player = state.player,
                        seq = state.seq,
                        type = "capture",
                        units = new int[] { captor },
                        point = k,
                    });
                }
                LeaveArmy(world, scan, captor);
            }
        }

        /// Unit `i` is in the army lists of this think: alive, own, and not the scout or another point's captor.
        private static bool InArmy(WorldScan scan, int i)
        {
            for (int k = 0; k < scan.combatCount; k++)
            {
                if (scan.combat[k] == i) return true;
            }
            return false;
        }

        private static int NearestInfantry(WorldState world, Roles roles, WorldScan scan, int x, int y)
        {
            int best = NONE;
            long bestDistSq = 0;
            for (int k = 0; k < scan.combatCount; k++)
            {
                int i = scan.combat[k];
                if (roles.isInfantry[world.typeIndex[i]] != 1) continue;
                long d = DistSq(world, i, x, y);
                if (best == NONE || d < bestDistSq)
                {
                    best = i;
                    bestDistSq = d;
                }
            }
            return best;
        }

        private static int FastestCombatUnit(WorldState world, Roles roles, WorldScan scan)
        {
            int best = NONE;
            for (int k = 0; k < scan.combatCount; k++)
            {
                int i = scan.combat[k];
                if (best == NONE || roles.speed[world.typeIndex[i]] > roles.speed[world.typeIndex[best]]) best = i;
            }
            return best;
        }

        /// Takes unit `i` out of the army lists of this think.
        private static void LeaveArmy(WorldState world, WorldScan scan, int i)
        {
            scan.combatCount = RemoveEntry(scan.combat, scan.combatCount, i);
            scan.idleCount = RemoveEntry(scan.idle, scan.idleCount, i);
            scan.armySumX -= world.x[i];
            scan.armySumY -= world.y[i];
        }

        /// Removes `value` from the first `count` entries of `list`, keeping the order; returns the new count.
        private static int RemoveEntry(int[] list, int count, int value)
        {
            int output = 0;
            for (int k = 0; k < count; k++)
            {
                if (list[k] != value) list[output++] = list[k];
            }
            return output;
        }

        /// Rule 11: the enemy ground combat unit seen now nearest to one of the player's structures, within structureGuard of
        /// that structure's edge, or to one of its harvesters on its own half of the map, within harvesterGuard; ties go to the
        /// lower index. NONE when there is none. Counts those enemies in state.threatCount.
        private static int NearestThreat(BrainState state, Turn turn)
        {
            WorldState world = turn.world;
            Roles roles = turn.bound.roles;
            WorldScan scan = turn.bound.scan;
            if (scan.enemyCombatCount == 0) return NONE;
            // Only the harvesters on the own half (nearer to the own start than to the enemy's): one that mines next to the
            // enemy base would otherwise call the attack back for good.
            int enemy = EnemyStartPlayer(state, world);
            int[] startX = turn.bound.startX;
            int[] startY = turn.bound.startY;
            List<int> harvesters = new List<int>();
            for (int i = 0; i < world.highWater; i++)
            {
                if (world.alive[i] != 1 || world.owner[i] != state.player || world.typeIndex[i] != roles.harvesterType) continue;
                if (enemy != NONE && DistSq(world, i, startX[enemy], startY[enemy]) <= DistSq(world, i, startX[state.player], startY[state.player])) continue;
                harvesters.Add(i);
            }
            int best = NONE;
            long bestDistSq = 0;
            int counted = NONE;
            state.threatCount = 0;
            // TS: the closure `consider`, inlined as a local function.
            void Consider(int e, long d, int reach)
            {
                if (d > (long)reach * reach) return;
                if (counted != e) state.threatCount += 1;
                counted = e;
                if (best == NONE || d < bestDistSq)
                {
                    best = e;
                    bestDistSq = d;
                }
            }
            for (int k = 0; k < scan.enemyCombatCount; k++)
            {
                int e = scan.enemyCombat[k];
                // An aircraft is left to the anti-air: an army sent after one it cannot hit would wait under it for good.
                if (turn.bound.isAir[world.typeIndex[e]] == 1) continue;
                for (int m = 0; m < scan.structureCount; m++)
                {
                    int s = scan.structures[m];
                    // reach <= 12288 + 4096 (MAX_FOOTPRINT 8): int.
                    Consider(e, DistSq(world, e, world.x[s], world.y[s]), AI_HABITS.structureGuard + ((roles.footprint[world.typeIndex[s]] * FP_ONE) >> 1));
                }
                foreach (int h in harvesters) Consider(e, DistSq(world, e, world.x[h], world.y[h]), AI_HABITS.harvesterGuard);
            }
            return best;
        }

        /// Without an attack, the whole army answers a new threat; while it lasts, idle units join it.
        private static void Defend(BrainState state, Turn turn, int threat)
        {
            WorldScan scan = turn.bound.scan;
            int[] x = turn.world.x;
            int[] y = turn.world.y;
            if (state.defending) AttackMove(state, turn, scan.idle, scan.idleCount, x[threat], y[threat]);
            else AttackMove(state, turn, scan.combat, scan.combatCount, x[threat], y[threat]);
            state.defending = true;
        }

        /// Rule 11 during an attack: at a new threat, the members of the attack within recallReach of it leave the attack and
        /// turn back, and every unit outside the attack (new ones included) goes to the threat; while it lasts, idle units
        /// outside the attack join it. The rest of the attack goes on; once the threat is gone, the defenders regroup (rule 10).
        private static void DefendDuringAttack(BrainState state, Turn turn, int threat)
        {
            WorldState world = turn.world;
            uint[] memberSerial = turn.bound.memberSerial;
            int tx = world.x[threat];
            int ty = world.y[threat];
            if (!state.defending)
            {
                foreach (int i in ArmySplit(turn).members)
                {
                    // recallReach * recallReach = 419,430,400: an int constant, compared with a long.
                    if (DistSq(world, i, tx, ty) > (long)AI_HABITS.recallReach * AI_HABITS.recallReach) continue;
                    memberSerial[i] = 0;
                    state.launchSize -= 1;
                }
                List<int> defenders = ArmySplit(turn).reserves;
                AttackMove(state, turn, defenders.ToArray(), defenders.Count, tx, ty);
            }
            else
            {
                List<int> idle = IdleOf(world, ArmySplit(turn).reserves);
                AttackMove(state, turn, idle.ToArray(), idle.Count, tx, ty);
            }
            state.defending = true;
        }

        /// New units, and units back from a fight, gather at the staging point.
        private static void SendIdleToStaging(BrainState state, Turn turn)
        {
            WorldState world = turn.world;
            WorldScan scan = turn.bound.scan;
            int stagingX = turn.bound.stagingX;
            int stagingY = turn.bound.stagingY;
            List<int> far = new List<int>();
            for (int k = 0; k < scan.idleCount; k++)
            {
                int i = scan.idle[k];
                // STAGING_RADIUS * STAGING_RADIUS = 37,748,736: an int constant, compared with a long.
                if (DistSq(world, i, stagingX, stagingY) > STAGING_RADIUS * STAGING_RADIUS) far.Add(i);
            }
            AttackMove(state, turn, far.ToArray(), far.Count, stagingX, stagingY);
        }

        // ---- Harvesters that block each other ----

        /// Two harvesters that meet exactly head-on stay stuck: each steps aside to its own right, so
        /// the two move apart.
        private static void FreeStuckHarvesters(BrainState state, Turn turn)
        {
            WorldState world = turn.world;
            WorldScan scan = turn.bound.scan;
            // Clamped to [1, side - 1] on each axis: a range that a half turn maps onto itself.
            int maxX = world.config.map.width * FP_ONE - 1;
            int maxY = world.config.map.height * FP_ONE - 1;
            for (int k = 0; k < scan.stuckCount; k++)
            {
                int i = scan.stuck[k];
                int facingDirection = ((world.facing[i] + (1 << (ANGLE_PER_DIRECTION_SHIFT - 1))) >> ANGLE_PER_DIRECTION_SHIFT) & 7;
                int side = (facingDirection + QUARTER_TURN_DIRECTIONS) & 7;
                int x = Js.Min(maxX, Js.Max(1, world.x[i] + DIRECTION_DX[side] * SIDESTEP));
                int y = Js.Min(maxY, Js.Max(1, world.y[i] + DIRECTION_DY[side] * SIDESTEP));
                Send(state, turn, new Command
                {
                    tick = world.tick,
                    player = state.player,
                    seq = state.seq,
                    type = "move",
                    units = new int[] { i },
                    x = x,
                    y = y,
                });
            }
        }
    }

    /// Which production structures the army favours: the first of the build order, the last, or all alike.
    /// TS: Doctrine = "infantry" | "vehicles" | "mixed"; it stays a string.
    public sealed class AiProfile
    {
        public string doctrine; // "infantry", "vehicles" or "mixed"
        public int harvesterTarget;
        public int firstAttackSize;
    }

    /// TS: IssueCommand = (world: World, command: AnyCommand) => void
    public delegate void IssueCommand(WorldState world, Command command);

    /// TS: AiBrain = { player; profile; think(world, issue) }. The think closure becomes a stored delegate.
    public sealed class AiBrain
    {
        public int player;
        public AiProfile profile;
        private readonly Action<WorldState, IssueCommand> think;

        public AiBrain(int player, AiProfile profile, Action<WorldState, IssueCommand> think)
        {
            this.player = player;
            this.profile = profile;
            this.think = think;
        }

        /// Thinks when world.tick is player + k * THINK_INTERVAL; passes every command to `issue`.
        public void Think(WorldState world, IssueCommand issue)
        {
            think(world, issue);
        }
    }

    /// Everything the brain keeps from one think to the next.
    internal sealed class BrainState
    {
        public int player;
        public AiProfile profile;
        public AiRandom random;
        public int seq;
        public int lastThinkTick;
        public BoundWorld bound; // null until the first think
        public int attackSize;
        public bool attacking;
        public int launchSize;
        public int targetSkip;
        public int lastProgressTick;
        public long lastEnemyStructureHp; // copy of WorldScan.enemyStructureHp (a sum of hp, can pass 2^31)
        public bool defending;
        public int lastArmyCount;
        public int lastGrowthTick;
        public int pendingPick;
        /// Until it has seen an enemy structure, one fast unit scouts the enemy start (rule 2).
        public bool seenEnemyStructure;
        public int scout;
        /// The waypoint of the enemy-start search list (BoundWorld.searchX) that the army searches next.
        public int searchIndex;
        /// Set by the first attack: the defences wait for it, so they do not slow the first army.
        public bool launched;
        /// Rule 11: how many enemy combat units NearestThreat found near the base at this think.
        public int threatCount;
        /// Rule 12: the lost key structure to rebuild (LostKeyStructure) or NONE, and the tick it became the one.
        public int rebuildType;
        public int rebuildSince;
        /// The tick from which the map has been mined out with no cargo on its way, or NONE.
        public int minedOutSince;
    }

    /// The world the brain plays in, with the buffers sized for it.
    internal sealed class BoundWorld
    {
        public WorldState world;
        public Roles roles;
        public int[] typeWeight; // TS Int32Array
        public WorldScan scan;
        public byte[] blocked; // TS Uint8Array, width * height
        public int stagingX;
        public int stagingY;
        /// Centre of each player's start structure, by player index.
        public int[] startX;
        public int[] startY;
        /// Per capture point: its centre, 1 when it is within CAPTURE_REACH of home, 1 once owned, its captor or NONE.
        public int[] pointX;
        public int[] pointY;
        public byte[] nearPoint;
        public byte[] heldPoint;
        public int[] captors;
        /// Per player: the search waypoints around its start (SearchWaypoints), as points.
        public int[][] searchX;
        public int[][] searchY;
        /// Per entity: the serial of the own unit when it joined the current attack (rule 10); 0 for none. TS Uint32Array.
        public uint[] memberSerial;
        /// Per type: the most structures of the type the player has had at once (rule 12: what it lost).
        public int[] peakOfType;
        /// Per type: 1 for an aircraft, which is no threat for rule 11 (ground troops cannot fight it).
        public byte[] isAir;
        /// Per type: 1 for a structure that counts for survival (section 3.9): the attack aims at these first.
        public byte[] isVital;
    }

    /// TS: ArmySplit = { members: number[]; reserves: number[] }. The own combat units of this think (army lists), split
    /// into the members of the current attack and the rest. The name ArmySplitResult is new in the port (ArmySplit is the
    /// function's name).
    internal sealed class ArmySplitResult
    {
        public List<int> members;
        public List<int> reserves;
    }

    /// Per-think working values.
    internal sealed class Turn
    {
        public WorldState world;
        public BoundWorld bound;
        public IssueCommand issue;
        public int budget;
        public int units; // own units plus queued entries, for the unit cap
    }

    /// TS: the anonymous return type { x: number; y: number } of homeTile. The name HomePoint is new in the port.
    internal sealed class HomePoint
    {
        public int x;
        public int y;
    }
}
