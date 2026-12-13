// The sound pass (docs/audio/sound-shortlist.md): the play layer's cues from snapshot diffs, intents and notices; the
// voice limit; the mixer groups; a missing clip plays nothing and throws nothing; every shipped sound file has a
// ledger entry with the same bytes.
using System;
using System.Collections.Generic;
using System.IO;
using System.Security.Cryptography;
using NUnit.Framework;
using Rts.Data;
using Rts.Game;
using Rts.Matches;
using Rts.Play;
using Rts.Run;
using Rts.Sim;
using UnityEngine;
using UnityEngine.Audio;

namespace Rts.Tests
{
    public sealed class SoundTests
    {
        private const int ME = 0;
        private const int THEM = 1;

        private static int TypeWhere(Func<UnitTypeDef, bool> test)
        {
            UnitTypeDef[] types = MatchDataModule.MATCH_UNIT_TYPES;
            for (int t = 0; t < types.Length; t++) if (test(types[t])) return t;
            throw new InvalidOperationException("no such unit type");
        }

        /// A snapshot of `rows` entities: (id, typeIndex, owner, constructionLeft) each, two players.
        private static Snapshot Snap(int tick, int[,] rows, int pointOwner = -1, int powerLevel = ConstantsModule.POWER_NORMAL, byte research = 0)
        {
            int n = rows.GetLength(0);
            var s = new Snapshot
            {
                tick = tick, count = n, id = new ushort[n], serial = new uint[n], typeIndex = new byte[n], owner = new byte[n],
                constructionLeft = new int[n], credits = new int[2], rejected = new int[2], upgrades = new byte[2],
                power = new int[2 * ProtocolModule.POWER_FIELDS], points = new int[ProtocolModule.POINT_FIELDS],
            };
            for (int r = 0; r < n; r++)
            {
                s.id[r] = (ushort)rows[r, 0];
                s.serial[r] = 1;
                s.typeIndex[r] = (byte)rows[r, 1];
                s.owner[r] = (byte)rows[r, 2];
                s.constructionLeft[r] = rows[r, 3];
            }
            s.points[3] = pointOwner;
            s.power[ME * ProtocolModule.POWER_FIELDS + 3] = powerLevel;
            s.upgrades[ME] = research;
            return s;
        }

        private static List<SoundCue> Diff(Snapshot before, Snapshot after)
        {
            var cues = new SoundCues(MatchDataModule.MATCH_UNIT_TYPES, ME);
            MatchView view = ViewModule.CreateMatchView(1);
            view.Push(before, 0);
            view.Push(after, 100);
            cues.BeginFrame(0);
            cues.OnSnapshot(view);
            return new List<SoundCue>(cues.cues);
        }

        [Test]
        public void SnapshotDiffsFireTheRightCues()
        {
            int unit = TypeWhere(t => t.structure == null && t.weapon != null);
            int building = TypeWhere(t => t.structure != null);
            Snapshot start = Snap(1, new[,] { { 1, building, ME, 50 } });

            CollectionAssert.AreEqual(new[] { SoundCue.BuildDone }, Diff(start, Snap(2, new[,] { { 1, building, ME, 0 } })));
            CollectionAssert.AreEqual(new[] { SoundCues.SelectCue(SoundCues.ClassOf(MatchDataModule.MATCH_UNIT_TYPES, unit)).Value }, Diff(start, Snap(2, new[,] { { 1, building, ME, 50 }, { 2, unit, ME, 0 } })));
            CollectionAssert.AreEqual(new[] { SoundCue.BuildStart }, Diff(start, Snap(2, new[,] { { 1, building, ME, 50 }, { 3, building, ME, 90 } })));
            CollectionAssert.IsEmpty(Diff(start, Snap(2, new[,] { { 1, building, ME, 50 }, { 2, unit, THEM, 0 } })), "an enemy unit is not ours");
            CollectionAssert.AreEqual(new[] { SoundCue.PointTaken }, Diff(start, Snap(2, new[,] { { 1, building, ME, 50 } }, ME)));
            CollectionAssert.AreEqual(new[] { SoundCue.PointLost }, Diff(Snap(1, new[,] { { 1, building, ME, 50 } }, ME), Snap(2, new[,] { { 1, building, ME, 50 } }, THEM)));
            CollectionAssert.AreEqual(new[] { SoundCue.LowPower }, Diff(start, Snap(2, new[,] { { 1, building, ME, 50 } }, -1, ConstantsModule.POWER_SHORT)));
            CollectionAssert.AreEqual(new[] { SoundCue.ResearchDone }, Diff(start, Snap(2, new[,] { { 1, building, ME, 50 } }, -1, ConstantsModule.POWER_NORMAL, UpgradesModule.RESEARCH_DONE)));
        }

