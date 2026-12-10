# Start file for a coding agent on the machine with Unity

Date: 2026-12-09. This file is for an agent session whose working folder is a clone of this repository, on a machine that has Unity 6.3 LTS. Every session on that machine starts here: the first one and each later one. The first section is for the developer.

## What the developer does first

1. Install what [README.md](README.md) lists in "What to install on the machine with Unity". Then clone as its section "The first round" says, with the two lines for the name and the address of the commits. Do not run the round yourself: the agent does.
2. For commits by the agent: install `gitleaks` and `pre-commit`, then run `pre-commit install` once in the clone ([../handoff.md](../handoff.md), section 7, rule 10). Without them the agent still runs rounds and changes files, but it makes no commit and runs no `--push`.
3. Start the agent session in the folder of the clone. The Unity editor reads its licence and writes its caches outside the project, and it fetches packages. When the shell of the agent limits file or network access, run each round yourself in a terminal (`node tools/unity/run.mjs`): the agent then reads the report.
4. Give the session these words:

```text
Run "git switch unity" and "git pull --rebase --autostash". If git reports a conflict, stop and tell me. Then read docs/unity/agent-start.md and do what it says. You may commit on the branch unity. Ask me before each push.
```

The last two sentences are a choice. Without them the agent also asks before each commit. Each round makes Unity fetch the packages that `unity/Packages/manifest.json` names, and the packages that those need, from Unity's registry: with these words you allow that download, and no other.

## The task

Make the Unity build run. Done means two things. A round of all seven steps (no `--steps`) ends with the exit code 0, and the top of its report says `- Result: **pass**`. And the developer has played a match by hand.

The Unity code (`unity/Assets/Rts/Game/`, `Editor/`, `Tests/`) was written without an editor at hand, and it was compiled only against hand-written declarations of the Unity API. While [round-log.md](round-log.md) names no round, no line of it has run in Unity. So the first rounds will show faults. For each fault you find the cause, fix it, and run the round again.

The developer installs programs, signs in, accepts terms and looks at the game. You do the rest.

## What to read first

Read little. Read these four, in this order, and nothing else before the first command.

1. This file, to the end.
2. [round-log.md](round-log.md): its section "State" says what is fixed, what is open and what is next. When a round is in the log, continue from there.
3. [../handoff.md](../handoff.md), section 7 only: the rules of the project. The other sections are for a session on a machine without Unity. Do not use the start prompt of section 1: it is for the browser build.
4. [README.md](README.md): the sections "The first round" and "What the report says".

Read more only when a fault needs it:

| When | Read |
|---|---|
| A report with a failed step is there | [open-risks.md](open-risks.md): the Unity calls that no documentation page confirms, and what a round shows when one of them is wrong. Look for the fault there first |
| The fault is in the round or in the match | [unity-layer.md](unity-layer.md), the contract of the Unity code: section 6 is the round, section 7 is the match. [match-decisions.md](match-decisions.md) gives the reason of a choice |
| The fault is in `unity/Assets/Rts/Core/` | [port-conventions.md](port-conventions.md) |

## Checks at the start of each session

| Check | Command | Expected |
|---|---|---|
| The branch | `git branch --show-current` | `unity` |
| The work tree | `git status -sb` | The first line names the branch; it says `ahead` and a number when commits of this clone are not on `origin` and wait for a push. Below it, nothing in a new clone. After a round, the files that Unity made are listed, most of them `.meta` files and `unity/ProjectSettings/`: leave them as they are. Item 5 of the list about `--push` in [README.md](README.md) names them. `unity/ProjectSettings/EditorBuildSettings.asset` stays in this list for good: nothing commits it. Any other changed file is work of an earlier session: the section "State" of the log says what it is for. Finish it, check it with a round, and commit it, unless "Next" in that section says that the developer decides. Never run `git restore`, `git checkout --`, `git stash`, `git reset` or `git clean` on it. When the log does not explain it, show the developer `git diff --stat` and ask. When only `docs/unity/round-log.md` is changed, commit it with your next commit: it needs no round |
| Node | `node --version` | 25 or later. Do not install or switch Node |
| The tool of the round | `node tools/unity/run.mjs --self-test` | The last line starts with `self-test: pass` |
| No round and no editor is left over (on a Mac) | `pgrep -fl -- tools/unity/run.mjs`, then `pgrep -fl -- -batchmode` | No output from both. A line from the first: a round still runs. Wait until both print nothing, then read its report. A line from the second only: an earlier round left its editor behind. Ask the developer, and stop no process yourself |
| The hook for commits | `ls .git/hooks/pre-commit`, then `gitleaks version` | The file is there, and `gitleaks` prints its version |
| The name and the address of the commits | `git config --local --get user.name`, then `git config --local --get user.email` | Each prints a value. `git log -1 --format='%an <%ae>' origin/unity` shows those of the earlier commits (handoff, section 7, rule 11). When the two differ from them, ask the developer once whether that is meant. Do not set them yourself |

