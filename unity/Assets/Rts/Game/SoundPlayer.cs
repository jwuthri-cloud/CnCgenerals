// The game's one sound player (docs/audio/sound-shortlist.md): a pool of audio sources, a voice limit and a gap per
// cue, pitch and volume variation per play, the mixer group of each cue, and the player's volumes per bus. Clips come
// from Resources/Rts/Sounds/<Cue>/ (every clip in the folder is a variant); a cue without clips uses the sound that
// SoundSynth makes, and a cue with neither stays silent. Nothing here can stop a match: a missing clip, mixer or
// listener plays nothing.
using System;
using System.Collections.Generic;
using Rts.Run;
using UnityEngine;
using UnityEngine.Audio;

namespace Rts.Game
{
    /// The volume buses of the settings page.
    public enum SoundBus { Master, Music, Effects, Voice, Interface, Ambience }

    public sealed class SoundPlayer
    {
        /// How one cue plays.
        public sealed class Spec
        {
            public string group;     // mixer group name (MIXER_GROUPS)
            public SoundBus bus;
            public int voices;       // at most this many plays of the cue at once; a play beyond it is dropped
            public double gapMs;     // a play within this time of the last one of the same cue is dropped
            public float volume;
            public float pitchJitter;   // pitch 1 +- this
            public float volumeJitter;  // volume x (1 - this .. 1)
            public bool spatial;     // positioned in the world; else heard the same everywhere
            public bool loop;
        }

        public const string RESOURCES = "Rts/Sounds/";
        public const string MIXER_RESOURCE = "Rts/Audio/RtsMixer";
        /// The groups of the mixer (Master first). SFX holds Weapons, Explosions, Units and Buildings.
        public static readonly string[] MIXER_GROUPS = { "Master", "Music", "SFX", "Weapons", "Explosions", "Units", "Buildings", "UI", "Voice", "Ambience" };
        public const int POOL = 32;  // ProjectSettings/AudioManager: 32 real voices
        // Rolloff of world sounds from the camera: full up to MIN_DISTANCE (the camera sits about 50 to 70 units from
        // the ground it looks at), then 1 / distance; beyond MAX_DISTANCE the level stays, so a fight off screen is
        // quiet but still heard.
        public const float MIN_DISTANCE = 40f;
        public const float MAX_DISTANCE = 320f;

