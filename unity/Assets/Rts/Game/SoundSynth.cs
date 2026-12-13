// Stand-in sounds made in code (licence "own"): filtered noise and tones with simple envelopes, one per cue. They
// play for any cue that has no clip in Resources/Rts/Sounds/, so every hook is heard and tested before (and without)
// any downloaded file. Seeded, so the same cue always sounds the same. Music has no stand-in.
using System;
using Rts.Run;
using UnityEngine;

namespace Rts.Game
{
    public static class SoundSynth
    {
        public const int RATE = 22050;

        /// The stand-in clip of a cue, or null (Music, or when the audio system cannot make clips).
        public static AudioClip Make(SoundCue cue)
        {
            float[] data = Samples(cue);
            if (data == null) return null;
            try
            {
                AudioClip clip = AudioClip.Create("synth-" + cue, data.Length, 1, RATE, false);
                clip.SetData(data, 0);
                return clip;
            }
            catch (Exception error)
            {
                Debug.LogWarning("SoundSynth: no clip for " + cue + ": " + error.Message);
                return null;
            }
        }

        /// The mono samples of a cue in [-1, 1], or null for Music.
        public static float[] Samples(SoundCue cue)
        {
            var random = new System.Random(1000 + (int)cue);
            switch (cue)
            {
                case SoundCue.FireBullet: return Shot(random, 0.09, 0.012, 0.55, 0.9);
                case SoundCue.FireFlak: return Shot(random, 0.14, 0.02, 0.4, 0.9);
                case SoundCue.FireCannon: return Boom(random, 0.7, 0.08, 0.95);
                case SoundCue.FireBlast: return Boom(random, 0.6, 0.1, 0.9);
                case SoundCue.FireRocket: return Whoosh(random, 0.7);
                case SoundCue.ImpactBullet: return Shot(random, 0.05, 0.03, 0.7, 0.6);
                case SoundCue.ImpactShell: return Boom(random, 0.5, 0.15, 0.8);
                case SoundCue.ExplodeSmall: return Boom(random, 1.2, 0.05, 1f);
                case SoundCue.ExplodeLarge: return Boom(random, 2.6, 0.025, 1f);
                case SoundCue.BuildStart: return Mix(Clunk(random, 0.0), Clunk(random, 0.18));
                case SoundCue.BuildDone: return Tones(0.12, 0.35, 660, 880);
                case SoundCue.UnitReady: return Tones(0.1, 0.3, 784, 784);
                case SoundCue.ResearchDone: return Tones(0.1, 0.3, 523, 659, 784);
                case SoundCue.Select: return Radio(random, 1400, 1);
                case SoundCue.AckMove: return Radio(random, 1200, 2);
                case SoundCue.AckAttack: return Radio(random, 1600, 3);
                case SoundCue.Click: return Tick(2200, 0.012);
                case SoundCue.Denied: return Square(0.09, 0.4, 220, 185);
                case SoundCue.LowPower: return Square(0.22, 0.35, 440, 330, 440, 330);
                case SoundCue.PointTaken: return Tones(0.11, 0.35, 587, 784);
                case SoundCue.PointLost: return Tones(0.11, 0.35, 784, 587);
                case SoundCue.Victory: return Tones(0.22, 0.4, 392, 494, 587, 784);
                case SoundCue.Defeat: return Tones(0.3, 0.4, 392, 349, 311, 262);
                case SoundCue.Wind: return Wind(random, 8.0);
                default: return null;
            }
        }

        /// A gunshot: a hard click and a short burst of bright noise. `tail`: seconds; `bright`: 0 dull .. 1 harsh.
        private static float[] Shot(System.Random random, double tail, double attack, double bright, double gain)
        {
            int n = (int)((tail + 0.02) * RATE);
            float[] o = new float[n];
            double low = 0;
            for (int i = 0; i < n; i++)
            {
                double t = (double)i / RATE;
                double white = random.NextDouble() * 2 - 1;
                low += (white - low) * (1 - bright * 0.9);
                double env = t < attack * 0.1 ? 1 : Math.Exp(-(t - attack * 0.1) / (tail / 4));
                o[i] = (float)(gain * env * low);
            }
            return Normalise(o, gain);
        }

        /// A boom: deep noise with a thump, falling slowly. `length`: seconds; `cut`: 0..1, lower is darker.
        private static float[] Boom(System.Random random, double length, double cut, double gain)
        {
            int n = (int)(length * RATE);
            float[] o = new float[n];
            double low = 0, lower = 0;
            for (int i = 0; i < n; i++)
            {
                double t = (double)i / RATE;
                double white = random.NextDouble() * 2 - 1;
                low += (white - low) * (cut * 4);
                lower += (low - lower) * (cut * 2);
                double thump = Math.Sin(2 * Math.PI * (55 - 25 * t / length) * t) * Math.Exp(-t / 0.12);
                double env = Math.Min(1, t / 0.004) * Math.Exp(-t / (length / 3.5));
                o[i] = (float)(env * (lower * 3 + 0.6 * thump));
            }
            return Normalise(o, gain);
        }

        /// A rocket leaving: noise that swells and brightens, then fades.
        private static float[] Whoosh(System.Random random, double length)
        {
            int n = (int)(length * RATE);
            float[] o = new float[n];
            double low = 0;
            for (int i = 0; i < n; i++)
            {
                double t = (double)i / RATE;
                double white = random.NextDouble() * 2 - 1;
                low += (white - low) * (0.08 + 0.5 * t / length);
                double env = Math.Min(1, t / 0.03) * Math.Exp(-t / (length / 2.5));
                o[i] = (float)(env * low);
            }
            return Normalise(o, 0.85);
        }