        private static int TypeNamed(string id)
        {
            return TypeWhere(t => t.id == id);
        }

        private static EntityRef Ref(int id)
        {
            return new EntityRef { id = (ushort)id, serial = 1 };
        }

        /// Cues that know the entities of `rows` (id, typeIndex, owner, constructionLeft).
        private static SoundCues Knowing(int[,] rows)
        {
            var cues = new SoundCues(MatchDataModule.MATCH_UNIT_TYPES, ME);
            MatchView view = ViewModule.CreateMatchView(1);
            view.Push(Snap(1, rows), 0);
            cues.OnSnapshot(view);
            return cues;
        }

        [Test]
        public void TypesGetTheirSoundClassFromTheirRole()
        {
            var expected = new Dictionary<string, SoundClass>
            {
                { "usa_headquarters", SoundClass.HQ }, { "iraq_headquarters", SoundClass.HQ },
                { "usa_training_ground", SoundClass.Barracks }, { "soviet_muster_hall", SoundClass.Barracks },
                { "usa_vehicle_plant", SoundClass.Factory }, { "iraq_motor_pool", SoundClass.Factory },
                { "usa_flight_line", SoundClass.Airfield }, { "soviet_rotor_pad", SoundClass.Airfield },
                { "usa_fuel_cell_array", SoundClass.Power }, { "china_grid_station", SoundClass.Power },
                { "usa_research_lab", SoundClass.Tech }, { "usa_missile_battery", SoundClass.Defence },
                { "usa_glide_strike_silo", SoundClass.Superweapon }, { "usa_oil_well", SoundClass.Income },
                { "usa_rifleman", SoundClass.Infantry }, { "iraq_recovery_crew", SoundClass.Infantry },
                { "usa_recon_car", SoundClass.Vehicle }, { "usa_strike_tank", SoundClass.Tank },
                { "soviet_breakthrough_tank", SoundClass.Tank }, { "usa_attack_helicopter", SoundClass.Helicopter },
                { "usa_strike_jet", SoundClass.Jet }, { "usa_cargo_hauler", SoundClass.Harvester },
            };
            foreach (KeyValuePair<string, SoundClass> pair in expected)
            {
                Assert.AreEqual(pair.Value, SoundCues.ClassOf(MatchDataModule.MATCH_UNIT_TYPES, TypeNamed(pair.Key)), pair.Key);
            }
            UnitTypeDef[] types = MatchDataModule.MATCH_UNIT_TYPES;
            for (int t = 0; t < types.Length; t++)
            {
                SoundClass c = SoundCues.ClassOf(types, t);
                if (types[t].structure == null) Assert.IsNotNull(SoundCues.OrderCue(c, false), types[t].id + ": a unit without an order sound");
            }
        }

