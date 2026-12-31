# Moving n8n from npm to Docker, and the fault that a complete copy hides

[n8n 3 no longer supports installation with npm](https://docs.n8n.io/changelog/v30-breaking-changes), so an n8n that runs from npm with SQLite has to move to Docker
before it can be upgraded. n8n's own export and import copy everything: every workflow, every login, every
past execution. In our runs the moved n8n then **could not save a single new execution**, so its workflows
did not run, although the import had reported success and nothing was missing. This repository reproduces that
fault, repairs it, and tests the move, the upgrade and the way back.

> Independent demo with fictional data. Not a client project.

## Evidence

| What was run | Result |
|---|---|
| Automated suite, this repository | [10 of 10 tests passed](reports/acceptance.md). n8n 2.50.21 to 3.7.6, 2026-12-31 |
| GitHub Actions, containers, fictional data: upgrade to 3.7.6 | 6 new executions stored after the upgrade: 5 from calls, 1 from the schedule. Commit 4ee8c98, 31 December 2026 |
| The same run: way back from 3.7.6 to 2.50.21 | passed. All 10 tests of that run passed |
| By hand, without Docker | [8 of 10 tests passed. The upgrade and the way back from it could not run there; they passed in the containers on GitHub](reports/native-run.md) |
| Lab, official tools only | [5 workflows, 3 credentials, 114 executions: all there. New executions stored: 0. Good calls answered: 0 of 4](reports/lab-runs.md#1-official-tools-only) |
| Lab, repaired move | [5 workflows, 3 credentials, 113 executions: all there. New executions stored: 19. All 3 logins accepted](reports/lab-runs.md#2-repaired-move) |
| Lab, upgrade to 3.7.6 | [the same 5, 3 and 113 unchanged; workflows run, all 3 logins accepted](reports/lab-runs.md#3-upgrade-to-376) |
| Lab, way back to npm and SQLite | [the same 5, 3 and 113 restored from the backup; the old system works](reports/lab-runs.md#4-way-back) |
| Lab, move interrupted on purpose | [reported as failed, never as finished; the old system came back with all 5, 3 and 114. This run used the lab's own script](reports/lab-runs.md#5-interrupted-on-purpose) |

The kinds of evidence are separate on purpose. The automated suite is what you can repeat. The lab runs were
started by hand, each scenario once, on a separate test bench with its own demo workflows. They used the two migration
scripts of this repository as they were then, except for the interrupted run; [what changed since](reports/lab-runs.md).

## What goes wrong

PostgreSQL gives every new execution the next free number from a counter. The import writes the old executions
with their old numbers, 1 to 113, but leaves that counter at 1. The next execution is given a number that is
already taken, PostgreSQL refuses it, and n8n cannot start the workflow:

```
duplicate key value violates unique constraint "pk_e3e63bbf986767844bbe1166d4e"
```

[migrate/migrate.sh](migrate/migrate.sh) uses the same official tools and then moves every counter that is behind
past the highest imported number. It also refuses to start with the wrong encryption key or into a database that
already holds data, and it checks first that the database user has the one extra right n8n's importer needs.

A count before and after cannot find this fault. Only using the new system does.

```mermaid
flowchart LR
    subgraph OLD [Old server]
        A[n8n 2.50.21<br/>from npm] --- B[(SQLite)]
    end
    subgraph NEW [Docker]
        C[n8n 2.50.21] --- D[(PostgreSQL 17)]
        E[n8n 3.7.6] --- D
    end
    B -->|"1. stop, back up"| T[/backup/]
    B -->|"2. export, import,<br/>move the counters"| D
    C -->|"3. use it, then<br/>back up and upgrade"| E
    E -.->|"way back:<br/>PostgreSQL backup"| C
    T -.->|way back| B
```

## Run it

You need Docker with Compose v2 and Bash. No accounts, no keys, no `.env` file.

**Keep 30 GB of disk free** where Docker stores its data. That is a cautious estimate, not a measurement. The published images
are about 2.2 GB to download and take more once unpacked; the old n8n, installed with npm, comes on top. An earlier version, which
kept npm's download cache in the image, used about 10 GB for the old n8n alone and filled a GitHub runner with about 13 GB free.

```bash
bash demo.sh
```

From nothing, that installs the old n8n with npm, fills it with 5 workflows, 3 credentials and more than 100
executions, moves it without the repair, breaks the move twice on purpose, moves it properly, upgrades it, goes all the
way back, and writes `reports/acceptance.md` and `reports/acceptance.json`. It ends with an error if a test fails.

Single steps, in this order: `bash demo.sh old`, `unfixed`, `breakage`, `move`, `upgrade`, `rollback`, `report`.
Afterwards, `bash demo.sh media` takes screenshots and captioned recordings (WebM and GIF) of the n8n editor. Clean up with `bash demo.sh down`.
That removes containers, volumes and `work/`, but not the images or Docker's build cache. The demo never clears that cache, because
other projects on your computer share it.

<!-- media:start -->
![Result of every test in the last committed run](docs/media/result.svg)

![Official tools only: the old data is there, but a new request is answered with an error and not saved](docs/media/recording-unfixed.gif)

[Full recording, official tools only (WebM)](docs/media/recording-unfixed.webm)

![Repaired move: the same request succeeds and is saved](docs/media/recording-new.gif)

[Full recording, repaired move (WebM)](docs/media/recording-new.webm)

![n8n after the official tools only: the call is not in the list](docs/media/executions-unfixed.png)

![n8n after the repaired move: the call is in the list](docs/media/executions-new.png)

Where they come from:

- `recording-unfixed.gif`, `recording-unfixed.webm`, `recording-new.gif`, `recording-new.webm`, `executions-unfixed.png`, `executions-new.png`: made on 2026-12-31 in containers by `bash demo.sh media`, commit f4c084a6afc0cb261a271027bfc99b26c36e270e
<!-- media:end -->

## How the tests work

- **One set of rules for every system.** [tests/judge.mjs](tests/judge.mjs) asks the same of the faulty move, the
  repaired one, the upgrade and both ways back: is every workflow, credential and execution there and unchanged, are
  new calls answered, is every login accepted, are new executions stored?
- **The faulty move must be caught.** That test passes only if four signs are all there: the data is complete, every good call is answered
  with HTTP 500, not one new execution is stored, and n8n's log names the taken id of `execution_entity`. A schedule that is
  late is not enough. If the fault stops appearing, for example because n8n repairs its importer, the suite fails and says so.
- **The interrupted move must really be interrupted.** `demo.sh` waits until n8n prints that it is importing a table, then
  kills it. A move that fails by itself, a kill that fails, or one that comes too early or too late does not pass.
- **Logins are used, not just counted.** The database login has to save an order in PostgreSQL. The other two have to be
  accepted by [demo/partner.mjs](demo/partner.mjs), a small stand-in that answers 401 to anything else. It checks a fixed
  header and a fixed password. Real services with OAuth, expiring tokens or address filters behave differently.
- **Ten tests:** the faulty move, a wrong key, a move killed half way, the repaired move, a restart, a second move into the same
  database, a deliberately damaged copy, the upgrade, and two ways back.
- **A step that did not run is reported as "not run"**, never as passed.
- **Captions are checked too.** A caption in the recordings is added only after n8n has confirmed what it says, and the capture
  fails if one of n8n's own pop-ups is still open, or anything covers the list, the status or a workflow node:
  [docs/media/README.md](docs/media/README.md).

GitHub Actions runs all of it from an empty machine on every push ([.github/workflows/test.yml](.github/workflows/test.yml)).

## Moving a real n8n

Read these first; they are written for a real server, but **have not been used on one**:

- [docs/checklist.md](docs/checklist.md): what to check before the move, and the move itself
- [docs/rollback.md](docs/rollback.md): when to go back, how, and what is lost

## Honest limits

What it does not do:

- **It needs a pause.** The old n8n is stopped during the move. Calls that arrive meanwhile are not collected.
- **It copies the database, not the files beside it.** Files that n8n keeps on disk and your own files on the server
  are a separate step in the checklist.
- **Going back loses what happened since.** Executions and edits made after the move are not carried back.
- **It is tied to a version.** The scripts were run with n8n 2.50.21 on both sides and PostgreSQL 17.12. Test
  any other version on a copy first.

What has not been tested:

- large amounts of data; the demo has a little over 100 executions
- community nodes
- queue mode and several n8n workers
- executions with attachments or other binary data
- a client's real server
- signing in to the n8n editor with the old user accounts, and running 3.x for longer than a few minutes

## Layout

| Path | Content |
|---|---|
| `demo.sh`, `compose.yml` | all steps; all containers, pinned by version and digest |
| `migrate/migrate.sh` | the repaired move |
| `demo/` | the old npm system, its made-up workflows and credentials, the stand-in services |
| `tests/` | reading, using and judging a system; the report writer; `unfixed-migrate.sh`, the faulty move |
| `capture/` | screenshots and captioned recordings of the n8n editor |
| `docs/` | checklist, way back, pictures |
| `reports/` | generated acceptance report; separate reports of the lab runs and the run without Docker |
| `scripts/` | repository checks; fills the generated parts of this README; draws the picture |

## License

MIT, see [LICENSE](LICENSE).