        private static readonly Dictionary<SoundCue, Spec> SPECS = new Dictionary<SoundCue, Spec>
        {
            { SoundCue.FireBullet, World("Weapons", 6, 45, 0.5f, 0.08f, 0.2f) },
            { SoundCue.FireCannon, World("Weapons", 4, 90, 0.95f, 0.06f, 0.1f) },
            { SoundCue.FireRocket, World("Weapons", 4, 90, 0.8f, 0.07f, 0.1f) },
            { SoundCue.FireBlast, World("Weapons", 4, 90, 0.9f, 0.06f, 0.1f) },
            { SoundCue.FireFlak, World("Weapons", 4, 70, 0.6f, 0.08f, 0.15f) },
            { SoundCue.ImpactBullet, World("Weapons", 4, 60, 0.3f, 0.12f, 0.3f) },
            { SoundCue.ImpactShell, World("Explosions", 4, 70, 0.7f, 0.08f, 0.15f) },
            { SoundCue.ExplodeSmall, World("Explosions", 4, 80, 1f, 0.08f, 0.1f) },
            { SoundCue.ExplodeLarge, World("Explosions", 2, 200, 1f, 0.05f, 0.05f) },
            { SoundCue.BuildStart, Flat("Buildings", SoundBus.Effects, 1, 250, 0.5f) },
            { SoundCue.BuildDone, Flat("Buildings", SoundBus.Effects, 1, 400, 0.55f) },
            { SoundCue.ResearchDone, Flat("UI", SoundBus.Interface, 1, 500, 0.4f) },
            // Selection and orders: SoundCues already holds each class to one cue per cooldown; the gap only stops a
            // double play in one frame. Infantry speak (Voice); vehicles, aircraft and buildings are machines (Effects).
            { SoundCue.SelectInfantry, Flat("Voice", SoundBus.Voice, 1, 150, 0.6f, 0.04f) },
            { SoundCue.MoveInfantry, Flat("Voice", SoundBus.Voice, 1, 150, 0.6f, 0.04f) },
            { SoundCue.AttackInfantry, Flat("Voice", SoundBus.Voice, 1, 150, 0.6f, 0.04f) },
            { SoundCue.SelectVehicle, Flat("Units", SoundBus.Effects, 1, 150, 0.5f, 0.05f) },
            { SoundCue.MoveVehicle, Flat("Units", SoundBus.Effects, 1, 150, 0.5f, 0.05f) },
            { SoundCue.AttackVehicle, Flat("Units", SoundBus.Effects, 1, 150, 0.5f, 0.05f) },
            { SoundCue.SelectTank, Flat("Units", SoundBus.Effects, 1, 150, 0.55f, 0.04f) },
            { SoundCue.MoveTank, Flat("Units", SoundBus.Effects, 1, 150, 0.55f, 0.04f) },
            { SoundCue.AttackTank, Flat("Units", SoundBus.Effects, 1, 150, 0.55f, 0.04f) },
            { SoundCue.SelectHelicopter, Flat("Units", SoundBus.Effects, 1, 150, 0.5f, 0.04f) },
            { SoundCue.MoveHelicopter, Flat("Units", SoundBus.Effects, 1, 150, 0.5f, 0.04f) },
            { SoundCue.AttackHelicopter, Flat("Units", SoundBus.Effects, 1, 150, 0.5f, 0.04f) },
            { SoundCue.SelectJet, Flat("Units", SoundBus.Effects, 1, 150, 0.45f, 0.04f) },
            { SoundCue.MoveJet, Flat("Units", SoundBus.Effects, 1, 150, 0.45f, 0.04f) },
            { SoundCue.AttackJet, Flat("Units", SoundBus.Effects, 1, 150, 0.45f, 0.04f) },
            { SoundCue.SelectHarvester, Flat("Units", SoundBus.Effects, 1, 150, 0.5f, 0.04f) },
            { SoundCue.MoveHarvester, Flat("Units", SoundBus.Effects, 1, 150, 0.5f, 0.04f) },
            { SoundCue.SelectHQ, Flat("Buildings", SoundBus.Effects, 1, 150, 0.45f) },
            { SoundCue.SelectBarracks, Flat("Buildings", SoundBus.Effects, 1, 150, 0.45f) },
            { SoundCue.SelectFactory, Flat("Buildings", SoundBus.Effects, 1, 150, 0.45f) },
            { SoundCue.SelectAirfield, Flat("Buildings", SoundBus.Effects, 1, 150, 0.45f) },
            { SoundCue.SelectPower, Flat("Buildings", SoundBus.Effects, 1, 150, 0.45f) },
            { SoundCue.SelectTech, Flat("Buildings", SoundBus.Effects, 1, 150, 0.4f) },
            { SoundCue.SelectDefence, Flat("Buildings", SoundBus.Effects, 1, 150, 0.45f) },
            { SoundCue.SelectSuperweapon, Flat("Buildings", SoundBus.Effects, 1, 150, 0.5f) },
            { SoundCue.SelectIncome, Flat("Buildings", SoundBus.Effects, 1, 150, 0.45f) },
            { SoundCue.Click, Flat("UI", SoundBus.Interface, 2, 60, 0.15f, 0.03f) },
            { SoundCue.Denied, Flat("UI", SoundBus.Interface, 1, 400, 0.3f) },
            { SoundCue.LowPower, Flat("UI", SoundBus.Interface, 1, 6000, 0.5f) },
            { SoundCue.PointTaken, Flat("UI", SoundBus.Interface, 1, 600, 0.45f) },
            { SoundCue.PointLost, Flat("UI", SoundBus.Interface, 1, 600, 0.45f) },
            { SoundCue.Victory, Flat("Music", SoundBus.Music, 1, 5000, 0.6f) },
            { SoundCue.Defeat, Flat("Music", SoundBus.Music, 1, 5000, 0.6f) },
            { SoundCue.Wind, Loop("Ambience", SoundBus.Ambience, 0.35f) },
            { SoundCue.Music, Loop("Music", SoundBus.Music, 0.15f) },
        };

