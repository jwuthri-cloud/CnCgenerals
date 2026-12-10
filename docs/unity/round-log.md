# Log of the test rounds on the machine with Unity

An agent session on the machine with Unity writes this file ([agent-start.md](agent-start.md)). A session on another machine reads it before any work on the branch `unity`.

The repository is public. Write no name of a person, no path outside the project, and no name or setting of the machine ([../handoff.md](../handoff.md), section 7, rule 11). Copy lines from the report of a round, not from a raw editor log: the report replaces private texts, a raw log does not. The report already gives the editor version and the system family.

## State

Write this section again before you start a change, after each round, and after `--push`. Between the commit of the log and `--push`, change no file: `--push` stops on a changed log ([agent-start.md](agent-start.md), "The order of a push"). Keep each line short. Do not write here that the developer allowed a push: each push needs a new yes.

- Rounds so far: none.
- Report of the last round: no round yet. (Later: "pushed to `unity-report`" or "not pushed".)
- Fixed: nothing yet.
- Open fault: no line of the Unity code has run in Unity. Tries so far: 0. (Later: the line of the report that shows the fault, the number of tries, and their rounds.)
- Work in progress: none. (Later: the files that are changed and not committed, and what the change is for.)
- Next: the checks and the first round of [agent-start.md](agent-start.md).

## Rounds

The newest entry is last. Write an entry for each round, as soon as you have read its report. For a round that shows nothing new, one line is enough: its number, the date, the command and the result. The form of an entry:

```markdown
### Round <number>, <date and time in UTC>

- Commit: <short id>. Changes that were not committed: <none, or the files>
- Command: <the command, with its --steps when it had one>
- Result: <pass or fail>. Steps: <the result of each step that ran>
- Fault: <the line of the report that shows it>
- Cause: <what it is>. Measured: <what you saw>. Inferred: <what you only conclude>
- Fix: <what changed, and in which files; the commit when there is one>
- Open risks: <the entries of open-risks.md that this round settled, or none>
- Next: <the next step>
```