        [Test]
        public void OrdersNoticesSelectionAndTheEndFireTheRightCues()
        {
            int rifleman = TypeNamed("usa_rifleman"), tank = TypeNamed("usa_strike_tank"), hq = TypeNamed("usa_headquarters");
            SoundCues cues = Knowing(new[,] { { 4, rifleman, ME, 0 }, { 5, tank, ME, 0 }, { 6, hq, ME, 0 } });
            cues.BeginFrame(0);
            cues.OnSelection(new[] { Ref(4) });
            cues.OnIntent(new PlayerIntent { type = "move", units = new[] { Ref(4) } });
            cues.OnSelection(new[] { Ref(5) });
            cues.OnIntent(new PlayerIntent { type = "attack", units = new[] { Ref(5) } });
            cues.OnSelection(new[] { Ref(6) });
            cues.OnIntent(new PlayerIntent { type = "build" });
            cues.OnIntent(new PlayerIntent { type = "rally", structure = Ref(6) });
            cues.OnNotice("rejected");
            cues.OnSelection(new EntityRef[0]);             // cleared: nothing
            cues.OnHudPress(true);
            cues.OnHudPress(false);
            cues.OnEnd(new MatchResult { winner = ME });
            CollectionAssert.AreEqual(new[]
            {
                SoundCue.SelectInfantry, SoundCue.MoveInfantry, SoundCue.SelectTank, SoundCue.AttackTank, SoundCue.SelectHQ,
                SoundCue.Click, SoundCue.Denied, SoundCue.Click, SoundCue.Denied, SoundCue.Victory,
            }, cues.cues);
            cues.BeginFrame(10000);
            cues.OnEnd(new MatchResult { winner = THEM });
            CollectionAssert.AreEqual(new[] { SoundCue.Defeat }, cues.cues);
        }

        [Test]
        public void SelectionAndOrderSoundsAreRateLimited()
        {
            int rifleman = TypeNamed("usa_rifleman");
            SoundCues cues = Knowing(new[,] { { 1, rifleman, ME, 0 }, { 2, rifleman, ME, 0 }, { 3, rifleman, ME, 0 } });
            var heard = new List<SoundCue>();
            Action<double, Action> at = (ms, call) => { cues.BeginFrame(ms); call(); heard.AddRange(cues.cues); };
            EntityRef[] one = { Ref(1) };
            at(0, () => cues.OnSelection(one));
            at(5000, () => cues.OnSelection(new[] { Ref(1) }));           // the same unit clicked again, long after: nothing
            at(5100, () => cues.OnSelection(new[] { Ref(2) }));           // another rifleman: plays
            at(5100 + SoundCues.SELECT_COOLDOWN_MS - 1, () => cues.OnSelection(new[] { Ref(3) }));   // within the cooldown: nothing
            at(5100 + SoundCues.SELECT_COOLDOWN_MS, () => cues.OnSelection(new[] { Ref(1) }));      // the cooldown is over: plays
            at(9000, () => cues.OnSelection(new[] { Ref(1), Ref(2) }));
            at(20000, () => cues.OnSelection(new[] { Ref(1) }));          // a smaller selection (a unit died): nothing
            CollectionAssert.AreEqual(new[] { SoundCue.SelectInfantry, SoundCue.SelectInfantry, SoundCue.SelectInfantry }, heard);

            heard.Clear();
            var move = new PlayerIntent { type = "move", units = one };
            at(30000, () => cues.OnIntent(move));
            at(30000 + SoundCues.ORDER_COOLDOWN_MS - 1, () => { cues.OnIntent(move); cues.OnIntent(move); });
            at(30000 + SoundCues.ORDER_COOLDOWN_MS - 1, () => cues.OnIntent(new PlayerIntent { type = "attackMove", units = one }));   // another cue: plays
            at(30000 + SoundCues.ORDER_COOLDOWN_MS, () => cues.OnIntent(move));
            CollectionAssert.AreEqual(new[] { SoundCue.MoveInfantry, SoundCue.AttackInfantry, SoundCue.MoveInfantry }, heard);
            Assert.That(SoundCues.SELECT_COOLDOWN_MS, Is.InRange(1500, 3000));
            Assert.That(SoundCues.ORDER_COOLDOWN_MS, Is.InRange(1500, 3000));
        }

