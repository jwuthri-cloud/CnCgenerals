# The Unity build: how to run it

The game has two builds. The browser build is the reference. The Unity build lives on the branch `unity`, in the folder `unity/`. It uses the same game logic, ported to C# (`unity/Assets/Rts/Core/`), and draws the game with Unity 6.3 LTS and the Universal Render Pipeline.

## Where it stands

- The C# logic is checked in CI against the TypeScript code on every push ([port-conventions.md](port-conventions.md), section 9).
- The game without an engine (`unity/Assets/Rts/Run/`) also runs in CI: whole matches without a screen ([unity-layer.md](unity-layer.md), section 7.7).
- The Unity code (`Game/`, `Editor/`, `Tests/`) was written on a machine without Unity. CI compiles it against hand-written declarations of the Unity API. It runs in Unity only in a test round: [round-log.md](round-log.md) says how far the rounds are.
- A coding agent on the machine with Unity starts with [agent-start.md](agent-start.md), not with this page: it runs the rounds, fixes what they show, and keeps [round-log.md](round-log.md). That file also gives the words for the developer to say to it.
- So the first real check is the test round below, on a machine with Unity. The contract of the Unity side is [unity-layer.md](unity-layer.md). [open-risks.md](open-risks.md) lists the Unity calls that no documentation page confirms, and what the round shows when one of them is wrong.

## What to install on the machine with Unity

The developer installs and signs in. The agent never does.

1. The Unity Hub, from Unity's own site.
2. In the Hub: sign in and add a licence that Unity's terms allow.
3. In the Hub: the editor **Unity 6.3 LTS** (a version `6000.3.x`), the newest patch. Add no module and no code editor. On a Mac with Apple silicon, take the Apple silicon build.
4. Node 25 or later.
5. Git, with the right to push to the repository. GitHub does not take the password of the account for a push over HTTPS. Give a personal access token when git asks for the password, or sign in once with GitHub's command-line tool (`gh auth login`, and let it set git up), or use SSH.
6. The name and the address of the commits, set in the clone itself. The next section has the two commands, after the clone. `--push` makes public commits with the two values. It reads them only from the clone: a setting for every repository of the machine does not count. It stops when one of the two is missing or is not a value of yours (item 1 of the list about `--push` below). A "noreply" address of the git host keeps a real address out of the commits.

Keep the Hub's default folder for editors. Then the round finds the editor by itself. With another folder, give the editor program with `--unity <path>` or the environment variable `UNITY_EDITOR`.

## The first round

Clone into a folder that no cloud service syncs. On a Mac, do not clone under Desktop or Documents when iCloud Drive keeps them. `<repository>` is the address of this repository at the git host (its HTTPS address, unless you use SSH), and `<folder>` is the folder that the clone makes.

```bash
git clone <repository>
cd <folder>
git switch unity
```

In a clone that you have: go into its folder, then `git switch unity`, then `git pull`.

Then set the name and the address of the commits (item 6 of the install list), once in each new clone. When the last commit of the branch is yours, these two lines take both values from it. Else put your own values in place of the two `$(...)` parts, between the quotes.

```bash
git config user.name "$(git log -1 --format=%an)"
git config user.email "$(git log -1 --format=%ae)"
```

Close the project in the Unity editor, if it is open there: batch mode cannot open a project that an editor has open. On a Mac, keep the lid open and the power plugged in (section "The systems"). Then the round:

```bash
node tools/unity/run.mjs
```

The round writes `unity/Report/report.md`. Read it before the next command, most of all its section "Log lines of the failed steps" when a step failed: the next command makes the report public, and the tool cannot know every private text of an editor log (section "What the report says"). Then the push of the result:

```bash
node tools/unity/run.mjs --push
```

The round and the push are two blocks on purpose. Two lines that you paste together run one after the other, also when the first one fails: the push would start before you can read the report. Without the right to push to the repository, leave the push out: the report stays on the machine, in `unity/Report/`.

- `node tools/unity/run.mjs` runs seven steps. Each is its own start of the editor in batch mode, with a time limit:

