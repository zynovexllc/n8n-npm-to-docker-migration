// Uses a running n8n and prints what really happened: answers, logins accepted, executions stored.
//   node tests/probe.mjs TAG      TAG makes the order number unique
import { callWhenRegistered, round } from '../demo/calls.mjs';
import { open } from './database.mjs';

const tag = process.argv[2];
if (!tag) throw new Error('usage: probe.mjs TAG');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const logins = async () => (await (await fetch('http://partner:8080/counts')).json()).accepted;

const db = await open();
const stored = async () => new Map((await db.query('SELECT "id", "workflowId", "status" FROM execution_entity')).map((r) => [String(r.id), r]));

const before = await stored();
const loginsBefore = await logins();
const calls = [];
for (const c of round(tag)) {
	const status = await callWhenRegistered(c);
	calls.push({ path: c.path, expected: c.ok ? 'success' : 'error', status });
}
// Two beats of the 5-second schedule, and time to write the last results.
await sleep(12_000);
const fresh = [...(await stored())].filter(([id]) => !before.has(id)).map(([, r]) => r);
await db.close();

const loginsAfter = await logins();
const used = (id) => (loginsAfter[id] ?? 0) - (loginsBefore[id] ?? 0);
console.log(JSON.stringify({
	calls,
	logins: {
		// The order is only answered with success after PostgreSQL accepted the saved user and password.
		demoShopDatabase: calls[0].status === 200 ? 1 : 0,
		demoPartnerKey01: used('demoPartnerKey01'),
		demoReportLogin1: used('demoReportLogin1'),
	},
	stored: {
		fromCalls: fresh.filter((r) => r.workflowId !== 'demoHeartbeat001').length,
		fromSchedule: fresh.filter((r) => r.workflowId === 'demoHeartbeat001').length,
		success: fresh.filter((r) => r.status === 'success').length,
		error: fresh.filter((r) => r.status === 'error').length,
	},
}));
