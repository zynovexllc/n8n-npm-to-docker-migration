# Checklist: n8n from npm and SQLite to Docker and PostgreSQL

For a real server. The scripts were tested with made-up data only, and this list has not yet been used on a real server, so
**do the whole move on a copy first**.

The order matters: same version first, upgrade later. If something breaks, you then know which of the two did it.

## 1. Find out what is there

- [ ] n8n version: `n8n --version`. Docker must start with exactly this version. The scripts were tested with 2.50.21.
- [ ] Database: SQLite, the file `database.sqlite` in the `.n8n` folder. If it is already PostgreSQL, you do not need this move.
- [ ] Encryption key: in `.n8n/config`, or in `N8N_ENCRYPTION_KEY`. **Without it every saved login is worthless.** Store
      it in a password manager, not only on the server.
- [ ] All `N8N_*`, `DB_*`, `WEBHOOK_URL` and time zone settings of the old service. The new one needs the same.
- [ ] Number of workflows, credentials and executions, and which workflows are active.
- [ ] Size of `database.sqlite`, and free disk space for a backup, an export and the new database. Large databases have not
      been tested; time the move on a copy.
- [ ] Files: does any execution hold attachments (`.n8n/binaryData` or `.n8n/storage`)? Do workflows read files or run programs on the server? These are
      not in the database. A container sees neither unless you mount or install it.
- [ ] Community nodes: list them with their versions. They have to be installed again. Not tested.
- [ ] Several workers or queue mode: stop here. Not tested.
- [ ] Anything that calls n8n, or that n8n reaches by `localhost`. Inside a container `localhost` is the container.

## 2. Look ahead to version 3

- [ ] In the 2.x editor open **Settings > Migration Report** and deal with what it lists, before the upgrade.
- [ ] Read [n8n's list of breaking changes](https://docs.n8n.io/changelog/v30-breaking-changes). Among them:
      removed nodes such as Function, Function Item, Item Lists, Cron and Interval; a signing secret for the Slack trigger;
      unverified community nodes switched off by default; a shorter time limit for Code nodes; a renamed folder for binary files.
- [ ] PostgreSQL version: 17 was tested here. Compare with
      [the versions n8n supports](https://docs.n8n.io/deploy/host-n8n/configure-n8n/choose-n8ns-database).

## 3. Agree before you touch anything

- [ ] A time for the pause, and who is told. Calls that arrive while n8n is stopped are lost unless the sender repeats them.
- [ ] Who decides to go back, and by when. See [rollback.md](rollback.md).
- [ ] One harmless test per important workflow, with the expected result.

## 4. Move

Replace the example names, versions and passwords. `/srv/n8n-move` is any empty working folder.

- [ ] Stop the old n8n **and keep it from starting by itself**. Two running copies would run every schedule twice.
- [ ] Back up the whole folder, then copy the backup to another machine and open it there:

  ```bash
  tar -C ~/.n8n -czf /srv/n8n-move/old-n8n.tar.gz .
  tar -tzf /srv/n8n-move/old-n8n.tar.gz | grep -E '^\./(config|database.sqlite)$'
  ```

- [ ] Unpack that backup into `/srv/n8n-move/source` and work only with this copy. The container runs as user 1000, which
      must be able to read it, and to write to an empty `/srv/n8n-move/work`.
- [ ] Start PostgreSQL with an **empty** database for n8n.
- [ ] Give the n8n database user the one right that n8n's importer needs. Without it the import stops with
      `permission denied to set parameter "session_replication_role"`. As administrator, PostgreSQL 15 or newer:
      `GRANT SET ON PARAMETER session_replication_role TO n8n;`. Older versions need a superuser for the move. A hosted
      PostgreSQL may not allow either; find out before the day of the move. Not tested on one.
- [ ] Put the key and the `DB_*` settings into a file that only you can read, `/srv/n8n-move/n8n.env`, and run the move:

  ```bash
  docker run --rm --network YOUR_NETWORK --env-file /srv/n8n-move/n8n.env \
    -e SOURCE_DIR=/source -e WORK=/work \
    -v /srv/n8n-move/source:/source:ro -v /srv/n8n-move/work:/work -v "$PWD/migrate:/migrate:ro" \
    --entrypoint sh n8nio/n8n:YOUR_OLD_VERSION /migrate/migrate.sh
  ```

- [ ] The last line must be `migration finished` and the exit code 0. Anything else: empty the target database, find the reason, start again.
- [ ] Take the right away again: `REVOKE SET ON PARAMETER session_replication_role FROM n8n;`
- [ ] Delete `/srv/n8n-move/work`. It holds a readable copy of your data.

## 5. Check the new system before anyone relies on it

- [ ] The three numbers from part 1 are the same, counted before the new n8n starts.
- [ ] Start the new n8n. **Run a workflow and find the new execution in the list.** This is the check that finds the fault.
- [ ] Use every saved login once. A login that can be decrypted is not yet a login that works.
- [ ] Send one real webhook call and wait for one scheduled run.
- [ ] Restart the container and do it once more.
- [ ] Search the log for `duplicate key`.

## 6. Upgrade, another day

- [ ] Let the moved system work for some days first.
- [ ] Back up PostgreSQL **and** the new `.n8n` folder.
- [ ] Change the image version, start, and repeat part 5.
- [ ] Keep the old server and its backup until the agreed date.
