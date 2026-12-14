// The game shell (Rts.Game.GameFlow, MainMenu, GameShell): the main menu leads to the setup screen and the match; the
// pause menu stops the ticks and the match still ends as the oracle says; the end screen shows when a side is
// eliminated, with its stats, and Play again starts the next seed. The scene loads of GameFlow are replaced by the
// objects of each scene (GameFlow.MakeMenu, MakeMatch), so the tests need no build list.
// Writes main-menu.png, settings.png, sound.png, controls.png, pause-menu.png and end-screen.png to unity/Report/play/ (not
// listed in a states file, so the round does not check them): the pictures of the shell for a person.
using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using NUnit.Framework;
using Rts.Game;
using Rts.Matches;
using Rts.Play;
using Rts.Run;
using UnityEngine;
using UnityEngine.Experimental.Rendering;
using UnityEngine.TestTools;

namespace Rts.Tests.Play
{
    [TestFixture]
    public sealed class ShellTests
    {
        private const int WIDTH = 1920, HEIGHT = 1080;
        private const string MAP = "spike-crossing";
        /// The line of seed 1 in dotnet/oracle/engine-match-hashes.jsonl: a watched match of seed 1 ends so.
        private const long ORACLE_SEED = 1;
        // Milestone-1 slice 9 changed it on purpose (player rank and rank powers; it was 16228, 3418881841), the AI habits
        // (it was 31527, 2875057366), and milestone-1 slice 11 (the balance pass;
        // it was 9274, 4112498973), and slice 8
        // (aircraft and anti-air; it was 10394, 4246523106; slice 10,
        // superweapons and the Iraq Forward Post, 8004, 409514139; slice 7, 8143, 4169932486; slice 6, 8110, 2551064392;
        // slice 5, 7313, 4203687550; before slice 4, 6910, 1950229328).
        private const int ORACLE_TICKS = 77693;
        private const uint ORACLE_HASH = 2210768952;
        private const int MAX_FRAMES = 100000;

        private RenderTexture target;
        private GameObject current;
        private readonly List<string> loads = new List<string>();

        [SetUp]
        public void Prepare()
        {
            RenderTextureDescriptor descriptor = new RenderTextureDescriptor(WIDTH, HEIGHT, RenderTextureFormat.ARGB32, 24, 1, RenderTextureReadWrite.Default);
            descriptor.graphicsFormat = GraphicsFormat.R8G8B8A8_SRGB;
            descriptor.msaaSamples = 4;
            descriptor.useMipMap = false;
            target = new RenderTexture(descriptor);
            if (!target.Create()) throw new InvalidOperationException("ShellTests: no render target of " + WIDTH + " x " + HEIGHT);
            loads.Clear();
            GameFlow.target = target;
            GameFlow.next = null;
            GameFlow.load = path =>
            {
                loads.Add(path);
                if (current != null) UnityEngine.Object.Destroy(current);
                current = path == MatchResources.MENU_SCENE ? GameFlow.MakeMenu() : GameFlow.MakeMatch();
            };
        }

        [UnityTearDown]
        public IEnumerator Clean()
        {
            if (current != null) UnityEngine.Object.Destroy(current);
            current = null;
            GameFlow.target = null;
            GameFlow.next = null;
            GameFlow.load = path => UnityEngine.SceneManagement.SceneManager.LoadScene(path);
            yield return null;
            yield return null;
            target.Release();
            UnityEngine.Object.Destroy(target);
        }

        [UnityTest, Timeout(300000)]
        public IEnumerator MenuLeadsToTheSetupScreenAndTheMatch()
        {
            current = GameFlow.MakeMenu();
            MainMenu menu = current.GetComponent<MainMenu>();
            for (int i = 0; i < 600 && menu.shell == null; i++) yield return null;
            if (menu.shell == null) Assert.Fail("the main menu did not show");
            // The live background builds its map in its first frames.
            for (int i = 0; i < 30; i++) yield return null;
            Picture(menu.menuCamera, "main-menu.png");

            Assert.IsTrue(menu.shell.Press("settings"), "no Settings button");
            yield return null;
            Picture(menu.menuCamera, "settings.png");
            Assert.IsTrue(menu.shell.Press("sound"), "no Sound button");
            yield return null;
            Assert.IsTrue(menu.shell.Has("sound-effects-more"), "the sound page has no Effects volume");
            Picture(menu.menuCamera, "sound.png");
            Assert.IsTrue(menu.shell.Press("back"), "no Back button on the sound page");
            yield return null;
            Assert.IsTrue(menu.shell.Press("controls"), "no Controls button");
            yield return null;
            Picture(menu.menuCamera, "controls.png");
            Assert.IsTrue(menu.shell.Press("back"), "no Back button on the controls page");
            Assert.IsTrue(menu.shell.Press("back"), "no Back button on the settings page");
            Assert.IsTrue(menu.shell.Has("skirmish"), "Back did not return to the main menu");

            menu.shell.Press("skirmish");
            Assert.AreEqual(new[] { MatchResources.MATCH_SCENE }, loads.ToArray(), "Skirmish did not load the match scene");
            yield return null;
            yield return null;
            MatchSetupScreen setup = current.GetComponent<MatchSetupScreen>();
            MatchBoot boot = current.GetComponent<MatchBoot>();
            if (setup == null || boot.enabled) Assert.Fail("the match scene did not start at the setup screen");
            setup.StartMatch();
            for (int i = 0; i < 600 && (boot.app == null || boot.lastOutput == null); i++) yield return null;
            if (boot.startError != null) Assert.Fail("the match did not start: " + boot.startError);
            if (boot.lastOutput == null) Assert.Fail("the match drew no frame");
        }