| Step | What | Passes when |
|---|---|---|
| `open` | Opens the project. Unity fetches the packages and compiles the scripts. The first time takes long | No compiler error |
| `setup` | Sets the project up (colour space, render pipeline, input system) | The step ends with `ok` |
| `tests` | The edit-mode tests | No failed test |
| `models` | Makes one prefab per unit type: the types of the match data and those of `units.json` | Every type of `units.json` has a real model. A type that `units.json` does not name is a plain box, and passes |
| `shot` | Makes the model row scene and one picture of 1920 x 1080 pixels | The picture exists and has more than 1,000 colours |
| `match` | Makes the materials and the match scene, and puts the scene first in the build list | The step ends with `ok`, and the match scene is first in the build list |
| `playtests` | The play-mode tests: a watched match to its end, a scripted match of a person, the projection check, with pictures | No failed test, and every picture is 1920 x 1080 with more than 1,000 colours |

- A failed step does not stop the later ones, except `open`: with a compiler error nothing else can run.
- Ctrl-C stops the round and the editor of its step. A step can be silent for a long time: its log grows in `unity/Report/logs/`.
- `match` needs the render pipeline of `setup`. It makes a missing prefab itself. `playtests` needs what `models` and `match` made.
- The time limits in minutes: `open` 60, `setup` 20, `tests` 30, `models` 30, `shot` 20, `match` 20, `playtests` 60.
- Options: `--steps match,playtests` runs only some steps, always in the order of the table. `--timeout 90` sets the time limit of each step in minutes. `--unity <path>` names the editor program. `--help` prints all of them.
- `node tools/unity/run.mjs --push` sends the result back through git:
  1. It reads the name and the address of the commits from the clone (item 6 of the install list), prints them, and stops when one is missing or empty. It also stops when one is not a value of yours: a value between `<` and `>`, or a `$(...)` that the shell did not run. And it stops, with nothing pushed, when there is no report yet, or when the report holds one of the four private texts that stop a report (section "What the report says"). It gives the name and the address to git itself, so a name from the shell cannot take their place. Its commits have no signature, give their time in UTC, and take no tag with them.
  2. It looks for what stands in the way of a commit to the current branch: a changed file that the round may not commit, a private text or an id of a cloud project in a file of the round, local commits that are not on `origin`, or a branch that `origin` does not have and that holds commits of its own. This is the first contact with `origin`: git may ask you to sign in here. If the contact fails, nothing is pushed.
  3. It commits the report and its pictures to the branch `unity-report` and pushes it, whatever step 2 found. Your checkout stays on its branch. Nothing in the work tree can hold the report back.
  4. If step 2 found something, it lists it, commits nothing to the current branch and ends with the exit code 2. The message of the report's commit, which is public, says so too: it names the paths under `unity/` and only counts the other paths.
  5. Else it commits what Unity made and the project needs to the current branch: the `.meta` files under `unity/Assets/` (not under `Generated/`), `unity/ProjectSettings/`, `unity/Packages/packages-lock.json` and `unity/Packages/manifest.json` (when Unity wrote it again), and the two settings files that the render pipeline makes at the root of `unity/Assets/` (`UniversalRenderPipelineGlobalSettings.asset` and `DefaultVolumeProfile.asset`). It leaves out the build list `unity/ProjectSettings/EditorBuildSettings.asset`: it names the generated match scene, which differs on each machine, and the step `match` writes it again. Before the commit it checks the files for private texts and for a cloud project id or an organisation id. Then it pulls with rebase and pushes.
  6. It prints what it did. It never forces a push.
- `node tools/unity/run.mjs --self-test` checks the parts of the tool that need no Unity.
- `node tools/unity/test/e2e.mjs` is the end-to-end test of the tool. It runs whole rounds and pushes in throwaway clones under the system's temporary folder, with a local bare repository as `origin`, and with a stand-in for the editor (`tools/unity/test/fake-editor.mjs`) that writes what the C# and the Test Framework write. It needs macOS or Linux, takes about a minute, and `--keep` keeps its folder.
- The end-to-end test proves nothing about Unity: it shows only that the tool reads, reports and pushes what the stand-in writes. It uses `--timeout 0.05` (3 seconds) to test the time limit. The log lines, the test messages and the faults of the stand-in follow the C# and the form of real editor logs, but they are not copies of a real log.

## The systems

The round was tested only on macOS, with the stand-in.

On a Mac:

