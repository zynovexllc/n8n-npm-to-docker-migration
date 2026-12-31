# Run without Docker

**Not the acceptance run.** That one needs Docker and has its own report: [acceptance.md](acceptance.md).

| | |
|---|---|
| Date | 31 December 2026 (UTC), one complete run, started by hand |
| Real | n8n 2.50.21 from npm, Node 24.24.0, PostgreSQL 17.12, `demo.sh`, `migrate.sh`, the demo data, the tests, `capture.py` |
| Replaced | Docker. A small stand-in started the same programs as local processes. Paths and host names that exist only in containers were changed in a copy |
| Not covered | images, container users and rights, volumes, networks, health checks, `init.sql` as a whole, GitHub Actions |
| Old system | 5 workflows, 3 credentials, 105 executions (84 successes, 21 errors) |

| Test | Result |
|---|---|
| Official tools only: the fault is reproduced and caught | passed: all 105 executions there, 4 of 4 good calls answered with HTTP 500, 0 new executions stored, `duplicate key` in the log |
| Wrong encryption key | passed: refused, target left empty |
| Move killed half way | passed: exit code 137, old system unchanged |
| Repaired move | passed: nothing missing, all calls answered as expected, 3 of 3 logins accepted, 19 new executions stored |
| Restart | passed |
| Second move into the same database | passed: refused |
| Three deleted executions and one altered workflow | passed: noticed |
| Upgrade to 3.7.6 | **not run**: 3.7.6 is not published on npm |
| Way back from 3.7.6 to 2.50.21 | **not run**, for the same reason |
| Way back to npm and SQLite | passed |

The two tests that could not run here passed later on GitHub in containers, with fictional data (commit 4ee8c98, 31 December 2026).

## What it found

The first attempt failed. The demo gave n8n an ordinary PostgreSQL user, and n8n's importer stopped with
`permission denied to set parameter "session_replication_role"`. The lab had used an administrator, so it never showed there.
`demo/db/init.sql` now grants that one right, `migrate.sh` checks for it before it starts, and the
[checklist](../docs/checklist.md) names it. Without the right, `migrate.sh` was seen to refuse with exit code 1.

This run also made the first screenshots and recordings of this repository, without captions and partly with pop-ups of n8n in the
picture. A later run replaces them;
[docs/media](../docs/media/README.md) says which run made the ones that are there now.