        [UnityTest, Timeout(600000)]
        public IEnumerator PauseStopsTheTicksAndKeepsTheResult()
        {
            GameFlow.next = MatchConfig.Create(ORACLE_SEED, MAP, true, ProtocolModule.SPEED_MAX, null);
            current = GameFlow.MakeMatch();
            MatchBoot boot = current.GetComponent<MatchBoot>();
            GameShell shell = current.GetComponent<GameShell>();
            boot.options.input = EmptyInput();
            for (int i = 0; i < MAX_FRAMES && (boot.lastOutput == null || boot.lastOutput.tick < 2000); i++) yield return null;
            if (boot.lastOutput == null || boot.lastOutput.over) Assert.Fail("the match did not reach tick 2000 before the pause");

            shell.OpenPause();
            yield return null;
            int pausedAt = boot.lastOutput.tick;
            for (int i = 0; i < 30; i++) yield return null;
            Assert.AreEqual(pausedAt, boot.lastOutput.tick, "the ticks went on while paused");
            Assert.IsTrue(boot.app.State().paused, "the runner is not paused");
            Picture(boot.matchCamera, "pause-menu.png");

            Assert.IsTrue(shell.shell.Press("resume"), "no Resume button");
            for (int i = 0; i < MAX_FRAMES && boot.lastOutput.result == null; i++) yield return null;
            MatchResult result = boot.lastOutput.result;
            if (result == null) Assert.Fail("the match did not end; last tick " + boot.lastOutput.tick);
            Assert.AreEqual(ORACLE_TICKS, result.ticks, "ticks at the end");
            Assert.AreEqual(ORACLE_HASH, result.finalHash, "final hash");
            yield return null;
            Assert.IsTrue(shell.endShown, "no end screen after the end");
        }

        [UnityTest, Timeout(600000)]
        public IEnumerator EndScreenShowsWhenASideIsEliminated()
        {
            // A person who does nothing, at speed 4 with a clock of a second per frame: 16 ticks a frame.
            GameFlow.next = MatchConfig.Create(ORACLE_SEED, MAP, false, 4, null);
            current = GameFlow.MakeMatch();
            MatchBoot boot = current.GetComponent<MatchBoot>();
            GameShell shell = current.GetComponent<GameShell>();
            boot.options.input = EmptyInput();
            boot.options.clockMs = () => boot.frames * 1000.0;
            for (int i = 0; i < MAX_FRAMES && (boot.lastOutput == null || boot.lastOutput.result == null); i++) yield return null;
            MatchResult result = boot.lastOutput == null ? null : boot.lastOutput.result;
            if (result == null) Assert.Fail("the match did not end");
            Assert.AreEqual("elimination", result.reason, "the reason of the end");
            yield return null;
            Assert.IsTrue(shell.endShown, "no end screen");
            Assert.IsFalse(boot.hud, "the HUD still shows under the end screen");
            Assert.Greater(shell.stats.unitsBuilt[1], 0, "the computer player built no unit");
            Assert.Greater(shell.stats.structuresLost[result.winner == 0 ? 1 : 0], 0, "the loser lost no structure");
            Picture(boot.matchCamera, "end-screen.png");

            Assert.IsTrue(shell.shell.Press("again"), "no Play again button");
            Assert.AreEqual(new[] { MatchResources.MATCH_SCENE }, loads.ToArray(), "Play again did not load the match scene");
            MatchBoot next = current.GetComponent<MatchBoot>();
            Assert.IsTrue(next.enabled && next.options != null && next.options.config.seed == ORACLE_SEED + 1 && !next.options.config.watch,
                "Play again did not start the next seed with the same settings");
        }

        private static MatchInputSource EmptyInput()
        {
            InputFrame frame = new InputFrame();
            return (app, last) =>
            {
                frame.Clear();
                frame.SetScreen(WIDTH, HEIGHT);
                return frame;
            };
        }

        private static void Picture(Camera camera, string file)
        {
            string folder = Path.Combine(Path.GetDirectoryName(Application.dataPath), "Report", "play");
            FrameCapture.WritePng(camera, WIDTH, HEIGHT, Path.Combine(folder, file));
        }
    }
}
