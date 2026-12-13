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
            cues.BeginFrame();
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
            CollectionAssert.AreEqual(new[] { SoundCue.UnitReady }, Diff(start, Snap(2, new[,] { { 1, building, ME, 50 }, { 2, unit, ME, 0 } })));
            CollectionAssert.AreEqual(new[] { SoundCue.BuildStart }, Diff(start, Snap(2, new[,] { { 1, building, ME, 50 }, { 3, building, ME, 90 } })));
            CollectionAssert.IsEmpty(Diff(start, Snap(2, new[,] { { 1, building, ME, 50 }, { 2, unit, THEM, 0 } })), "an enemy unit is not ours");
            CollectionAssert.AreEqual(new[] { SoundCue.PointTaken }, Diff(start, Snap(2, new[,] { { 1, building, ME, 50 } }, ME)));
            CollectionAssert.AreEqual(new[] { SoundCue.PointLost }, Diff(Snap(1, new[,] { { 1, building, ME, 50 } }, ME), Snap(2, new[,] { { 1, building, ME, 50 } }, THEM)));
            CollectionAssert.AreEqual(new[] { SoundCue.LowPower }, Diff(start, Snap(2, new[,] { { 1, building, ME, 50 } }, -1, ConstantsModule.POWER_SHORT)));
            CollectionAssert.AreEqual(new[] { SoundCue.ResearchDone }, Diff(start, Snap(2, new[,] { { 1, building, ME, 50 } }, -1, ConstantsModule.POWER_NORMAL, UpgradesModule.RESEARCH_DONE)));
        }

        [Test]
        public void OrdersNoticesSelectionAndTheEndFireTheRightCues()
        {
            var cues = new SoundCues(MatchDataModule.MATCH_UNIT_TYPES, ME);
            cues.OnIntent(new PlayerIntent { type = "move" });
            cues.OnIntent(new PlayerIntent { type = "attackMove" });
            cues.OnIntent(new PlayerIntent { type = "build" });
            cues.OnNotice("rejected");
            EntityRef[] picked = { new EntityRef { id = 4, serial = 1 } };
            cues.OnSelection(picked);
            cues.OnSelection(picked);                       // the same selection again: no chirp
            cues.OnSelection(new EntityRef[0]);             // cleared: no chirp
            cues.OnHudPress(true);
            cues.OnHudPress(false);
            cues.OnEnd(new MatchResult { winner = ME });
            CollectionAssert.AreEqual(new[] { SoundCue.AckMove, SoundCue.AckAttack, SoundCue.Denied, SoundCue.Select, SoundCue.Click, SoundCue.Denied, SoundCue.Victory }, cues.cues);
            cues.BeginFrame();
            cues.OnEnd(new MatchResult { winner = THEM });
            CollectionAssert.AreEqual(new[] { SoundCue.Defeat }, cues.cues);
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

        [Test]
        public void EveryCueHasASpecAndASound()
        {
            foreach (SoundCue cue in Enum.GetValues(typeof(SoundCue)))
            {
                SoundPlayer.Spec spec = SoundPlayer.SpecOf(cue);
                Assert.That(SoundPlayer.MIXER_GROUPS, Does.Contain(spec.group), cue + ": unknown mixer group");
                if (cue == SoundCue.Music) continue;   // music is optional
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
