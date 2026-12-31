# Acceptance report

Written by `tests/report.mjs` from measured evidence. Do not edit. Fictional data, run in containers; not a client system.

**10 of 10 tests passed.** Started 2026-12-31T13:41:29Z, commit f4c084a6afc0cb261a271027bfc99b26c36e270e.

Old system: n8n 2.50.21 from npm, SQLite, with 5 workflows, 3 credentials and 108 executions (87 success, 21 error).

| Test | Result | Detail |
|---|---|---|
| Official tools only: the fault is reproduced and caught | **passed** | nothing is missing, no good call works, no new execution is stored |
| Wrong encryption key: refused, target left empty | **passed** | exit code 1; said "N8N_ENCRYPTION_KEY is not the key in the old config file" |
| Move killed half way: reported as failed, old system untouched | **passed** | exit code 137; killed while importing, old system unchanged |
| Repaired move, same version | **passed** | every rule kept |
| Still works after a restart | **passed** | every rule kept |
| Second move into the same database: refused | **passed** | exit code 1; said "the target database is not empty" |
| Three deleted executions and one altered workflow are noticed | **passed** | 3 executions missing, 1 workflow changed |
| Upgrade to 3.7.6 | **passed** | every rule kept |
| Way back from 3.7.6 to 2.50.21 with the PostgreSQL backup | **passed** | every rule kept |
| Way back to the old npm and SQLite system with its backup | **passed** | every rule kept |

## Official tools only: the fault is reproduced and caught

| Rule | Kept | Measured |
|---|---|---|
| All workflows are there, unchanged | yes | 5 before, 5 after; 0 missing, 0 changed |
| All credentials are there, unchanged | yes | 3 before, 3 after; 0 missing, 0 changed |
| All executions are there, unchanged | yes | 108 before, 108 after; 0 missing, 0 changed |
| New calls are answered correctly | **no** | 1 of 5 calls (500, 500, 500, 500, 500) |
| Every saved login is accepted by its service | **no** | 0 of 3 |
| New executions are stored | **no** | 0 from 5 calls, 0 from the schedule |

This test passes only if every sign of the fault was seen:

| Sign | Seen | Measured |
|---|---|---|
| The copy looks complete: nothing missing, nothing changed | yes | 3 of 3 kinds of data |
| Every good call is answered with HTTP 500 | yes | 4 of 4 |
| Not one new execution is stored | yes | 0 from calls, 0 from the schedule |
| n8n reports an execution id that is already taken | yes | 10 times "duplicate key", pk_e3e63bbf986767844bbe1166d4e |

## Repaired move, same version

| Rule | Kept | Measured |
|---|---|---|
| All workflows are there, unchanged | yes | 5 before, 5 after; 0 missing, 0 changed |
| All credentials are there, unchanged | yes | 3 before, 3 after; 0 missing, 0 changed |
| All executions are there, unchanged | yes | 108 before, 108 after; 0 missing, 0 changed |
| New calls are answered correctly | yes | 5 of 5 calls (200, 200, 200, 200, 500) |
| Every saved login is accepted by its service | yes | 3 of 3 |
| New executions are stored | yes | 5 from 5 calls, 3 from the schedule |

Id counters that the script had to move:

- execution_entity: next id was 1, highest imported id is 108; moved
- instance_version_history: next id was 1, highest imported id is 1; moved
- workflow_statistics: next id was 1, highest imported id is 12; moved

## Still works after a restart

| Rule | Kept | Measured |
|---|---|---|
| All workflows are there, unchanged | yes | 5 before, 5 after; 0 missing, 0 changed |
| All credentials are there, unchanged | yes | 3 before, 3 after; 0 missing, 0 changed |
| All executions are there, unchanged | yes | 108 before, 108 after; 0 missing, 0 changed |
| New calls are answered correctly | yes | 5 of 5 calls (200, 200, 200, 200, 500) |
| Every saved login is accepted by its service | yes | 3 of 3 |
| New executions are stored | yes | 5 from 5 calls, 2 from the schedule |

## Upgrade to 3.7.6

| Rule | Kept | Measured |
|---|---|---|
| All workflows are there, unchanged | yes | 5 before, 5 after; 0 missing, 0 changed |
| All credentials are there, unchanged | yes | 3 before, 3 after; 0 missing, 0 changed |
| All executions are there, unchanged | yes | 125 before, 125 after; 0 missing, 0 changed |
| New calls are answered correctly | yes | 5 of 5 calls (200, 200, 200, 200, 500) |
| Every saved login is accepted by its service | yes | 3 of 3 |
| New executions are stored | yes | 5 from 5 calls, 12 from the schedule |

## Way back from 3.7.6 to 2.50.21 with the PostgreSQL backup

| Rule | Kept | Measured |
|---|---|---|
| All workflows are there, unchanged | yes | 5 before, 5 after; 0 missing, 0 changed |
| All credentials are there, unchanged | yes | 3 before, 3 after; 0 missing, 0 changed |
| All executions are there, unchanged | yes | 125 before, 125 after; 0 missing, 0 changed |
| New calls are answered correctly | yes | 5 of 5 calls (200, 200, 200, 200, 500) |
| Every saved login is accepted by its service | yes | 3 of 3 |
| New executions are stored | yes | 5 from 5 calls, 2 from the schedule |

## Way back to the old npm and SQLite system with its backup

| Rule | Kept | Measured |
|---|---|---|
| All workflows are there, unchanged | yes | 5 before, 5 after; 0 missing, 0 changed |
| All credentials are there, unchanged | yes | 3 before, 3 after; 0 missing, 0 changed |
| All executions are there, unchanged | yes | 108 before, 108 after; 0 missing, 0 changed |
| New calls are answered correctly | yes | 5 of 5 calls (200, 200, 200, 200, 500) |
| Every saved login is accepted by its service | yes | 3 of 3 |
| New executions are stored | yes | 5 from 5 calls, 2 from the schedule |