        private static float[] Clunk(System.Random random, double delay)
        {
            int start = (int)(delay * RATE);
            int n = start + (int)(0.25 * RATE);
            float[] o = new float[n];
            for (int i = start; i < n; i++)
            {
                double t = (double)(i - start) / RATE;
                double ring = Math.Sin(2 * Math.PI * 180 * t) + 0.5 * Math.Sin(2 * Math.PI * 437 * t);
                o[i] = (float)(Math.Exp(-t / 0.05) * (ring * 0.6 + (random.NextDouble() * 2 - 1) * 0.4));
            }
            return o;
        }

        /// Soft sine tones one after another, `step` seconds apart, each ringing `ring` seconds.
        private static float[] Tones(double step, double ring, params double[] hz)
        {
            int n = (int)((step * (hz.Length - 1) + ring) * RATE);
            float[] o = new float[n];
            for (int k = 0; k < hz.Length; k++)
            {
                int start = (int)(k * step * RATE);
                for (int i = start; i < n; i++)
                {
                    double t = (double)(i - start) / RATE;
                    if (t > ring) break;
                    double env = Math.Min(1, t / 0.008) * Math.Exp(-t / (ring / 3));
                    o[i] += (float)(env * (Math.Sin(2 * Math.PI * hz[k] * t) + 0.25 * Math.Sin(4 * Math.PI * hz[k] * t)));
                }
            }
            return Normalise(o, 0.6);
        }

        /// Square-ish beeps in a row: an alarm.
        private static float[] Square(double step, double duty, params double[] hz)
        {
            int n = (int)(step * hz.Length * RATE);
            float[] o = new float[n];
            for (int i = 0; i < n; i++)
            {
                int k = Math.Min(hz.Length - 1, (int)(i / (step * RATE)));
                double t = i / (double)RATE - k * step;
                if (t > step * (1 - duty) + 0.04) continue;
                double s = Math.Sin(2 * Math.PI * hz[k] * t);
                o[i] = (float)(Math.Tanh(4 * s) * Math.Min(1, t / 0.005));
            }
            return Normalise(o, 0.45);
        }

        /// A radio key: a squelch click, then `chirps` short band-limited chirps around `hz`.
        private static float[] Radio(System.Random random, double hz, int chirps)
        {
            int n = (int)((0.03 + chirps * 0.06) * RATE);
            float[] o = new float[n];
            double low = 0;
            for (int i = 0; i < n; i++)
            {
                double t = (double)i / RATE;
                double white = random.NextDouble() * 2 - 1;
                low += (white - low) * 0.5;
                double click = t < 0.025 ? low * Math.Exp(-t / 0.008) : 0;
                double chirp = 0;
                double c = t - 0.025;
                if (c > 0)
                {
                    int k = (int)(c / 0.06);
                    double u = c - k * 0.06;
                    if (k < chirps && u < 0.04) chirp = Math.Sin(2 * Math.PI * (hz + 900 * u / 0.04) * u) * Math.Sin(Math.PI * u / 0.04);
                }
                o[i] = (float)(0.7 * click + 0.5 * chirp + 0.04 * white);
            }
            return Normalise(o, 0.5);
        }

        private static float[] Tick(double hz, double length)
        {
            int n = (int)(length * RATE);
            float[] o = new float[n];
            for (int i = 0; i < n; i++)
            {
                double t = (double)i / RATE;
                o[i] = (float)(Math.Sin(2 * Math.PI * hz * t) * Math.Exp(-t / (length / 4)));
            }
            return Normalise(o, 0.5);
        }

        /// Wind: dark noise with slow gusts. The loop seam is crossfaded.
        private static float[] Wind(System.Random random, double length)
        {
            int n = (int)(length * RATE);
            float[] o = new float[n];
            double low = 0, lower = 0;
            for (int i = 0; i < n; i++)
            {
                double t = (double)i / RATE;
                double white = random.NextDouble() * 2 - 1;
                double gust = 0.55 + 0.3 * Math.Sin(2 * Math.PI * t / length) + 0.15 * Math.Sin(2 * Math.PI * 3 * t / length + 1);
                low += (white - low) * (0.02 + 0.03 * gust);
                lower += (low - lower) * 0.05;
                o[i] = (float)(gust * (low * 0.7 + lower * 2));
            }
            int fade = RATE / 2;
            for (int i = 0; i < fade; i++)
            {
                float k = (float)i / fade;
                o[i] = o[i] * k + o[n - fade + i] * (1 - k);
            }
            Array.Resize(ref o, n - fade);
            return Normalise(o, 0.6);
        }

        private static float[] Mix(float[] a, float[] b)
        {
            float[] o = new float[Math.Max(a.Length, b.Length)];
            for (int i = 0; i < a.Length; i++) o[i] += a[i];
            for (int i = 0; i < b.Length; i++) o[i] += b[i];
            return Normalise(o, 0.6);
        }

        private static float[] Normalise(float[] o, double peak)
        {
            float max = 1e-6f;
            for (int i = 0; i < o.Length; i++) max = Math.Max(max, Math.Abs(o[i]));
            float k = (float)(peak / max);
            for (int i = 0; i < o.Length; i++) o[i] *= k;
            return o;
        }
    }
}