        private static SoundPlayer shared;

        /// The player of the game, made on first use; it lives across scenes.
        public static SoundPlayer Shared
        {
            get
            {
                if (shared == null || shared.root == null) shared = new SoundPlayer(true, true, null);
                return shared;
            }
        }

        public static Spec SpecOf(SoundCue cue)
        {
            Spec spec;
            if (!SPECS.TryGetValue(cue, out spec)) throw new InvalidOperationException("SoundPlayer: no spec for cue " + cue);
            return spec;
        }

        /// The player's volume of a bus, 0 to 1 (GameSettings); a test may set its own.
        public Func<SoundBus, float> busVolume = bus => GameSettings.SoundPercent(bus) / 100f;

        public readonly AudioMixer mixer;  // null when the mixer asset is missing
        private readonly GameObject root;
        private readonly AudioSource[] sources = new AudioSource[POOL];
        private readonly SoundCue[] voiceCue = new SoundCue[POOL];
        private readonly double[] busyUntilMs = new double[POOL];
        private readonly Dictionary<SoundCue, AudioClip[]> clips = new Dictionary<SoundCue, AudioClip[]>();
        private readonly Dictionary<SoundCue, double> lastPlayMs = new Dictionary<SoundCue, double>();
        private readonly Dictionary<string, AudioMixerGroup> groups = new Dictionary<string, AudioMixerGroup>();
        private readonly Func<double> clockMs;
        private readonly bool synth;
        private readonly bool loadClips;
        private readonly System.Random random = new System.Random(11);

        /// loadClips: read Resources/Rts/Sounds; synth: fall back to SoundSynth; clockMs: null = real time.
        public SoundPlayer(bool loadClips, bool synth, Func<double> clockMs)
        {
            this.synth = synth;
            this.clockMs = clockMs ?? (() => Time.realtimeSinceStartupAsDouble * 1000.0);
            this.loadClips = loadClips;
            root = new GameObject("Sound");
            if (Application.isPlaying) UnityEngine.Object.DontDestroyOnLoad(root);
            mixer = Resources.Load<AudioMixer>(MIXER_RESOURCE);
            if (mixer != null)
            {
                foreach (string name in MIXER_GROUPS)
                {
                    AudioMixerGroup[] found = mixer.FindMatchingGroups(name);
                    foreach (AudioMixerGroup group in found) if (group.name == name) groups[name] = group;
                }
            }
            for (int i = 0; i < POOL; i++)
            {
                GameObject voice = new GameObject("Voice " + i);
                voice.transform.SetParent(root.transform, false);
                AudioSource source = voice.AddComponent<AudioSource>();
                source.playOnAwake = false;
                source.dopplerLevel = 0f;
                source.rolloffMode = AudioRolloffMode.Logarithmic;
                source.minDistance = MIN_DISTANCE;
                source.maxDistance = MAX_DISTANCE;
                sources[i] = source;
                busyUntilMs[i] = double.NegativeInfinity;
            }
        }

        /// The mixer group of a name, or null without a mixer.
        public AudioMixerGroup Group(string name)
        {
            AudioMixerGroup group;
            return groups.TryGetValue(name, out group) ? group : null;
        }

        /// Plays a cue, at `at` in the world for a spatial cue (null: at the listener). False when it was dropped
        /// (voice limit, gap, no clip, a loop cue). Never throws for a missing asset.
        public bool Play(SoundCue cue, Vector3? at = null)
        {
            if (root == null) return false;
            Spec spec = SpecOf(cue);
            if (spec.loop) return false;
            double now = clockMs();
            double last;
            if (lastPlayMs.TryGetValue(cue, out last) && now - last < spec.gapMs) return false;
            if (Voices(cue, now) >= spec.voices) return false;
            AudioClip clip = Pick(cue);
            if (clip == null) return false;
            int slot = FreeSlot(now);
            if (slot < 0) return false;
            float pitch = 1f + spec.pitchJitter * (2f * Next() - 1f);
            AudioSource source = sources[slot];
            source.Stop();
            source.clip = clip;
            source.loop = false;
            source.pitch = pitch;
            source.volume = spec.volume * (1f - spec.volumeJitter * Next()) * busVolume(spec.bus);
            source.outputAudioMixerGroup = Group(spec.group);
            bool spatial = spec.spatial && at.HasValue;
            source.spatialBlend = spatial ? 1f : 0f;
            source.transform.position = spatial ? at.Value : Vector3.zero;
            source.Play();
            voiceCue[slot] = cue;
            busyUntilMs[slot] = now + 1000.0 * clip.length / pitch;
            lastPlayMs[cue] = now;
            return true;
        }