When one of the first five checks fails, tell the developer and stop. When the hook, `gitleaks`, the name or the address is missing, tell the developer once and go on: you run rounds and change files, but you make no commit and you run no `--push`, because `--push` makes commits too. The developer can run `--push` by hand, as [README.md](README.md) says.

Before the first round of a session, ask the developer once, and wait for the answer: the project is closed in the Unity editor. On a laptop the lid stays open, the power is plugged in, the display stays on and the screen is not locked until the rounds end. With a display that sleeps, the pictures can be black or a step can wait until its time limit ([open-risks.md](open-risks.md), entry 34).

## The loop

1. **Run the round:** `node tools/unity/run.mjs`. Start it in the background with no time limit of your own, and wait until it ends. The first `open` step can take up to an hour, a step can be silent for a long time, and a round can take up to four hours when every step runs to its time limit. Each round, also a round of some steps, first deletes the report of the round before. So when `unity/Report/report.md` is there and the log has no entry for it, write that entry first.
   - Exit code 0: every step that ran passed. Exit code 1: a step failed. Go to step 2.
   - Exit code 2: the round wrote no new report. Do not read `unity/Report/report.md`: it is from an earlier round, or it is not there. Read what the round printed: a line that starts with `error:`, or after a wrong option the first line of the output. When that line says `The report still holds ... It was not written.`, the round did run to its end, and its logs are in `unity/Report/logs/`: do not run it again, and tell the developer the line ([README.md](README.md), "What the report says"). A missing editor, a licence or a sign-in: ask the developer. Write no entry of a round: note the error in the section "State".
   - Exit code 129, 130 or 143: a signal stopped the round. There is no report. Run the check for a left-over editor again, then run the round again.
   - The signs of a shell that limits the editor: `open` fails with `the editor did not start`, or with an exit code while the report has no log line for `open`. Then the developer runs the rounds (first section, step 3).
2. **Read the report:** `unity/Report/report.md`. Do not read a log under `unity/Report/logs/` from start to end: an editor log is very long. Search it for the words of the fault, and only when the lines of the report are not enough. The last line of a round says `Next: node tools/unity/run.mjs --push`: that line is for a person who runs the round by hand. Your next step is the report. A step with the result `pass` is not a fault, also when its note says that the editor did not quit and was stopped.
3. **Take the faults of the first step that failed.** A failed `open` skips every later step. The other steps still run after a failure, but `match` needs `setup`, and `playtests` needs `models` and `match`: a fault there can cause the later ones.
   - Compiler errors of `open`: the six assemblies build on each other (`Rts.Core`, then `Rts.Run`, `Rts.Game`, `Rts.Editor`, then the two test assemblies), and an error in one can keep Unity from compiling those that need it. So take every compiler error of the first folder that has errors, in the order `Core/`, `Run/`, `Game/`, `Editor/`, `Tests/`. Fix each one whose cause you can show, then run `node tools/unity/run.mjs --steps open`. Progress means fewer errors in that folder, or none there and new errors in a later folder.
   - `open` says `stopped at the time limit` and the report lists no compiler error: most likely the first import was slow. Run `node tools/unity/run.mjs --steps open --timeout 120` once. When it stops at the limit again, ask the developer.
