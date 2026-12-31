// Prints a fingerprint of everything that has to survive the move. No contents, only hashes, ids and counts.
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { open } from './database.mjs';

const sorted = (v) =>
	Array.isArray(v) ? v.map(sorted)
	: v && typeof v === 'object' ? Object.fromEntries(Object.keys(v).sort().map((k) => [k, sorted(v[k])]))
	: v;
const hash = (v) => createHash('sha256').update(JSON.stringify(sorted(v))).digest('hex').slice(0, 16);
const json = (v) => (typeof v === 'string' ? JSON.parse(v) : v);
// SQLite holds UTC times as text without a zone, PostgreSQL hands over Date objects.
const time = (v) => (v == null ? null : new Date(typeof v === 'string' && !/[zZ]|[+-]\d\d:?\d\d$/.test(v) ? `${v.replace(' ', 'T')}Z` : v).toISOString());

// Decrypted by n8n itself, so a credential that cannot be read with this key is an error here.
const dir = mkdtempSync(path.join(tmpdir(), 'snapshot-'));
let credentials;
try {
	execFileSync('n8n', ['export:credentials', '--all', '--decrypted', `--output=${dir}/c.json`], { stdio: ['ignore', 'ignore', 'inherit'] });
	credentials = JSON.parse(readFileSync(`${dir}/c.json`, 'utf8'));
} finally {
	rmSync(dir, { recursive: true });
}

const db = await open();
const workflows = await db.query('SELECT "id", "name", "active", "nodes", "connections", "settings" FROM workflow_entity');
const executions = await db.query(`SELECT e."id", e."workflowId", e."status", e."mode", e."startedAt", e."stoppedAt", d."data", d."workflowData"
	FROM execution_entity e LEFT JOIN execution_data d ON d."executionId" = e."id"`);
await db.close();

const byStatus = {};
for (const x of executions) byStatus[x.status] = (byStatus[x.status] ?? 0) + 1;

console.log(JSON.stringify({
	n8n: execFileSync('n8n', ['--version'], { encoding: 'utf8' }).trim().split('\n').pop(),
	database: process.env.DB_TYPE === 'postgresdb' ? 'PostgreSQL' : 'SQLite',
	counts: { workflows: workflows.length, credentials: credentials.length, executions: executions.length },
	executionsByStatus: byStatus,
	workflows: Object.fromEntries(workflows.map((w) => [w.id, hash([w.name, !!w.active, json(w.nodes), json(w.connections), json(w.settings)])])),
	credentials: Object.fromEntries(credentials.map((c) => [c.id, hash([c.name, c.type, c.data])])),
	executions: Object.fromEntries(executions.map((x) => [x.id, hash([x.workflowId, x.status, x.mode, time(x.startedAt), time(x.stoppedAt), x.data, json(x.workflowData)])])),
}));
