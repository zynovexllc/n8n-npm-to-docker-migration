# Lab runs

Written by hand from the recorded results. This is not the automated suite of this repository; that one reports in
[acceptance.md](acceptance.md).

| | |
|---|---|
| Date | 31 December 2026 (UTC) |
| Old system | n8n 2.50.21 installed with npm, SQLite |
| New system | the official n8n 2.50.21 image, then 3.7.6; PostgreSQL 17.12 |
| Data | made up: 5 workflows, 3 credentials, 113 or 114 past executions, 21 of them failures. The number differs because a schedule runs every 5 seconds while the old system is being filled |
| Started by | **hand**, on a separate test bench with its own demo workflows and its own checks |
| How often | The repaired move ran twice, in scenarios 2 and 3. Otherwise each of the four scenarios (sections 1, 2, 3 and 5) **once**. The way back was practised at the end of all four |
| Scripts | scenarios 1 to 3: [tests/unfixed-migrate.sh](../tests/unfixed-migrate.sh) and [migrate/migrate.sh](../migrate/migrate.sh) as they were on that day. Changed since: `cp -R` instead of `cp -r` in both, and `migrate.sh` now checks the rights of the database user before it starts. On the test bench that user was an administrator, so the missing right did not show there. The interrupted one: see section 5 |

## Summary

| | Before | 1. Official tools only | 2. Repaired | 3. Repaired, then 3.7.6 | 5. Interrupted |
|---|---|---|---|---|---|
| Workflows | 5 | 5 | 5 | 5 | not checked |
| Credentials | 3 | 3 | 3 | 3 | not checked |
| Executions, before and after | | 114 and 114 | 113 and 113 | 113 and 113 | 114, not checked |
| Missing or changed | | 0 | 0 | 0 | not checked |
| Credentials accepted by their service | 3 | **0** | 3 | 3 | not checked |
| Good webhook calls answered | 4 of 4 | **0 of 4** | 4 of 4 | 4 of 4 | not checked |
| New executions stored | | **0** | 19 | 19 after the move; see below | not checked |
| Verdict of the test bench | | **failed**: 15 of 65 checks | passed: 65 of 65 | passed: 82 of 82 | **failed**, as intended |

"Accepted" means that a workflow used the credential and the service let it in: a PostgreSQL user, an API key in a header,
and a user name with password. The services were stand-ins inside the test bench, not real providers.

## 1. Official tools only

- The export and import ended without an error. All 5 workflows, 3 credentials and 114 executions were there, with the same content,
  and all 3 credentials could be decrypted.
- Then the moved n8n was used. The 3 workflows started by command failed, the 4 good webhook calls were answered
  with HTTP 500, the 5-second schedule produced nothing in 12 seconds, and **no new execution was stored**.
- The credentials were not refused; no workflow got far enough to use them.
- The recorded error was `duplicate key value violates unique constraint "pk_e3e63bbf986767844bbe1166d4e"`.
- A restart changed nothing.

## 2. Repaired move

- The script found 32 id counters and moved 3 that were behind:

  ```
  execution_entity: next id was 1, highest imported id is 113; moved
  instance_version_history: next id was 1, highest imported id is 1; moved
  workflow_statistics: next id was 1, highest imported id is 110; moved
  ```

- Workflows ran, 4 good calls were answered, 1 bad call was refused as it should be, all 3 credentials were accepted, and
  19 new executions were stored. The same uses worked again after a restart.
- The move itself took 11.5 seconds. That says nothing about larger databases.

## 3. Upgrade to 3.7.6

- Same repaired move, then n8n 3.7.6 on the same PostgreSQL database.
- All 5 workflows, 3 credentials and 113 old executions were unchanged. Workflows, webhook and schedule ran and all 3 credentials were
  accepted.
- The 19 stored executions were counted before the upgrade. Afterwards the bench did not count them separately.
- Counted later, in another run: the automated suite of this repository, on GitHub in containers with fictional data (commit 4ee8c98,
  31 December 2026), stored 6 new executions after the upgrade, 5 from calls and 1 from the schedule.

## 4. Way back

- At the end of every run the new system was removed, the data of the old one **deleted**, and the old one restored from its backup.
- Each time all workflows, credentials and executions were back and unchanged, the workflows ran and all 3 credentials were accepted.
- In scenario 2 the old n8n was up 6.4 seconds after the restore; with all checks it took 36.6 seconds.
- **Not run in the lab:** going back from 3.7.6 to 2.50.21 with a PostgreSQL backup. The automated suite of this repository contains
  that test. It passed on GitHub in containers with fictional data (commit 4ee8c98, 31 December 2026).

## 5. Interrupted on purpose

- The move was killed during the import. It ended with exit code 137, was reported as failed, and never printed `migration finished`.
- The checks of the new system were recorded as not run, not as passed.
- The old system was restored from its backup: 5 workflows, 3 credentials, 114 executions, and it worked.
- **This run used the test bench's own script, not `migrate/migrate.sh`.** The bench did not accept the interruption together with
  the script from this repository. Both use the same official export and import and then move the counters. The automated suite
  interrupts `migrate/migrate.sh` itself.

## Runs that are not counted

- One start of scenario 1 ended after two seconds because the script had the wrong file name. No migration took place.

## Not tested

Large amounts of data, community nodes, queue mode, executions with attachments, a client's real server, signing in to the
editor with an old user account, real outside services, and use of 3.7.6 for longer than a few minutes.
