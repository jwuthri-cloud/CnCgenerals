// The player's settings, kept between runs in PlayerPrefs: quality preset, resolution and display mode, camera scroll
// speed and the sound volumes. A setting that was never saved is not applied, so a fresh install (and every test) keeps
// the project's own values.
using System;
using UnityEngine;

namespace Rts.Game
{
    public static class GameSettings
    {
        private const string QUALITY = "rts.quality", WIDTH = "rts.width", HEIGHT = "rts.height", FULL_SCREEN = "rts.fullScreen";
        private const string SCROLL = "rts.scrollPercent", VOLUME = "rts.volumePercent", EDGE = "rts.edgeScroll";
        public const int SCROLL_MIN = 25, SCROLL_MAX = 300, VOLUME_MAX = 100, STEP = 25, VOLUME_STEP = 10;

        public static int quality => PlayerPrefs.GetInt(QUALITY, QualitySettings.GetQualityLevel());
        public static int width => PlayerPrefs.GetInt(WIDTH, Screen.currentResolution.width);
        public static int height => PlayerPrefs.GetInt(HEIGHT, Screen.currentResolution.height);
        public static bool fullScreen => PlayerPrefs.GetInt(FULL_SCREEN, Screen.fullScreen ? 1 : 0) == 1;
        /// The screen edge pans the camera, in full screen and in a window. On unless switched off.
        public static bool edgeScroll => PlayerPrefs.GetInt(EDGE, 1) == 1;
        /// Percent of the camera's pan speed (arrow keys and the screen edge).
        public static int scrollPercent => PlayerPrefs.GetInt(SCROLL, 100);
        /// Percent: the master volume (SoundBus.Master).
        public static int volumePercent => PlayerPrefs.GetInt(VOLUME, 80);

        /// Percent of a sound bus; Master is volumePercent. Unsaved buses play at their default: music, voices and
        /// the interface sit under the battle.
        public static int SoundPercent(SoundBus bus)
        {
            return bus == SoundBus.Master ? volumePercent : PlayerPrefs.GetInt("rts.sound." + bus, DefaultSoundPercent(bus));
        }

        public static int DefaultSoundPercent(SoundBus bus)
        {
            switch (bus)
            {
                case SoundBus.Music: return 50;
                case SoundBus.Interface: return 50;
                case SoundBus.Voice: return 80;
                default: return 100;
            }
        }

        public static void StepSound(SoundBus bus, int by)
        {
            if (bus == SoundBus.Master) StepVolume(by);
            else Save("rts.sound." + bus, Clamp(SoundPercent(bus) + by * VOLUME_STEP, 0, VOLUME_MAX));
        }

        /// Applies every saved setting. MainMenu calls it at start; each setter applies its own value.
        public static void Apply()
        {
            if (PlayerPrefs.HasKey(QUALITY)) QualitySettings.SetQualityLevel(Clamp(quality, 0, QualitySettings.names.Length - 1), true);
            if (PlayerPrefs.HasKey(WIDTH) || PlayerPrefs.HasKey(FULL_SCREEN))
            {
                Screen.SetResolution(width, height, fullScreen ? FullScreenMode.FullScreenWindow : FullScreenMode.Windowed);
            }
        }

        public static void StepQuality(int by)
        {
            Save(QUALITY, Clamp(quality + by, 0, QualitySettings.names.Length - 1));
        }

        /// The next or previous of Screen.resolutions (distinct sizes), from the current size.
        public static void StepResolution(int by)
        {
            Resolution[] all = Screen.resolutions;
            if (all.Length == 0) return;
            int at = 0;
            for (int i = 0; i < all.Length; i++) if (all[i].width == width && all[i].height == height) at = i;
            int next = at;
            do next = Clamp(next + by, 0, all.Length - 1);
            while (next != 0 && next != all.Length - 1 && all[next].width == all[at].width && all[next].height == all[at].height);
            PlayerPrefs.SetInt(WIDTH, all[next].width);
            Save(HEIGHT, all[next].height);
        }

        public static void ToggleFullScreen()
        {
            Save(FULL_SCREEN, fullScreen ? 0 : 1);
        }

        public static void ToggleEdgeScroll()
        {
            Save(EDGE, edgeScroll ? 0 : 1);
        }

        public static void StepScroll(int by)
        {
            Save(SCROLL, Clamp(scrollPercent + by * STEP, SCROLL_MIN, SCROLL_MAX));
        }

        public static void StepVolume(int by)
        {
            Save(VOLUME, Clamp(volumePercent + by * VOLUME_STEP, 0, VOLUME_MAX));
        }

        private static void Save(string key, int value)
        {
            PlayerPrefs.SetInt(key, value);
            PlayerPrefs.Save();
            Apply();
        }

        private static int Clamp(int value, int min, int max)
        {
            return Math.Min(max, Math.Max(min, value));
        }
    }
}
