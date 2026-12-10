# An original 3D real-time strategy game

Skirmish: one person against a computer player. The game logic is deterministic: the same seed and the same commands give the same match. The repository has two builds of that logic.

| Build | Where | Start with |
|---|---|---|
| Browser (TypeScript, Babylon.js). The Unity build is checked against it | The branches `main` and `unity` | [docs/handoff.md, section 3](docs/handoff.md#3-set-up-on-a-new-machine) |
| Unity 6.3 LTS (C#). Its test rounds run on a machine with Unity: `docs/unity/round-log.md` on that branch gives the state | Only the branch `unity`: the project in `unity/`, with its tools and documents | [docs/unity/README.md on that branch](../unity/docs/unity/README.md) |

## The Unity build

Read `docs/unity/README.md` on the branch `unity` first. It has every step, from the clone on: what to install, the first test round (one command that opens the project in Unity, runs the tests and writes a report), and how to play a match.

- On GitHub, [this link opens that page](../unity/docs/unity/README.md).
- In a clone that you have, the page is not on the branch `main`. This command brings it:

```bash
git switch unity
```