- The round asks macOS to stay awake until it ends (`caffeinate`, a part of macOS). The display may still sleep, and a closed lid can still sleep the machine: keep the lid open and the power plugged in.
- On a new Mac, the first `git` command can offer to install Apple's command line developer tools, which hold git.
- The command blocks of the first round have one command per line and no comment after a command. The shell of macOS (zsh) does not read `#` as the start of a comment in a line that you type or paste, unless it is set up to: the words of the comment go to the command.

On Windows and Linux two things differ:

- On Windows, `cmd.exe` does not know `$(...)`. Use PowerShell for the two `git config` lines of the first round, or give the two values yourself. PowerShell may garble a letter outside ASCII in the name: check the name and the address that `--push` prints first.
- The round never passes `-nographics`, so the editor starts its graphics device in each step. On Linux, start the round in a desktop session with a display, not over a plain SSH login.

## What the report says

The round writes `unity/Report/report.md` (for a person) and `unity/Report/report.json` (for a program). The pictures lie next to them: the model row in `unity/Report/`, the pictures of the match in `unity/Report/play/`. The report gives:

- the editor version (from the editor log, else from the path of the editor), the system family, the commit, and the result;
- the work tree: the files that the round reads and that differ from the commit at its start, and what changed while the round ran (below);
- the result, the time and the exit code of each step;
- every compiler error with its file and line;
- the edit-mode tests and the play-mode tests: the counts, and every failed test with its message;
- the table of the models: type, model, triangles, fitted size in tiles; a type without a model shows "box (no model)";
- the match:
  - the assets of the step `match`: the scene, the first scene of the build list, and each material with its shader and render queue;
  - the watched match: winner, reason, ticks and final hash in Unity and in the oracle, then the frames and seconds;
  - the scripted match: frames, last tick, whether the match is over, the fault, and a table of its pictures by frame and tick;
  - the projection check: the points, the points checked, and the largest and mean error in pixels;
- every picture, with its size and its number of colours;
- for each failed step, the error lines of its log. A step that was stopped, crashed or left no result also gets the last lines of its log, and so does a step whose log names no error. An editor log holds error lines that do not matter, so the last lines show where a crash or a hang happened.

The commit of the report is the commit at the start of the round. When git gives no answer, the report says that the commit and the work tree are not known. That is so without git, without a repository, on a branch without a commit, and in a copy of the files that has no `.git` of its own and lies in a folder of another repository. Else the report says which files the round ran that are not as in that commit:

- **At the start.** It counts and names the paths that the round reads and that differ from the commit. The round reads every path under `unity/` that git does not ignore, also a new file that git does not know yet. Outside `unity/` it reads five files: the tool (`tools/unity/run.mjs`, `tools/lib/png.mjs`), and what the tests read (`dotnet/oracle/engine-hashes.jsonl`, `dotnet/oracle/engine-match-hashes.jsonl`, `maps/spike-crossing/map.json`).
- **Files of a kind that Unity writes.** These are the `.meta` files, `unity/ProjectSettings/`, the package files and the two settings files of the render pipeline. A new one is not counted, whoever made it: every round leaves such files until `--push` commits them. One that the commit holds and that differs now is counted: Unity or a person changed it, for example the package list `unity/Packages/manifest.json`. The generated files and the report itself are never counted.
- **Other paths.** A path that is not committed and that the round does not read is only counted, for example the log of the rounds. The report, which is public, does not name it.
- **While the round ran.** The round reads the commit and the work tree again after its last step. The report says when the commit changed. It also counts and names the paths that the round reads and that changed: a path that differs from the commit at one end of the round only, or a file whose content changed. Each step compiles the files as they are when it starts, so the steps of such a round may have run different files. Two groups are not watched here: the files of a kind that Unity writes, because the round changes them itself, and the two files of the tool, because Node loaded them before the start.
- **Limits.** A file that is as in the commit at the start and at the end does not show, whatever happened in between. So change no file while a round runs. A file that git ignores does not show at all, and neither does one that is marked for git as not to be looked at. A folder that git names as one path (a repository inside the work tree) is compared by its name only, and a link by the place that it points to.
- **Names.** `report.md` gives at most 50 names in a list and `report.json` at most 500. Both give the full number. A private text in a name is replaced as in the rest of the report, also a part that looks like an e-mail address. The name of a file under `unity/` that was not committed goes out with the report, also when the file is removed or committed later.
- The round prints a line at its end for each of these cases: files that differ from the commit, a change while the round ran, and no answer from git, at the start or only at the end.

