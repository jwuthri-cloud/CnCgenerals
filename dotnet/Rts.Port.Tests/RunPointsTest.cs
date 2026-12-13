// The test of Rts.Run.PointFeed (milestone-1 slice 5): the capture points as the viewer sees them. A watched session
// of spike-crossing, seed 4 (USA against China), seen by player 0: each computer player takes the Pump Station by its
// base; player 0 sees its own capture with a progress ring, the far pump stays neutral to it under the fog.
using System.IO;
using System.Text;
using Rts.Matches;
using Rts.Play;
using Rts.Run;
using Rts.Sim;

namespace Rts.Port.Tests
{
    public static class RunPointsTest
    {
        private const int OWN_PUMP = 0;   // the base pump of player 0 (maps/spike-crossing/map.json)
        private const int ENEMY_PUMP = 3; // the base pump of player 1

        public static void Run(string root, Report report)
        {
            string text = File.ReadAllText(Path.Combine(root, "maps", "spike-crossing", "map.json"), Encoding.UTF8);
            JsonValue json = JsonValue.Parse(text);
            MatchMap map = MapFileModule.ParseMapFile(json);
            Session session = SessionModule.CreateSession(new SessionOptions
            {
                seed = 4,
                map = map,
                mapSources = MapFileModule.ReadMapSources(json),
                humanPlayer = null,
                maxTicks = ProtocolModule.PLAY_MAX_TICKS,
            }, options => Rts.Ai.IndexModule.CreateAiPlayer(options));
            MapSize size = new MapSize { width = map.map.width, height = map.map.height };
            Sight sight = SightModule.CreateSight(size, Rts.Data.MatchDataModule.MATCH_UNIT_TYPES, 0);
            PointFeed feed = new PointFeed(null);

            Snapshot snapshot = SnapshotModule.TakeSnapshot(session);
            sight.Update(snapshot);
            feed.Update(snapshot, sight);
            report.Check(feed.count == 6 && feed.kind[OWN_PUMP] == ConstantsModule.POINT_PUMP && feed.kind[2] == ConstantsModule.POINT_RADAR,
                "points: six points of the map, in map order", "count " + feed.count);
            report.Check(feed.x[OWN_PUMP] == 30.5 && feed.z[OWN_PUMP] == 30.5 && feed.owner[OWN_PUMP] == -1 && feed.ownerColour[OWN_PUMP] == PointFeed.NEUTRAL_COLOUR && !feed.ringShown[OWN_PUMP],
                "points: at the start the base pump stands at its tile centre, neutral, without a ring", feed.x[OWN_PUMP] + " " + feed.owner[OWN_PUMP]);

            bool sawRing = false, ringFull = true;
            int enemyRingTick = -1;
            double lastFraction = 0;
            while (!session.over && session.world.tick < 3600 && (session.world.pointOwner[OWN_PUMP] != 0 || session.world.pointOwner[ENEMY_PUMP] != 1))
            {
                session.Step();
                snapshot = SnapshotModule.TakeSnapshot(session);
                sight.Update(snapshot);
                feed.Update(snapshot, sight);
                if (feed.ringShown[OWN_PUMP])
                {
                    sawRing = true;
                    ringFull &= feed.ringColour[OWN_PUMP] == MatchFeed.TeamColour(0) && feed.ringFraction[OWN_PUMP] > 0 && feed.ringFraction[OWN_PUMP] <= 1;
                    lastFraction = feed.ringFraction[OWN_PUMP];
                }
                if (feed.ringShown[ENEMY_PUMP] && enemyRingTick < 0) enemyRingTick = session.world.tick;
            }
            report.Check(enemyRingTick < 0, "points: no ring on a point out of sight", "a ring at tick " + enemyRingTick);
            report.Check(sawRing && ringFull && lastFraction > 0.9, "points: the viewer's capture shows a ring in its colour that fills up", "seen " + sawRing + ", last " + lastFraction);
            report.Check(feed.owner[OWN_PUMP] == 0 && feed.ownerColour[OWN_PUMP] == MatchFeed.TeamColour(0) && !feed.ringShown[OWN_PUMP],
                "points: once taken, the base pump shows its owner's colour and no ring", "owner " + feed.owner[OWN_PUMP]);
            report.Check(session.world.pointOwner[ENEMY_PUMP] == 1 && feed.owner[ENEMY_PUMP] == -1 && feed.ownerColour[ENEMY_PUMP] == PointFeed.NEUTRAL_COLOUR,
                "points: the enemy's pump, taken out of sight, still shows neutral", "sim owner " + session.world.pointOwner[ENEMY_PUMP] + ", seen " + feed.owner[ENEMY_PUMP]);
            report.Check(PointFeed.ColourOf(-1) == PointFeed.NEUTRAL_COLOUR && PointFeed.ColourOf(1) == MatchFeed.TeamColour(1), "points: colours", "-");
        }
    }
}
