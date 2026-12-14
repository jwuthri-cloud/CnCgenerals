// Port of src/ai/habits.ts (docs/unity/port-conventions.md).
// Tuning data of the computer player's habits (milestone-1 section 3.8, rules 10 to 13): regroup before attacking,
// defend the base, rebuild, and a later, stronger first attack. The same numbers for every faction; the brain
// reads only this table, so tuning them is a data change.
using static Rts.Sim.ConstantsModule;

namespace Rts.Ai
{
    public static class HabitsModule
    {
        /// TS: AI_HABITS, an object literal `as const`; its fields are readonly here.
        public static readonly AiHabits AI_HABITS = new AiHabits();
    }

    /// TS: the type of AI_HABITS. The name AiHabits is new in the port.
    public sealed class AiHabits
    {
        // ---- Later, stronger first attacks (rule 13) ----
        /// The first attack waits for this many combat units, plus a seeded 0 to firstAttackChoices - 1 more.
        public readonly int firstAttackMin = 12;
        public readonly int firstAttackChoices = 7;
        /// And it never starts before this tick, whatever the army's size or the enemy's.
        public readonly int firstAttackTick = 5 * 60 * TICKS_PER_SECOND;

        // ---- Regroup before attacking (rule 10) ----
        /// During an attack, new units gather at the staging point and join it in groups of at least this many (and at least
        /// as many as the enemy combat units it knows of); an army that has stopped growing, or that is superior, attacks only
        /// with at least this many. No single unit walks into the enemy defences.
        public readonly int regroupSize = 6;
        /// Once the map is mined out, an army of this many attacks even when failed attacks raised the attack size above it.
        public readonly int minedOutAttackSize = 12;
        /// This long after the map ran dry, the army goes all in: it attacks with any unit, and new units join at once.
        public readonly int allInTicks = 5 * 60 * TICKS_PER_SECOND;

        // ---- Rebuild (rule 12) ----
        /// The army keeps back the cost of a lost key structure for this long at most, then spends again.
        public readonly int rebuildSaveTicks = 2 * 60 * TICKS_PER_SECOND;

        // ---- Defend the base (rule 11) ----
        /// An enemy ground combat unit seen this close to the edge of an own structure, or to an own harvester, is a threat.
        public readonly int structureGuard = 12 * FP_ONE;
        public readonly int harvesterGuard = 6 * FP_ONE;
        /// During an attack, members of the attack this close to the threat turn back to fight it.
        public readonly int recallReach = 20 * FP_ONE;
        /// A raid of at least this percentage of the attack's units calls the whole attack back to defend.
        public readonly int recallAllPercent = 50;
    }
}