The play-mode tests write one states file per test into `unity/Report/play/` (`watch`, `scripted`, `projection`). The round reads them and puts them into `report.json`, so the states files are not pushed.

The tool replaces these texts in the report:

- the repository folder (`<repo>`), the home folder (`<home>`), the user name (`<user>`) and the host name (`<host>`). It stops with an error if one of the four is still there. A user name or a host name that is also a word of the report itself (`test`, `unity`) makes this check fail at the end of the round;
- on a Mac, also the local host name and the computer name (`<host>`) and the full name of the account (`<user>`), when the name has 4 or more characters. These never stop the report. When the system does not give one of them, the round prints a warning and does not replace it;
- e-mail addresses (`<email>`) and IPv4 addresses (`<ip>`);
- a value of 8 or more characters after "Id" or "ID" and a ":" or "=", as in `Machine Id: ...`, `machineId=...` and `"machineId": "..."`, and after "serial", "serial number" or `serialNumber` (`<id>`).

The last two lines are guesses at what an editor log can hold: an address or an id in another form stays. The tool removes nothing else. It replaces each text in the whole line first and cuts a long line to 300 characters after that. The error lines and the last lines of a failed step are lines of the editor log, and the tool cannot know every private text that the editor may write there. The branch `unity-report` is as public as the repository: read the section "Log lines of the failed steps" of `unity/Report/report.md` before `--push`. The round says so at its end when the report holds such lines.

The full logs stay on the machine, in `unity/Report/logs/`. They are never pushed. Look there when the error lines of the report are not enough.

## How to play a match by hand

1. Run the test round once (`node tools/unity/run.mjs`). It sets the project up and makes the prefabs, the materials and the match scene.
2. Open the project in the editor (section "How to open the project by hand").
3. Use the menu **Rts > Play Match**. It makes what is missing, asks to save the scenes you changed, opens the match scene, sets the Game view (see below) and starts play mode. Leave play mode with the Play button of the editor.
4. Click into the Game view first, so that it gets the mouse and the keys.

### Why live play can look worse than the round's pictures, and the fix

The round draws its pictures off-screen at 1920 x 1080 pixels with 4x MSAA. Live play in the editor draws at the pixel size of the Game view, so it looks worse when:

- **The Game view is small.** A docked Game view on a 2560 x 1440 screen is often about 1300 x 730 pixels. The world then has about half the pixels of a picture. The HUD is laid out for a screen 1080 units high, so it shrinks with the view and its text gets small and soft.
- **The Game view is zoomed in.** A Scale slider above 1x enlarges the pixels.
- **On a Retina screen, "Low Resolution Aspect Ratios" is on.** The Game view then draws at half the resolution and doubles each pixel.

The fixes:

- **Rts > Game View 1920 x 1080** selects a fixed 1920 x 1080 size (it adds the size once), turns "Low Resolution Aspect Ratios" off and sets the scale to 1x. **Rts > Play Match** does this before each start. These settings cannot change during play. If the editor window is smaller than 1920 x 1080, the view is scaled down to fit and is still soft. Use **Play Maximized** in the Game view's toolbar, or a larger screen.
- **Rts > Build and Play** builds a macOS player into `unity/Builds/macOS/Rts.app` (not committed) and opens it. It runs full screen at the screen's own resolution with 4x MSAA, and it is the sharpest way to play. Quit it with Cmd+Q.
- At frame 30 of a live match, the Console logs the size the camera draws at, the MSAA, the quality level and the screen's dpi. Check it there.

### The cursor and picking

- The game draws the cursor itself, on a canvas over the view, at the exact point that a click picks at. The system cursor is hidden while the pointer is over the match and comes back over menus and outside the view. The cursor is 32 HUD units high, so it scales with the screen like the HUD.
- What a click picks is `Rts.Run.Picker`, a view rule (the match rules do not change): a unit has a pick circle around its body with a radius of at least 14 HUD units, at any zoom; a structure is picked anywhere on the box of its drawn model, roof included; units come before structures, and the nearest unit to the pointer wins. A drag box takes your units whose pick circle touches it.
- A faint ring shows what a left click would pick: in the selection colour for your own things, in red for the others. The cursor changes by the same pick.

