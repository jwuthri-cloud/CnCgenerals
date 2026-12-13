// The drawn flight of aircraft (milestone-1 section 3.5: "Flight height is drawn, not simulated"). New in the Unity
// build: the browser page draws aircraft on the ground. The simulation turns an aircraft at once; the pose turns it
// at a steady rate, banks it into the turn, and climbs or sinks to the height of its state. The look only: nothing
// here reaches the simulation.
using System;
using Rts.Play;
using Rts.Sim;
using static Rts.Play.JsNumber;

namespace Rts.Run
{
    public static class AirPose
    {
        /// World units (tiles) above the ground: a helicopter hovers, a jet flies higher, a docked jet stands on its pad.
        public const double HELICOPTER_HEIGHT = 2.4;
        public const double JET_HEIGHT = 3.6;
        /// How fast the drawn height follows its state, world units per second. Every rate here is per second of game time
        /// (MatchFeed: ticks and alpha), so the drawn flight keeps pace with the simulation at every speed.
        public const double CLIMB_RATE = 3.0;
        /// The fastest drawn turn, degrees per second.
        public const double JET_TURN_RATE = 220;
        public const double HELICOPTER_TURN_RATE = 150;
        /// Bank: this many degrees per degree-per-second of turn, at most the maximum, followed at BANK_FOLLOW per second.
        public const double BANK_PER_TURN_RATE = 0.3;
        public const double JET_MAX_BANK = 55;
        public const double HELICOPTER_MAX_BANK = 20;
        public const double BANK_FOLLOW = 5;

        /// The height an aircraft's state asks for; 0 for a type that is not an aircraft. airState is a row of
        /// Snapshot.air (0 in a hand-made snapshot: a jet then counts as flying).
        public static double TargetHeight(UnitTypeDef type, int airState)
        {
            if (type.air == null) return 0;
            if (!type.air.jet) return HELICOPTER_HEIGHT;
            return airState == ConstantsModule.AIR_DOCKED ? 0 : JET_HEIGHT;
        }

        /// One aircraft's drawn pose, kept from frame to frame.
        public sealed class Memory
        {
            public double height;
            public double yawDegrees;
            public double bankDegrees;
            public int frame;
        }

        /// Moves the memory one frame of `seconds` toward the state's height and the simulation's yaw (Unity degrees),
        /// and banks into the turn. A new memory (frame 0) starts at its targets.
        public static void Step(Memory memory, UnitTypeDef type, int airState, double yawDegrees, double seconds)
        {
            double height = TargetHeight(type, airState);
            bool jet = type.air.jet;
            if (memory.frame == 0)
            {
                memory.height = height;
                memory.yawDegrees = yawDegrees;
                memory.bankDegrees = 0;
                return;
            }
            double climb = CLIMB_RATE * seconds;
            memory.height += Max(-climb, Min(climb, height - memory.height));
            // A docked jet does not bank; its yaw still follows (it turns to face out of its building).
            double turn = ShortestTurn(yawDegrees - memory.yawDegrees);
            double maxTurn = (jet ? JET_TURN_RATE : HELICOPTER_TURN_RATE) * seconds;
            double step = Max(-maxTurn, Min(maxTurn, turn));
            memory.yawDegrees = Wrap(memory.yawDegrees + step);
            double rate = seconds > 0 ? step / seconds : 0;
            double maxBank = jet ? JET_MAX_BANK : HELICOPTER_MAX_BANK;
            // Unity: a positive yaw turns the nose (+x) toward -z, a right turn seen from above; a positive roll about +x
            // lifts the right wing (-z). Banking into a right turn lowers the right wing: a negative roll.
            double bank = airState == ConstantsModule.AIR_DOCKED || memory.height <= 0 ? 0 : Max(-maxBank, Min(maxBank, -rate * BANK_PER_TURN_RATE));
            memory.bankDegrees += (bank - memory.bankDegrees) * Min(1, BANK_FOLLOW * seconds);
        }

        /// The body rotation of a yaw (degrees about +y) and a bank (degrees about the body's +x, its front), as a
        /// Unity quaternion (x, y, z, w): yaw, then bank in the body's frame.
        public static void Rotation(double yawDegrees, double bankDegrees, double[] quaternion)
        {
            double yaw = yawDegrees * PI / 360;
            double bank = bankDegrees * PI / 360;
            double[] q1 = { 0, Sin(yaw), 0, Cos(yaw) };
            double[] q2 = { Sin(bank), 0, 0, Cos(bank) };
            FeedGeometry.Multiply(q1, q2, quaternion);
        }

        /// The pad a docked jet stands on: the inverse of AirModule.PadX. -1 when no pad of the building is at x.
        public static int PadIndexAt(int buildingX, int buildingY, int radius, int pads, int jetX, int mapWidth, int mapHeight)
        {
            bool far = SymmetryModule.IsFarPoint(buildingX, buildingY, mapWidth, mapHeight);
            for (int k = 0; k < pads; k++)
            {
                int offset = -radius + (2 * k + 1) * radius / pads;
                if ((far ? buildingX - offset : buildingX + offset) == jetX) return k;
            }
            return -1;
        }

        private static double ShortestTurn(double degrees)
        {
            double d = degrees % 360;
            if (d > 180) d -= 360;
            else if (d < -180) d += 360;
            return d;
        }

        private static double Wrap(double degrees)
        {
            double d = degrees % 360;
            return d < 0 ? d + 360 : d;
        }
    }
}