        /// Plays of the cue that are still sounding now.
        public int Voices(SoundCue cue, double now)
        {
            int count = 0;
            for (int i = 0; i < POOL; i++) if (busyUntilMs[i] > now && voiceCue[i] == cue) count++;
            return count;
        }

        public int Voices(SoundCue cue)
        {
            return Voices(cue, clockMs());
        }

        /// A looping source for Wind or Music, or null without a clip. The caller stops it with StopLoop.
        public AudioSource StartLoop(SoundCue cue)
        {
            if (root == null) return null;
            Spec spec = SpecOf(cue);
            if (!spec.loop) throw new InvalidOperationException("SoundPlayer.StartLoop: " + cue + " is not a loop cue");
            AudioClip clip = Pick(cue);
            if (clip == null) return null;
            GameObject holder = new GameObject("Loop " + cue);
            holder.transform.SetParent(root.transform, false);
            AudioSource source = holder.AddComponent<AudioSource>();
            source.clip = clip;
            source.loop = true;
            source.spatialBlend = 0f;
            source.volume = spec.volume * busVolume(spec.bus);
            source.outputAudioMixerGroup = Group(spec.group);
            source.Play();
            return source;
        }

        public void StopLoop(AudioSource source)
        {
            if (source != null) Kill(source.gameObject);
        }

        /// The variants of a cue: the clips of its Resources folder, else the synthesised one, else none.
        public AudioClip[] ClipsOf(SoundCue cue)
        {
            AudioClip[] found;
            if (clips.TryGetValue(cue, out found)) return found;
            found = loadClips ? Resources.LoadAll<AudioClip>(RESOURCES + cue) : new AudioClip[0];
            if (found.Length == 0 && synth)
            {
                AudioClip made = SoundSynth.Make(cue);
                found = made == null ? new AudioClip[0] : new[] { made };
            }
            clips[cue] = found;
            return found;
        }

        public void Dispose()
        {
            if (root != null) Kill(root);
            if (shared == this) shared = null;
        }

        private static void Kill(GameObject gameObject)
        {
            if (Application.isPlaying) UnityEngine.Object.Destroy(gameObject);
            else UnityEngine.Object.DestroyImmediate(gameObject);
        }

        private AudioClip Pick(SoundCue cue)
        {
            AudioClip[] variants = ClipsOf(cue);
            return variants.Length == 0 ? null : variants[random.Next(variants.Length)];
        }

        /// A free source, or else the one whose play ends first; -1 never happens with POOL > 0.
        private int FreeSlot(double now)
        {
            int best = -1;
            for (int i = 0; i < POOL; i++)
            {
                if (busyUntilMs[i] <= now) return i;
                if (best < 0 || busyUntilMs[i] < busyUntilMs[best]) best = i;
            }
            return best;
        }

        private float Next()
        {
            return (float)random.NextDouble();
        }

        private static Spec World(string group, int voices, double gapMs, float volume, float pitchJitter, float volumeJitter)
        {
            return new Spec { group = group, bus = SoundBus.Effects, voices = voices, gapMs = gapMs, volume = volume, pitchJitter = pitchJitter, volumeJitter = volumeJitter, spatial = true };
        }

        private static Spec Flat(string group, SoundBus bus, int voices, double gapMs, float volume, float pitchJitter = 0f)
        {
            return new Spec { group = group, bus = bus, voices = voices, gapMs = gapMs, volume = volume, pitchJitter = pitchJitter };
        }

        private static Spec Loop(string group, SoundBus bus, float volume)
        {
            return new Spec { group = group, bus = bus, voices = 1, volume = volume, loop = true };
        }
    }
}