The settings of the match are on the component `MatchBoot` of the object `Match` in the scene `Assets/Rts/Generated/Scenes/Match.unity`. Select the object and change them in the Inspector:

| Setting | Default | Values |
|---|---|---|
| `seed` | 1 | 0 or more. A watched match with the same seed plays the same way each time |
| `watch` | off | Off: you play the first army against the computer player, with fog of war. On: two computer players fight and you watch, without fog of war |
| `speed` | 1 | 1, 2 or 4. When you watch, also 8, or -1 for the highest speed |
| `resourcePercent` | 100 | 10 to 400: "Resources per deposit", the share of the map's amount in each resource node. 100 is the map's own amounts. The setup screen starts at this value |

- Save the scene, then use the menu or the Play button.
- The match scene first shows the setup screen: "Resources per deposit" with `<` `>` (or the arrow keys, 10% a step) and the presets Scarce 25, Low 50, Normal 100, High 200. Start match (or Enter) starts the match with the other settings of the table.
- A value that is not allowed stops the start. The Console then shows the error.
- The step `match` of the next test round makes the scene again, with the default settings.
- "Play again" on the end screen starts a new match with the next seed and the same settings.

The controls are those of the browser build, with the Unity build's own additions:

| Input | What it does |
|---|---|
| Left click on your unit or structure | Selects it. With Shift: adds the unit to the selection, or takes it out |
| Left drag | Selects your units in the box. With Shift: adds them |
| Double click, or Ctrl and click, on your unit | Selects all your units of that type on the screen |
| F2, or Ctrl and A | Selects your whole army: every unit with a weapon, no harvester |
| Click a unit picture in the selection panel | Selects only that unit. With Shift: takes it out of the selection |
| Right click | The selected units move there. On an enemy: they attack that one, chase it while you see it, and stop when it dies or is lost. On a capture point (infantry): they capture it |
| Shift and right click | Queues the move, attack or capture after the current orders (up to 8). The selected units show their orders as dotted lines with a ring at each step. A right click without Shift replaces the queue |
| Ctrl and right click | Force fire: on any unit or structure, own ones too, the selected units attack it; on the ground, they fire at that point (splash hits everything there) |
| A, then left click | Attack move to that point. With Shift: queues it and stays in attack move |
| S | Stop: the selected units drop every order; they still fight enemies that come in sight |
| D | Hold position: they fire at enemies in range and never move |
| G, then left click | Guard that point (or where the clicked unit stands): they fight enemies that come within 8 tiles of it, then return |
| L, then left click | Patrol between where they stand and that point, fighting on the way |
| K, then left click | Force fire at the ground or at any unit, as Ctrl and right click |
| Z, X, C, V, B, N, M, Q, W, E, R, T, Y | The train and build buttons, in the order the command bar shows them |
| Left click after a build button | Places the structure. With Shift: you can place another one. While placing, a see-through copy of the building shows green or red, a dotted line shows your build range (14 tiles from your finished structures), and a note at the pointer says why it cannot go there |
| Escape, or right click | Cancels the attack move, patrol, guard or force-fire mode, the placing, the targeting or an aimed power. With none of them, Escape clears the selection; with nothing selected, it opens the pause menu |
| Ctrl and 1 to 9 | Stores the selection as a group. Cmd works too, but not in the Unity editor on a Mac (see below) |
| 1 to 9 | Selects the group. The same digit twice quickly centres the camera on it. With nothing selected, the panel lists the groups; a click selects one |
| H or Space | Centres the camera on your base and goes back to the start zoom |
| F3 | Centres the camera on the selection |
| F5, F6, F7, F8 | The four rank powers of your faction, in the order of the power buttons under the top bar on the left: buys the power when its button says "Buy" (a command point), uses it when it says "Ready". A power with no aim acts at once; Field Promotion acts on the selected units; an aimed power shows a circle of its reach at the pointer, then a left click casts it (Marked Strike, Signal Jam, Air Cover, Smoke Screen and Field Workshop only on a point you see or a remembered enemy structure). A click on the button does the same |
| Backspace | Moves the camera to the last alert that has a place. A click on an alert does the same for that alert |
| Arrow keys | Pan the camera, relative to the screen |
| Pointer at a screen edge | Pans, in full screen and in a window, when the pointer is in the view and not over a HUD panel. Settings > Screen edge scroll turns it off |
| Middle drag | Turns the view about the point it looks at |
| Comma and Period, or PageDown and PageUp, or Alt with Left and Right | Turn the view left and right while held |
| Home, or a double middle click | Turns the view back to the default heading |
| Mouse wheel, or two fingers up and down on a trackpad or Magic Mouse | Zooms towards the pointer, smoothly; a trackpad zooms in proportion to the swipe. Over a HUD panel it zooms about the middle of the view |
| = or numpad +, - or numpad - | Zoom in and out while held (not with Ctrl or Cmd) |
| The - and + buttons at the top right of the minimap | Zoom out and in by one step |
| P | Pause on or off |
| F | Full screen on or off |
| Minimap | Left click or drag moves the camera. Right click sends the selected units there |
| Top bar | The speed buttons and the pause button |