        [Test]
        public void ABoxOfTwentyUnitsPlaysOneSound()
        {
            int rifleman = TypeNamed("usa_rifleman"), tank = TypeNamed("usa_strike_tank");
            var rows = new int[20, 4];
            var box = new EntityRef[20];
            for (int i = 0; i < 20; i++)
            {
                rows[i, 0] = i + 1;
                rows[i, 1] = i < 12 ? rifleman : tank;   // 12 riflemen, 8 tanks
                rows[i, 2] = ME;
                box[i] = Ref(i + 1);
            }
            SoundCues cues = Knowing(rows);
            cues.BeginFrame(0);
            cues.OnSelection(box);
            CollectionAssert.AreEqual(new[] { SoundCue.SelectInfantry }, cues.cues, "one sound, of the class most of the box is");
            cues.BeginFrame(10000);
            cues.OnIntent(new PlayerIntent { type = "move", units = box });
            CollectionAssert.AreEqual(new[] { SoundCue.MoveInfantry }, cues.cues, "one order sound for the whole box");
        }

        [Test]
        public void DamageTypesPickTheirFireCue()
        {
            Assert.AreEqual(SoundCue.FireBullet, MatchAudio.FireCue("bullet"));
            Assert.AreEqual(SoundCue.FireCannon, MatchAudio.FireCue("cannon"));
            Assert.AreEqual(SoundCue.FireRocket, MatchAudio.FireCue("rocket"));
            Assert.AreEqual(SoundCue.FireBlast, MatchAudio.FireCue("blast"));
            Assert.AreEqual(SoundCue.FireFlak, MatchAudio.FireCue("flak"));
            foreach (string damageType in MatchDataModule.MATCH_DATA.damageTypes)
            {
                Assert.That(new[] { "bullet", "cannon", "rocket", "blast", "flak" }, Does.Contain(damageType), "damage type without its own fire cue");
            }
        }

        [Test]
        public void VoiceLimitHolds()
        {
            double now = 1000;
            var player = new SoundPlayer(true, true, () => now);
            try
            {
                // 30 rifles in one frame: the gap lets one through.
                int played = 0;
                for (int i = 0; i < 30; i++) if (player.Play(SoundCue.FireBullet, Vector3.zero)) played++;
                Assert.AreEqual(1, played, "the gap lets one play through per instant");
                // 30 explosions just past the gap each: never more voices than the limit, and the limit is reached.
                SoundPlayer.Spec spec = SoundPlayer.SpecOf(SoundCue.ExplodeSmall);
                float shortest = float.MaxValue;
                foreach (AudioClip clip in player.ClipsOf(SoundCue.ExplodeSmall)) shortest = Math.Min(shortest, clip.length);
                for (int i = 0; i < 30; i++)
                {
                    now += spec.gapMs + 1;
                    player.Play(SoundCue.ExplodeSmall, Vector3.zero);
                    Assert.LessOrEqual(player.Voices(SoundCue.ExplodeSmall), spec.voices);
                }
                if (shortest * 1000 * (1 - spec.pitchJitter) > spec.voices * (spec.gapMs + 1)) Assert.AreEqual(spec.voices, player.Voices(SoundCue.ExplodeSmall), "the limit is reached and held");
            }
            finally
            {
                player.Dispose();
            }
        }

        [Test]
        public void AMissingClipPlaysNothingAndThrowsNothing()
        {
            var player = new SoundPlayer(false, false, () => 0);
            try
            {
                foreach (SoundCue cue in Enum.GetValues(typeof(SoundCue)))
                {
                    if (SoundPlayer.SpecOf(cue).loop) Assert.IsNull(player.StartLoop(cue), cue + ": a loop without a clip");
                    else Assert.IsFalse(player.Play(cue, Vector3.one), cue + ": played without a clip");
                }
            }
            finally
            {
                player.Dispose();
            }
        }

