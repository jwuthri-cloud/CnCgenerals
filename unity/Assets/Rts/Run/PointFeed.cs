// The capture points as the viewer sees them (milestone-1 section 3.7, slice 5): one entry per point of
// Snapshot.points, in map order. New screen work of milestone 1 lives in Rts.Run only (design question Q10), so this
// part has no TypeScript twin; RunPointsTest checks it. It holds no rule of the game: the owner, progress and captor
// come from the simulation through the snapshot; this part only applies the viewer's fog to them.
//
// - The point's model stands at the tile centre on the ground.
// - Owner colour: the owner as the viewer last saw it (neutral until seen), so fog hides a capture far away.
// - Progress ring: shown while a capture runs and the viewer sees the point's tile now; it fills by progress / needed
//   in the captor's team colour.
using Rts.Play;
using Rts.Sim;

namespace Rts.Run
{
    public sealed class PointFeed
    {
        /// The colour of a point nobody owns (RGBA): a light concrete grey.
        public const uint NEUTRAL_COLOUR = 0xB8B4A8FFu;

        private readonly Heightfield ground;
        public int count;
        public int[] kind = new int[0];       // ConstantsModule.POINT_PUMP or POINT_RADAR
        public double[] x = new double[0];    // world units: the tile centre and the ground under it
        public double[] y = new double[0];
        public double[] z = new double[0];
        public int[] owner = new int[0];      // as last seen by the viewer; -1 = neutral
        public uint[] ownerColour = new uint[0];
        public bool[] ringShown = new bool[0];
        public double[] ringFraction = new double[0]; // 0..1
        public uint[] ringColour = new uint[0];

        public PointFeed(Heightfield ground)
        {
            this.ground = ground;
        }

        /// Rebuilds every entry from the latest snapshot. `sight` is null in a test without a viewer: then every
        /// point counts as seen.
        public void Update(Snapshot snapshot, Sight sight)
        {
            int n = snapshot.points == null ? 0 : snapshot.points.Length / ProtocolModule.POINT_FIELDS;
            if (n != count) Resize(n);
            for (int k = 0; k < n; k++)
            {
                int at = k * ProtocolModule.POINT_FIELDS;
                kind[k] = snapshot.points[at];
                x[k] = snapshot.points[at + 1] + 0.5;
                z[k] = snapshot.points[at + 2] + 0.5;
                y[k] = ground == null ? 0 : ground.HeightAt(x[k], z[k]);
                bool seen = sight == null || sight.IsVisible(x[k], z[k]);
                if (seen) owner[k] = snapshot.points[at + 3];
                ownerColour[k] = ColourOf(owner[k]);
                int needed = snapshot.points[at + 5];
                ringShown[k] = seen && needed > 0;
                ringFraction[k] = needed > 0 ? (double)snapshot.points[at + 4] / needed : 0;
                ringColour[k] = needed > 0 ? ColourOf(snapshot.points[at + 6]) : NEUTRAL_COLOUR;
            }
        }

        /// The team colour of a player (MatchFeed.TEAM_COLOURS), or NEUTRAL_COLOUR for -1.
        public static uint ColourOf(int player)
        {
            return player < 0 ? NEUTRAL_COLOUR : MatchFeed.TeamColour(player);
        }

        private void Resize(int n)
        {
            count = n;
            kind = new int[n];
            x = new double[n];
            y = new double[n];
            z = new double[n];
            owner = new int[n];
            for (int k = 0; k < n; k++) owner[k] = ConstantsModule.NEUTRAL;
            ownerColour = new uint[n];
            ringShown = new bool[n];
            ringFraction = new double[n];
            ringColour = new uint[n];
        }
    }
}
