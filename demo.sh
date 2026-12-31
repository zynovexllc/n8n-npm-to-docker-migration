#!/usr/bin/env bash
# Moves a demo n8n from npm + SQLite to Docker + PostgreSQL, upgrades it and rolls it back. Needs only Docker.
#
#   bash demo.sh             everything from nothing, then the report; fails if a test fails
#   bash demo.sh STEP ...    single steps, in this order:
#     old        build and start the old n8n, fill it with made-up data, stop it, back it up
#     unfixed    move with the official tools only, and use the result
#     breakage   wrong key, a move killed half way
#     move       the repaired move, use it, restart it, damage a copy
#     upgrade    PostgreSQL backup, then 3.7.6
#     rollback   3.7.6 -> 2.50.21, then Docker -> the old npm system
#     report     judge the evidence in work/ and write reports/acceptance.*
#   bash demo.sh media       after all steps: screenshots and recordings of the n8n editor, into docs/media/
#   bash demo.sh down        remove containers, volumes and work/
set -euo pipefail
cd "$(dirname "$0")"
umask 022   # the containers read these files as other users

W=work
SCRIPT=/repo/migrate/migrate.sh
dc() { docker compose "$@"; }
say() { printf '\n== %s\n' "$*"; }
die() { echo "ERROR: $*" >&2; exit 1; }
sql() { dc exec -T db psql -v ON_ERROR_STOP=1 -qAt -U postgres "$@" </dev/null; }

# Evidence is written under a temporary name first, so a step that dies leaves no half file behind.
save() { local f="$W/$1"; shift; "$@" > "$f.part" </dev/null && mv "$f.part" "$f"; }

load_key() {
  [ -f "$W/old-n8n.tar" ] || die "run bash demo.sh old first"
  N8N_ENCRYPTION_KEY=$(dc run --rm -T --no-deps --entrypoint node old -p \
    'JSON.parse(fs.readFileSync("/home/node/.n8n/config", "utf8")).encryptionKey' </dev/null | tr -d '\r\n')
  [ -n "$N8N_ENCRYPTION_KEY" ] || die "no encryption key in the old config file"
  export N8N_ENCRYPTION_KEY
  dc up -d --wait db
}

snapshot() { # NAME SERVICE [run options]
  local name=$1 service=$2; shift 2
  save "$name.json" dc run --rm -T "$@" --entrypoint node "$service" /repo/tests/snapshot.mjs
}
start() { dc up -d --wait "$1" || { dc logs --tail 60 "$1" >&2; die "$1 did not start"; }; }
probe() { save "$1.probe.json" dc exec -T "$2" node /repo/tests/probe.mjs "$1"; }
empty_target() { sql -c 'DROP DATABASE IF EXISTS n8n WITH (FORCE)' -c 'CREATE DATABASE n8n OWNER n8n'; }

# Runs a migration that is supposed to fail and keeps its exit code and output.
expect_refusal() { # NAME [run options]
  local name=$1 code=0; shift
  dc run --rm -T "$@" migrate "$SCRIPT" > "$W/$name.log" 2>&1 </dev/null || code=$?
  echo "$code" > "$W/$name.exit"
  tail -n 2 "$W/$name.log"
}

step_old() {
  say "old: n8n 2.50.21 from npm, SQLite"
  dc down -v --remove-orphans
  rm -rf "$W" && mkdir "$W"
  date -u +%FT%TZ > "$W/started"
  dc build old
  start old
  dc exec -T old sh /repo/demo/seed.sh </dev/null
  dc restart old   # n8n picks up imported workflows when it starts
  start old
  dc exec -T old node /repo/demo/history.mjs </dev/null
  dc stop old
  dc run --rm -T --no-deps --user root --entrypoint tar old -C /home/node/.n8n -cf - . > "$W/old-n8n.tar" </dev/null
  tar -tf "$W/old-n8n.tar" ./database.sqlite ./config >/dev/null || die "the backup lacks the database or the key"
  snapshot baseline old
}

step_unfixed() {
  say "unfixed: official export and import, nothing else"
  load_key
  dc run --rm -T -e DB_POSTGRESDB_DATABASE=n8n_unfixed migrate /repo/tests/unfixed-migrate.sh </dev/null > "$W/unfixed.log" 2>&1 \
    || { tail -n 40 "$W/unfixed.log" >&2; die "the official tools failed; expected them to report success"; }
  snapshot unfixed.snapshot unfixed
  start unfixed
  probe unfixed unfixed
  dc logs --no-log-prefix unfixed > "$W/unfixed.server.log" 2>&1
  dc stop unfixed
}