        // ponytail: cues that may stay silent until their clips ship; empty it once every class has its clips.
        private static readonly HashSet<SoundCue> SILENT_UNTIL_CLIPS = new HashSet<SoundCue>
        {
            SoundCue.SelectInfantry, SoundCue.SelectVehicle, SoundCue.SelectTank, SoundCue.SelectHelicopter, SoundCue.SelectJet,
            SoundCue.SelectHarvester, SoundCue.SelectHQ, SoundCue.SelectBarracks, SoundCue.SelectFactory, SoundCue.SelectAirfield,
            SoundCue.SelectPower, SoundCue.SelectTech, SoundCue.SelectDefence, SoundCue.SelectSuperweapon, SoundCue.SelectIncome,
            SoundCue.MoveInfantry, SoundCue.MoveVehicle, SoundCue.MoveTank, SoundCue.MoveHelicopter, SoundCue.MoveJet, SoundCue.MoveHarvester,
            SoundCue.AttackInfantry, SoundCue.AttackVehicle, SoundCue.AttackTank, SoundCue.AttackHelicopter, SoundCue.AttackJet,
            SoundCue.ResearchDone, SoundCue.PointTaken, SoundCue.PointLost, SoundCue.Victory, SoundCue.Defeat,
        };

        [Test]
        public void EveryCueHasASpecAndASound()
        {
            foreach (SoundCue cue in Enum.GetValues(typeof(SoundCue)))
            {
                SoundPlayer.Spec spec = SoundPlayer.SpecOf(cue);
                Assert.That(SoundPlayer.MIXER_GROUPS, Does.Contain(spec.group), cue + ": unknown mixer group");
                if (cue == SoundCue.Music) continue;   // music is optional
                // A selection, order or jingle has no stand-in: a synthesised blip is worse than silence.
                if (SoundSynth.Samples(cue) == null && SILENT_UNTIL_CLIPS.Contains(cue)) continue;
                bool shipped = Resources.LoadAll<AudioClip>(SoundPlayer.RESOURCES + cue).Length > 0;
                float[] made = SoundSynth.Samples(cue);
                Assert.IsTrue(shipped || (made != null && made.Length > 0), cue + ": neither a clip nor a stand-in");
                if (made != null) foreach (float v in made) Assert.IsTrue(v >= -1f && v <= 1f && !float.IsNaN(v), cue + ": a sample outside [-1, 1]");
            }
        }

        [Test]
        public void TheMixerHasEveryGroup()
        {
            AudioMixer mixer = Resources.Load<AudioMixer>(SoundPlayer.MIXER_RESOURCE);
            Assert.IsNotNull(mixer, "no mixer at Resources/" + SoundPlayer.MIXER_RESOURCE);
            foreach (string name in SoundPlayer.MIXER_GROUPS)
            {
                bool found = false;
                foreach (AudioMixerGroup group in mixer.FindMatchingGroups(name)) found |= group.name == name;
                Assert.IsTrue(found, "the mixer has no group " + name);
            }
        }

        [Test]
        public void EveryShippedSoundHasALedgerEntry()
        {
            string repo = Path.GetFullPath(Path.Combine(Application.dataPath, "..", ".."));
            string ledger = File.ReadAllText(Path.Combine(repo, "public", "assets", "ledger.json"));
            string folder = Path.Combine(Application.dataPath, "Rts", "Audio", "Resources", SoundPlayer.RESOURCES.TrimEnd('/'));
            if (!Directory.Exists(folder)) return;
            foreach (string file in Directory.GetFiles(folder, "*", SearchOption.AllDirectories))
            {
                if (file.EndsWith(".meta", StringComparison.Ordinal)) continue;
                string hash;
                using (SHA256 sha = SHA256.Create()) hash = BitConverter.ToString(sha.ComputeHash(File.ReadAllBytes(file))).Replace("-", "").ToLowerInvariant();
                StringAssert.Contains("\"" + hash + "\"", ledger, file + ": no ledger entry with its sha256 (public/assets/models/sounds/)");
            }
        }
    }
}
