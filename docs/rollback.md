# The way back

Two ways, depending on how far you got. `bash demo.sh rollback` goes through both with the demo. Neither has been used on a real server.

**What is lost in both cases:** every execution, edit and new login since the backup. Mail sent or orders saved in the
meantime stay sent and saved. Write down what ran in between, so that nothing is done twice.

## When to go back

Decide this before the move, not during it. Reasonable limits:

- new executions do not appear in the list, or the log says `duplicate key`
- a saved login that worked before is refused, and the reason is not found within the agreed time
- a workflow, credential or execution is missing
- the agreed end of the pause has come and the checks are not finished

## A. During or after the move: back to npm and SQLite

The move only reads a copy, so the old system is still as it was.

1. Stop the new n8n, and keep it from starting by itself.
2. If the old `.n8n` folder has not been touched, go to step 4.
3. Otherwise put the backup back. Move the present folder aside instead of deleting it:

   ```bash
   mv ~/.n8n ~/.n8n.broken
   mkdir -m 700 ~/.n8n
   tar -C ~/.n8n -xpzf /srv/n8n-move/old-n8n.tar.gz
   ```

4. Start the old n8n, with the **same version** as before.
5. Point webhooks, domain and proxy back to the old server.
6. Check: number of workflows, credentials and executions; one run of a workflow; each login once; one webhook; one schedule.

## B. After the upgrade: back from 3.x to 2.x

A newer n8n changes the database when it starts. **Do not start 2.x on a database that 3.x has used.** Restore the backup
made before the upgrade. Replace the example names:

1. Stop n8n 3.x.
2. Replace the database with the backup:

   ```bash
   docker compose exec -T db psql -U postgres -c 'DROP DATABASE n8n' -c 'CREATE DATABASE n8n OWNER n8n'
   docker compose exec -T db pg_restore -U postgres --exit-on-error -d n8n < n8n-before-upgrade.dump
   ```

   The backup for this comes from `docker compose exec -T db pg_dump -U postgres -Fc n8n > n8n-before-upgrade.dump`.
3. Put back the `.n8n` folder of the container from the same moment, if you keep files there.
4. Set the image to the old version, start, and check as in A.

## Practise it

A backup that has never been restored is a hope. Restore it once on another machine before the real move, and note how long it takes.
