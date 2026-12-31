#!/bin/sh
# Moves a stopped n8n (npm, SQLite) into an EMPTY PostgreSQL database. Same n8n version on both sides.
# Runs inside the official n8n image of that version.
#   SOURCE_DIR   the old .n8n folder or a copy of it, mounted read-only
#   WORK         an empty folder for the temporary export; delete it afterwards, it holds your data
#   N8N_ENCRYPTION_KEY, DB_TYPE=postgresdb, DB_POSTGRESDB_*   as for the new n8n
set -eu
fail() { echo "ERROR: $1" >&2; exit 1; }

for v in SOURCE_DIR WORK N8N_ENCRYPTION_KEY DB_POSTGRESDB_HOST DB_POSTGRESDB_DATABASE DB_POSTGRESDB_USER DB_POSTGRESDB_PASSWORD; do
  eval "[ -n \"\${$v:-}\" ]" || fail "$v is not set"
done
[ "${DB_TYPE:-}" = postgresdb ] || fail "DB_TYPE must be postgresdb"
[ -r "$SOURCE_DIR/database.sqlite" ] || fail "no readable database.sqlite in SOURCE_DIR"
[ -z "$(ls -A "$WORK")" ] || fail "WORK is not empty"

database() {
  node - "$1" <<'JS'
const { createRequire } = require('node:module');
const { existsSync, readFileSync, realpathSync } = require('node:fs');
const { Client } = createRequire(realpathSync('/usr/local/lib/node_modules/n8n/package.json'))('pg');
const e = process.env, schema = e.DB_POSTGRESDB_SCHEMA || 'public';
const q = (s) => '"' + s.replaceAll('"', '""') + '"';
const db = new Client({ host: e.DB_POSTGRESDB_HOST, port: Number(e.DB_POSTGRESDB_PORT || 5432),
  database: e.DB_POSTGRESDB_DATABASE, user: e.DB_POSTGRESDB_USER, password: e.DB_POSTGRESDB_PASSWORD });

async function preflight() {
  const config = `${e.SOURCE_DIR}/config`;
  const key = existsSync(config) && JSON.parse(readFileSync(config, 'utf8')).encryptionKey;
  if (key && key !== e.N8N_ENCRYPTION_KEY) throw new Error('N8N_ENCRYPTION_KEY is not the key in the old config file');
  for (const t of ['workflow_entity', 'credentials_entity', 'execution_entity']) {
    const name = `${q(schema)}.${q(t)}`;
    if ((await db.query('SELECT to_regclass($1) r', [name])).rows[0].r === null) continue;
    if ((await db.query(`SELECT 1 FROM ${name} LIMIT 1`)).rows.length) throw new Error(`the target database is not empty: ${t}`);
  }
  // n8n's importer switches foreign key checks off with this setting. An ordinary PostgreSQL user may not.
  try {
    await db.query('SET session_replication_role = replica');
    await db.query('RESET session_replication_role');
  } catch (x) {
    throw new Error(`${x.message}; as administrator run: GRANT SET ON PARAMETER session_replication_role TO ${q(e.DB_POSTGRESDB_USER)}`);
  }
}

// The importer copies old ids but leaves some of PostgreSQL's id counters at the start. The next id is then
// one that is already taken, and n8n cannot save the execution. Counters only ever move forward here.
async function counters() {
  const { rows } = await db.query(`SELECT * FROM (SELECT table_name t, column_name c,
    pg_get_serial_sequence(quote_ident(table_schema) || '.' || quote_ident(table_name), column_name) s
    FROM information_schema.columns WHERE table_schema = $1) x WHERE s IS NOT NULL ORDER BY t`, [schema]);
  if (!rows.some((r) => r.t === 'execution_entity')) throw new Error('execution_entity has no id counter');
  const behind = async ({ t, c, s }) => {
    const max = (await db.query(`SELECT max(${q(c)})::bigint m FROM ${q(schema)}.${q(t)}`)).rows[0].m;
    const { last_value, is_called } = (await db.query(`SELECT last_value, is_called FROM ${s}`)).rows[0];
    const next = BigInt(last_value) + (is_called ? 1n : 0n);
    return max !== null && next <= BigInt(max) ? { next, max } : null;
  };
  let moved = 0;
  for (const r of rows) {
    const gap = await behind(r);
    if (!gap) continue;
    await db.query('SELECT setval($1::regclass, $2)', [r.s, gap.max]);
    if (await behind(r)) throw new Error(`counter still behind: ${r.t}`);
    console.log(`  ${r.t}: next id was ${gap.next}, highest imported id is ${gap.max}; moved`);
    moved++;
  }
  console.log(`  ${rows.length} counters checked, ${moved} moved`);
}

(async () => {
  await db.connect();
  await { preflight, counters }[process.argv[2]]();
  await db.end();
})().catch((x) => { console.error(`ERROR: ${x.message}`); process.exit(1); });
JS
}

echo "[1/4] checking the key, that the target database is empty, and the rights of its user"
database preflight

echo "[2/4] exporting from a copy of the SQLite database, execution history included"
mkdir "$WORK/export"
cp -R "$SOURCE_DIR" "$WORK/.n8n"
chmod -R u+rwX "$WORK/.n8n"
export N8N_USER_FOLDER="$WORK"
DB_TYPE=sqlite n8n export:entities --outputDir="$WORK/export" --includeExecutionHistoryDataTables=true

echo "[3/4] importing into PostgreSQL"
n8n import:entities --inputDir="$WORK/export" --truncateTables=true

echo "[4/4] moving id counters past the imported rows"
database counters
echo "migration finished"
