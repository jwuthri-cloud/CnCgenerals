// The match setup screen (Rts.Game.MatchSetupScreen): it shows the map, the setting "Resources per deposit" and the factions,
// a preset and the faction keys change them, and Start match hands MatchBoot a config with those values. Writes unity/Report/play/setup-screen.png (not listed
// in a states file, so the round does not check it): the picture of the setting for a person.
using System;
using System.Collections;
using System.IO;
using NUnit.Framework;
using Rts.Game;
using UnityEngine;
using UnityEngine.Experimental.Rendering;
using UnityEngine.TestTools;

namespace Rts.Tests.Play
{
    [TestFixture]
    public sealed class SetupScreenTests
    {
        private const int WIDTH = 1920;
        private const int HEIGHT = 1080;

        [UnityTest, Timeout(120000)]
        public IEnumerator SetupScreenSetsTheResourceSetting()
        {
            RenderTextureDescriptor descriptor = new RenderTextureDescriptor(WIDTH, HEIGHT, RenderTextureFormat.ARGB32, 24, 1, RenderTextureReadWrite.Default);
            descriptor.graphicsFormat = GraphicsFormat.R8G8B8A8_SRGB;
            descriptor.msaaSamples = 4;
            descriptor.useMipMap = false;
            RenderTexture target = new RenderTexture(descriptor);
            if (!target.Create()) throw new InvalidOperationException("SetupScreenTests: no render target of " + WIDTH + " x " + HEIGHT);
            GameObject root = new GameObject("SetupScreenTests");
            try
            {
                MatchBoot boot = root.AddComponent<MatchBoot>();
                boot.enabled = false;
                MatchSetupScreen screen = root.AddComponent<MatchSetupScreen>();
                screen.target = target;
                yield return null;
                yield return null;
                if (screen.percent != 100) Assert.Fail("the screen starts at " + screen.percent + "%, expected the Inspector default 100%");
                screen.SetPercent(50);
                if (screen.faction != 0 || screen.enemyFaction != 0) Assert.Fail("the screen starts at factions " + screen.faction + ", " + screen.enemyFaction + ", expected 0 (usa) for both");
                if (Array.IndexOf(screen.maps, "spike-crossing") < 0 || Array.IndexOf(screen.maps, "paris") < 0)
                {
                    Assert.Fail("the screen lists the maps " + string.Join(", ", screen.maps) + ", expected spike-crossing and paris");
                }
                if (screen.maps[screen.mapIndex] != "spike-crossing") Assert.Fail("the screen starts on " + screen.maps[screen.mapIndex] + ", expected the Inspector default spike-crossing");
                screen.SetMap(Array.IndexOf(screen.maps, "paris"));
                screen.SetFaction(2);
                screen.SetEnemyFaction(1);
                yield return null;
                yield return null;
                string folder = Path.Combine(Path.GetDirectoryName(Application.dataPath), "Report", "play");
                FrameCapture.WritePng(screen.screenCamera, WIDTH, HEIGHT, Path.Combine(folder, "setup-screen.png"));
                screen.StartMatch();
                if (!boot.enabled) Assert.Fail("Start match did not enable MatchBoot");
                if (boot.options == null || boot.options.config == null || boot.options.config.resourcePercent != 50)
                {
                    Assert.Fail("Start match did not give MatchBoot a config with 50%");
                }
                if (boot.options.config.mapName != "paris") Assert.Fail("Start match gave MatchBoot the map " + boot.options.config.mapName + ", expected paris");
                if (boot.options.config.NextMatch().mapName != "paris") Assert.Fail("Play again does not keep the map paris");
                string[] factions = boot.options.config.factions;
                if (factions == null || factions.Length != 2 || factions[0] != "soviet" || factions[1] != "china")
                {
                    Assert.Fail("Start match did not give MatchBoot the factions soviet and china");
                }
                // The match itself is not started here: PlayMatchTests covers MatchBoot.
                boot.enabled = false;
            }
            finally
            {
                UnityEngine.Object.Destroy(root);
                target.Release();
                UnityEngine.Object.Destroy(target);
            }
        }
    }
}