step_breakage() {
  say "breakage: wrong key"
  load_key
  empty_target
  expect_refusal wrong-key -e N8N_ENCRYPTION_KEY=not-the-right-key
  sql -d n8n -c "SELECT count(*) FROM pg_tables WHERE schemaname = 'public'" > "$W/wrong-key.tables"

  say "breakage: killed while importing"
  local name=n8n-move-demo-interrupted pid code
  for _ in 1 2 3; do
    empty_target
    docker rm -f "$name" >/dev/null 2>&1 || true
    code=0
    echo no > "$W/interrupted.killed"
    dc run --rm -T --name "$name" migrate "$SCRIPT" > "$W/interrupted.log" 2>&1 </dev/null &
    pid=$!
    while kill -0 "$pid" 2>/dev/null; do
      # n8n's importer prints this line for every table. Killing any earlier would not interrupt an import.
      if grep -qaE 'Importing [a-z_]+ entities\.\.\.' "$W/interrupted.log"; then
        if docker kill "$name" >/dev/null; then echo yes > "$W/interrupted.killed"; else echo "the kill failed" >&2; fi
        break
      fi
      sleep 0.05
    done
    wait "$pid" || code=$?
    # The demo import is short. A kill that came after it proves nothing, so that attempt is repeated.
    grep -qaF '[4/4]' "$W/interrupted.log" || break
  done
  echo "$code" > "$W/interrupted.exit"
  echo "exit code $code, killed: $(cat "$W/interrupted.killed")"
  snapshot interrupted.old old
  empty_target
}

step_move() {
  say "move: the repaired script, same version"
  load_key
  dc stop new upgraded
  empty_target
  dc run --rm -T migrate "$SCRIPT" </dev/null > "$W/move.log" 2>&1 || { tail -n 40 "$W/move.log" >&2; die "the move failed"; }
  sed -n '/^\[4\/4\]/,$p' "$W/move.log"
  snapshot move.snapshot new
  sql -c 'DROP DATABASE IF EXISTS n8n_damaged' -c 'CREATE DATABASE n8n_damaged TEMPLATE n8n OWNER n8n'
  sql -d n8n_damaged -c 'DELETE FROM execution_entity WHERE id IN (SELECT id FROM execution_entity ORDER BY id LIMIT 3)' \
    -c "UPDATE workflow_entity SET name = name || ' (altered)' WHERE id = 'demoReport000001'"
  snapshot damage.snapshot new -e DB_POSTGRESDB_DATABASE=n8n_damaged
  sql -c 'DROP DATABASE n8n_damaged'
  start new
  probe move new
  dc restart new
  start new
  probe restart new
  dc stop new
  say "move: a second time into the same database"
  expect_refusal not-empty
}

step_upgrade() {
  say "upgrade: backup, then 3.7.6"
  load_key
  dc stop new
  snapshot before-upgrade new
  save n8n-before-upgrade.dump dc exec -T db pg_dump -U postgres -Fc n8n
  start upgraded
  dc stop upgraded
  # The schedule has already added executions here; the comparison allows for that.
  snapshot upgrade.snapshot upgraded
  start upgraded
  probe upgrade upgraded
  dc stop upgraded
}

step_rollback() {
  say "rollback: 3.7.6 to 2.50.21 with the PostgreSQL backup"
  load_key
  [ -f "$W/n8n-before-upgrade.dump" ] || die "run bash demo.sh upgrade first"
  dc stop upgraded
  empty_target
  dc exec -T db pg_restore -U postgres --exit-on-error -d n8n < "$W/n8n-before-upgrade.dump"
  snapshot downgrade.snapshot new
  start new
  probe downgrade new
  dc stop new

  say "rollback: Docker to the old npm and SQLite system"
  dc run --rm -T --no-deps --user root --entrypoint sh old -c \
    'find /home/node/.n8n -mindepth 1 -delete && tar -C /home/node/.n8n -xpf -' < "$W/old-n8n.tar"
  snapshot rollback.snapshot old
  start old
  probe rollback old
  dc stop old
}

step_report() {
  say "report"
  local code=0 image
  image=$(sed -n 's/^x-n8n-2: &n8n-2 //p' compose.yml)
  report() { docker run --rm -v "$PWD:/repo:ro" -e GIT_COMMIT="${GIT_COMMIT:-}" --entrypoint node "$image" /repo/tests/report.mjs "$@"; }
  report --markdown > "$W/acceptance.md"
  report > "$W/acceptance.json" || code=$?
  mv "$W/acceptance.md" "$W/acceptance.json" reports/
  cat reports/acceptance.md
  return "$code"
}

step_media() {
  say "media: the n8n editor after both moves"
  load_key
  [ -f "$W/rollback.probe.json" ] || die "run bash demo.sh first"
  local service image=n8n-move-demo-capture
  docker build -q -t "$image" capture
  for service in unfixed new; do
    start "$service"
    docker run --rm --shm-size 1g --network "container:$(dc ps -q "$service")" --user "$(id -u):$(id -g)" -e HOME=/tmp \
      -e GIT_COMMIT="${GIT_COMMIT:-}" \
      -v "$PWD/docs/media:/out" -v "$PWD/$W/baseline.json:/baseline.json:ro" "$image" python -u /app/capture.py "$service"
    dc stop "$service"
  done
}

if [ "$#" -eq 0 ]; then set -- old unfixed breakage move upgrade rollback report; fi
for step in "$@"; do
  case "$step" in
    old|unfixed|breakage|move|upgrade|rollback|report|media) "step_$step" ;;
    down) dc down -v --remove-orphans; rm -rf "$W" ;;
    *) die "unknown step: $step (see the top of this file)" ;;
  esac
done
