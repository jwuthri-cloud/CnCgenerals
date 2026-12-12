// Review pictures of the resource deposits in a real match (docs/art/codex-resource-deposits/README.md): a watched match
// (seed 4) on spike-crossing and on Paris, driven in the editor as MapGreybox.ParisMatch does, with the match camera put
// over the first harvester that digs at a deposit, and later over the most worked deposit. Writes
// Report/deposits/<map>-*.png. Run after a round (the match step makes the materials and the deposit prefabs).
// Usage: Unity -batchmode -projectPath unity -executeMethod Rts.Editor.DepositShots.Shoot -depositMap <map> -logFile <file>
// One map per editor start: a second match in the same edit-mode process inherits look caches that Unity cannot
// destroy outside play mode.
using System;
using System.IO;
using Rts.Run;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Rts.Editor
{
    public static class DepositShots
    {
        private const int W = 1920, H = 1080;
        private const int MAX_STEPS = 6000;

        public static void Shoot()
        {
            int code = 0;
            try
            {
                string[] args = Environment.GetCommandLineArgs();
                int at = Array.IndexOf(args, "-depositMap");
                ShootMap(at >= 0 && at + 1 < args.Length ? args[at + 1] : "spike-crossing");
            }
            catch (Exception error)
            {
                Debug.LogError("DepositShots: " + error);
                code = 1;
            }
            EditorApplication.Exit(code);
        }

        private static void ShootMap(string map)
        {
            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            RenderTexture target = new RenderTexture(W, H, 24, RenderTextureFormat.ARGB32);
            target.Create();
            double clock = 0;
            InputFrame frame = new InputFrame();
            GameObject holder = new GameObject("Deposit match");
            Rts.Game.MatchBoot boot = holder.AddComponent<Rts.Game.MatchBoot>();
            boot.options = new Rts.Game.MatchBootOptions
            {
                config = MatchConfig.Create(4, map, true, 8, null),
                target = target,
                clockMs = () => clock,
                input = (app, last) => { frame.Clear(); frame.SetScreen(W, H); return frame; },
            };
            System.Reflection.BindingFlags hidden = System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic;
            typeof(Rts.Game.MatchBoot).GetMethod("Start", hidden).Invoke(boot, null);
            if (boot.startError != null) throw new InvalidOperationException("the match did not start: " + boot.startError);
            System.Reflection.MethodInfo update = typeof(Rts.Game.MatchBoot).GetMethod("Update", hidden);
            Action step = () => { clock += 50; update.Invoke(boot, null); };
            string folder = Path.Combine(Path.GetDirectoryName(Application.dataPath), "Report", "deposits");
            Directory.CreateDirectory(folder);
            Action<string, double, double, double> shoot = (name, x, z, radius) =>
            {
                boot.app.camera.LookAt(x, z);
                boot.app.camera.SetRadius(radius);
                step();
                Shots.Capture(boot.matchCamera, W, H, Path.Combine(folder, map + "-" + name + ".png"));
            };
            int steps = 0;
            bool dug = false;
            for (; steps < MAX_STEPS && !dug; steps++)
            {
                step();
                if (Digging(boot.lastOutput, out double x, out double z) && steps > 40)
                {
                    shoot("dig", x, z, Rts.Run.MatchCamera.MIN_RADIUS);
                    shoot("dig-wide", x, z, 34);
                    dug = true;
                }
            }
            // Later, before the end panel covers the middle: the most worked deposit, once it is down to a third, and
            // once it is spent.
            bool third = false, spent = false;
            for (int i = 0; i < 4000 && !spent && boot.lastOutput != null && !boot.lastOutput.over; i++)
            {
                step();
                if (!Worked(boot.lastOutput, out double wx, out double wz, out double amount)) continue;
                if (!third && amount <= 1.0 / 3.0 && amount > 0) { shoot("third", wx, wz, Rts.Run.MatchCamera.MIN_RADIUS); third = true; }
                if (amount <= 0) { shoot("spent", wx, wz, Rts.Run.MatchCamera.MIN_RADIUS); spent = true; }
                if (third || spent) Debug.Log("DepositShots: " + map + " worked deposit at " + wx + ", " + wz + " amount " + amount + " tick " + boot.lastOutput.tick);
            }
            Debug.Log("DepositShots: " + map + " pictures in " + folder + (dug ? "" : " (no harvester dug)"));
            UnityEngine.Object.DestroyImmediate(holder);
            target.Release();
        }

        /// A harvester that stands within 1.6 of a deposit that shows; the point between them.
        private static bool Digging(FrameOutput output, out double x, out double z)
        {
            x = z = 0;
            if (output == null || output.units == null || output.resources == null) return false;
            FeedUnits units = output.units;
            FeedResources r = output.resources;
            for (int i = 0; i < units.count; i++)
            {
                if (units.kind[i] != MatchFeed.KIND_VEHICLE_HARVESTER || units.state[i] == Rts.Sim.ConstantsModule.STATE_MOVING) continue;
                for (int n = 0; n < r.count; n++)
                {
                    if (!r.shown[n]) continue;
                    double dx = r.x[n] - units.x[i], dz = r.z[n] - units.z[i];
                    if (dx * dx + dz * dz > 1.6 * 1.6) continue;
                    x = (r.x[n] + units.x[i]) / 2;
                    z = (r.z[n] + units.z[i]) / 2;
                    return true;
                }
            }
            return false;
        }

        private static bool Worked(FrameOutput output, out double x, out double z, out double amount)
        {
            x = z = 0;
            amount = 2;
            if (output == null || output.resources == null) return false;
            FeedResources r = output.resources;
            for (int n = 0; n < r.count; n++)
            {
                if (!r.shown[n] && !r.spent[n]) continue;
                double a = r.spent[n] ? 0 : r.amount[n];
                if (a >= amount) continue;
                amount = a;
                x = r.x[n];
                z = r.z[n];
            }
            return amount < 2;
        }
    }
}