When you watch, only the camera, the minimap, P, F, the speed and the pause work.

Alerts show above the minimap, and those with a place also ping the minimap: construction complete, unit ready, base or units under attack, unit lost, structure lost, research complete, low power (when the power goes short or out), not enough credits (a click on a button you cannot pay for) and superweapon ready. Each has a stable key (`Hud.ALERT_*`, sent to `Hud.alerted` for the sound), and each key shows at most once per gap, so a big fight gives one "lost" line every few seconds, not one per unit. Over an Iraq Generator Truck, a badge says PWR while it is parked and gives power, "..." while it settles, and OFF while it moves. A structure below half its health smokes; below a quarter it burns.

The letter keys work by their place on a US keyboard, not by the letter that is printed on the key. (The browser build reads the printed letter.) On an AZERTY keyboard, press Q for A and W for Z. On a QWERTZ keyboard, press Y for Z. The digits, the arrows, Space and Escape are the same on every layout.

On a Mac:

- Use Ctrl, not Cmd, for the groups and for Ctrl and A. Ctrl and right click (force fire) works with Cmd too. In the editor, Cmd with a digit can open a window of the editor, and Cmd and A is the editor's Select All.
- A right click on a trackpad is the "secondary click" of the system settings, by default a click with two fingers.
- Zoom with two fingers up and down on the trackpad (or one finger on a Magic Mouse), with = and -, or with the - + buttons on the minimap. A pinch does not zoom: the Input System gives Unity no pinch gesture on macOS.
- The zoom should follow the scroll direction of the system ("natural scrolling"), as the browser build does on the same machine. If it goes the other way, that is item 22 of [open-risks.md](open-risks.md): say so with the report. The first five scroll values of a run go to the log (`InputReader: scroll y ...`, in the Console or Player.log): send them with a report on the trackpad zoom speed.
- The first match shows a hint of the camera controls for a few seconds; it does not show again (PlayerPrefs key `rts.hint.controls`; delete it to see the hint again).
- Pan with the arrow keys alone. Ctrl with an arrow key or a digit can be a shortcut of Mission Control (System Settings > Keyboard > Keyboard Shortcuts).

## How to replace a model

See [unity/Assets/Rts/Models/README.md](../../unity/Assets/Rts/Models/README.md) and section 4 of [unity-layer.md](unity-layer.md). In short: put the new file in a new folder under `unity/Assets/Rts/Models/`, add an entry to `models.json`, point the unit type to it in `units.json`, and rebuild with the menu **Rts > Models > Rebuild** in Unity, or with `node tools/unity/run.mjs --steps models,shot`. A model needs a licence that allows its use, written into the ledger.

The maps work the same way: `node tools/unity/sync-assets.mjs` copies the map files from `maps/` to `unity/Assets/StreamingAssets/Maps/`, where the game reads them.

## How to open the project by hand

1. Run the test round once first: its `open` step fetches the packages and makes `unity/ProjectSettings/`, with the editor version of the project.
2. In the Unity Hub, in the window **Projects**: the menu **Add** (top right) > **Add project from disk**, and choose the folder `unity/` of the repository, not the root of the repository.
3. Open it with the 6.3 editor.
4. The scenes, prefabs and materials are made by editor scripts under `Assets/Rts/Generated/`. Do not edit them by hand: run the set-up, the model build or the step `match` again instead. Only the settings of `MatchBoot` (section "How to play a match by hand") are meant to be changed there.
5. Close the editor before the next test round.