4. **Find the cause before you change code.** Look in this order: the entry of [open-risks.md](open-risks.md); the real API; the contract. The source of a package is under `unity/Library/PackageCache/` after the first `open` step. For the engine itself, read Unity's script reference for version 6000.3: many declarations in `dotnet/UnityStubs/` give the address of their page in a comment. To read a page is not a download. Keep what you measured apart from what you only infer.
5. **Fix it with the smallest change.** First write the line "Work in progress" of the section "State" in the log. The next section has the limits.
6. **Check the fix.** Run only the steps that the fix touches, with `--steps`, until they pass. The result of such a round counts only those steps.
7. **Commit the fix,** when you may commit: stage its files by name (section "Commits and pushes").
8. **Run the round with every step.** Its report then names the commit that holds the fix. Call a fault fixed only after this round.
9. **Write it down.** Add an entry to [round-log.md](round-log.md) for each round, as soon as you have read its report, and write its section "State" again. One line is enough for a round that shows nothing new. Copy lines from the report, not from a raw editor log: the report replaces private texts, a raw log does not. Commit the log with your next commit. When a round settles an entry of [open-risks.md](open-risks.md), write under the title of the entry what the round showed and in which round. Keep the entry and its number: other files cite the numbers.
10. **Ask the developer for a push** when a fix changes `Core/`, `Run/` or `dotnet/` (the CI run is their only check), when a round with every step passed, and when the developer ends the session.
11. **After three tries that leave the same fault line in the report, stop.** The section "State" counts the tries, also across sessions. Write what you tried into the log, set "Next" in the section "State" to "the developer decides", and ask the developer.

After the first round, the front page `README.md` is out of date: it says of the Unity build "It has not run in Unity yet: its first test round is the first check". On this branch, put these words in their place: "Its test rounds run on a machine with Unity: `docs/unity/round-log.md` on that branch gives the state". Commit the change with the log. Do not switch to `main` and do not commit there: tell the developer that the front page of `main` needs the same words.

## Limits of a fix

- **Unity is right, the declarations follow.** `dotnet/UnityStubs/` holds hand-written declarations of the Unity API, for the compile check in CI only. When the real API differs, change the code for the real API. Then change the declaration so that it says what Unity has, with the address of its documentation page ([unity-layer.md](unity-layer.md), section 1).
- **The rules of the game do not change here.** `unity/Assets/Rts/Core/` is a port of the TypeScript code, and CI compares what the two compute. A change in `Core/` or `Run/` must keep the behaviour: a piece of syntax that Unity's compiler rejects is such a change. When a rule of the game looks wrong, stop and tell the developer.
- **No test and no step is made weaker to pass.** Do not delete, skip or loosen a test, and do not edit an oracle file under `dotnet/oracle/`. Do not change `unity/Assets/Rts/Models/units.json`, `models.json` or a model file to make a step pass: a model that does not load is a fault to find in the code. When the expectation of a test is wrong, show why with the evidence, write it into the log, and then change the test.
- **Unity's own files are made by code, never by hand.** Do not write or edit a `.meta` file, a file of `unity/ProjectSettings/`, a `.unity`, `.prefab`, `.asset` or `.mat` file, or anything under `unity/Assets/Rts/Generated/`. Change what makes them: the editor scripts in `unity/Assets/Rts/Editor/`. The steps of the round then make the files again ([unity-layer.md](unity-layer.md), section 2).
- **The tool of the round has its own tests.** After a change of `tools/unity/run.mjs`, both must pass: `node tools/unity/run.mjs --self-test` and `node tools/unity/test/e2e.mjs` (about a minute; the last line is `e2e: pass`).
- **No new package and no other version** in `unity/Packages/manifest.json` without the developer (handoff, section 7, rule 6).
- **No other download and no install** without the developer's yes: no .NET SDK, no module of the editor, no model file (handoff, section 7, rules 3 and 6).
- **Nothing of the developer's accounts.** Do not read, copy or print a licence file, a token, a key or a password, and do not sign in anywhere.

## Commits and pushes

The repository is public. Commit and push only when the developer said so in the chat (handoff, section 7, rule 10). Commit by hand only on the branch `unity`. The branch `unity-report` changes only through `node tools/unity/run.mjs --push`. Never push to `main`. Never force a push. Never commit with `--no-verify`.

- **Stage and commit files by name:** `git add <files>`, then `git commit -m "<message>" -- <files>`. The names after `--` keep every other staged file out of the commit. Never use `git add -A`, `git add .` or `git commit -a`. The files that Unity made (the `.meta` files, `unity/ProjectSettings/` without the build list, the package files, the two settings files of the render pipeline) go into the repository only through `node tools/unity/run.mjs --push`. That command first checks them for private texts and for the ids of a cloud project.
- **Commit before the round whose report you push.** The report names the commit of the start of the round, and it names the files that the round reads and that differ from that commit: such a report tells of files that are in no commit. During a round the log may stay uncommitted: the round does not read it, and the report only counts it. While a round runs, change no file under `unity/` and none of the five files outside it that the round reads ([README.md](README.md), "What the report says"): each step takes the files as they are when it starts, and the report then says that files changed while the round ran.
- **The order of a push:**
  1. Commit the new entry of the log with your other changes. `git status --short` must then list only files that Unity made. From here to the end of item 5, change no file, also not the log: `--push` stops on each other changed file.
  2. `git push origin unity`, with the developer's yes. A no here or at item 4 ends the order: go back to the loop, and the section "State" keeps "not pushed".
  3. `git diff -- unity/Packages/manifest.json`. When it shows a change, Unity wrote the package list again: show the change to the developer with the report. Another package or another version needs their yes.
  4. The developer reads `unity/Report/report.md`, most of all its section "Log lines of the failed steps". The report becomes public, and the tool cannot know every private text of an editor log. Ask for that read each time: a yes to a push of code is not a yes to this.
  5. `node tools/unity/run.mjs --push`. The report is public when a line of its output starts with `Pushed the report` or with `The report is the same`. When it ends with the exit code 2, read what it printed. After the line `Nothing was committed to unity.`: commit by name a listed file that you wrote, push your commits with the developer's yes (item 2), and run `--push` again. For any other listed path, and for a line that starts with `error:`: commit nothing, drop nothing, and tell the developer the lines and the output of `git status`. After `--push`, write the section "State" of the log again and commit it with your next commit.
- **After a push that changes `unity/Assets/Rts/` or `dotnet/`,** the CI run `csharp-port` starts at the git host. Both of its jobs must pass. It is the only check of `Core/`, `Run/` and the declarations: the project compiles C# outside Unity only in CI ([port-conventions.md](port-conventions.md), section 9). Read the newest run of the branch: a later push of such files, also in the commit of `--push`, stops a run that is not done, and the newer run checks the same code. A run that was stopped this way is neither a pass nor a fail. Read the result with the command-line tool of the git host when that tool is on the machine and signed in. Else ask the developer to look. A failed CI run is a fault like any other: find the cause, fix it, push.
- **Another session can change this branch from another machine.** When a push says that the branch and `origin` differ, run `git pull --rebase --autostash`. When that reports a conflict, stop and tell the developer. The pull gives your commits new ids: when it moved commits that the last round tested, the report names a commit that `origin` will not have. Then run the round with every step again, and start the order of a push again at item 1.

## Stop and ask the developer

- A sign-in, a licence, terms to accept, a program to install, or a download that is not the packages of the round.
- A rule of the game that looks wrong, a new package, or another version of a package or of the editor.
- A fault that needs the eyes or the hands of a person: the look of a picture, the feel of the controls, a match by hand ([README.md](README.md), "How to play a match by hand").
- The same fault line in the report after three tries.
- A step that you cannot undo and that neither this file nor the handoff covers.

## When every step passes

1. Ask the developer to play a match by hand ([README.md](README.md), "How to play a match by hand") and to say what is wrong. Each answer is a new fault for the loop, or an item for the developer's list.
2. Write the result into the section "State" of the log, and into the row "Next step" of the table in section 0 of [../handoff.md](../handoff.md).
3. Then the developer chooses the next work ([../handoff.md](../handoff.md), section 9).

## At the end of each session

A session can end without a warning. So keep the section "State" of [round-log.md](round-log.md) up to date: write it before you start a change, after each round, and after `--push`. The one exception is the order of a push: between its items 1 and 5, change no file. A new session must be able to continue with this file and the log alone.
