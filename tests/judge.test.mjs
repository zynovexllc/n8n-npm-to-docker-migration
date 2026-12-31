import assert from 'node:assert/strict';
import test from 'node:test';
import { EXECUTION_KEY, compare, evaluate, requirements, signs } from './judge.mjs';

const snap = () => ({ workflows: { a: '1', b: '2' }, credentials: { c: '3' }, executions: { 1: 'x', 2: 'y', 3: 'z', 4: 'w' } });
const DUPLICATE = `QueryFailedError: duplicate key value violates unique constraint "${EXECUTION_KEY}"`;
const probe = (stored = { fromCalls: 2, fromSchedule: 2, success: 3, error: 1 }) => ({
	calls: [{ expected: 'success', status: 200 }, { expected: 'error', status: 500 }],
	logins: { x: 1, y: 1, z: 1 },
	stored,
});
const none = { fromCalls: 0, fromSchedule: 0, success: 0, error: 0 };
const faulty = () => ({ ...probe(none), calls: [{ expected: 'success', status: 500 }, { expected: 'error', status: 500 }] });
const isFault = (after, p, log = DUPLICATE) => signs(snap(), after, p, log).every((s) => s.pass);
const failing = (rules) => rules.filter((r) => !r.pass).map((r) => r.id);

test('a complete move that works keeps every rule', () => {
	assert.deepEqual(failing(requirements(snap(), snap(), probe())), []);
});

test('a complete move that stores nothing new is caught', () => {
	assert.deepEqual(failing(requirements(snap(), snap(), faulty())), ['use.answers', 'use.stored']);
	assert.equal(isFault(snap(), faulty()), true);
});

test('a move without the fault does not count as caught', () => {
	assert.equal(isFault(snap(), probe()), false);
	assert.equal(isFault(snap(), probe(), ''), false);
});

test('a schedule that does not fire is not the fault: every call works and is stored', () => {
	const late = probe({ fromCalls: 2, fromSchedule: 0, success: 1, error: 1 });
	assert.deepEqual(failing(requirements(snap(), snap(), late)), ['use.stored']);
	assert.equal(isFault(snap(), late, ''), false);
	assert.equal(isFault(snap(), late), false);
});

test('one missing sign is enough to say that it is not the fault', () => {
	assert.equal(isFault(snap(), faulty(), ''), false, 'no error in the log');
	assert.equal(isFault(snap(), faulty(), 'duplicate key value violates unique constraint "pk_other"'), false, 'another table');
	assert.equal(isFault(snap(), { ...faulty(), stored: { fromCalls: 1, fromSchedule: 0, success: 0, error: 1 } }), false, 'one call stored');
	assert.equal(isFault(snap(), { ...faulty(), stored: { fromCalls: 0, fromSchedule: 1, success: 1, error: 0 } }), false, 'the schedule stored one');
	assert.equal(isFault(snap(), probe(none)), false, 'the good call was answered');
});

test('losing data is a different fault and does not count as caught either', () => {
	const after = snap();
	delete after.executions[2];
	assert.equal(isFault(after, faulty()), false);
});

test('missing, changed and additional entries are counted separately', () => {
	const after = snap();
	delete after.executions[1];
	after.executions[9] = 'new';
	after.workflows.b = 'other';
	const d = compare(snap(), after);
	assert.deepEqual([d.executions.missing, d.executions.extra, d.workflows.changed, d.credentials.changed], [1, 1, 1, 0]);
});

test('additional executions are only accepted where the new system already ran', () => {
	const after = snap();
	after.executions[9] = 'new';
	assert.deepEqual(failing(requirements(snap(), after, probe())), ['data.executions']);
	assert.deepEqual(failing(requirements(snap(), after, probe(), { mayGrow: true })), []);
	after.credentials.d = 'new';
	assert.deepEqual(failing(requirements(snap(), after, probe(), { mayGrow: true })), ['data.credentials']);
});

test('an empty old system proves nothing', () => {
	const empty = { workflows: {}, credentials: {}, executions: {} };
	assert.deepEqual(failing(requirements(empty, empty, probe())), ['data.workflows', 'data.credentials', 'data.executions']);
});

test('one refused login, one wrong answer or one lost execution is enough to fail', () => {
	const login = probe();
	login.logins.y = 0;
	assert.deepEqual(failing(requirements(snap(), snap(), login)), ['use.logins']);
	const answer = probe();
	answer.calls[1].status = 200;
	assert.deepEqual(failing(requirements(snap(), snap(), answer)), ['use.answers']);
	assert.deepEqual(failing(requirements(snap(), snap(), probe({ fromCalls: 1, fromSchedule: 2, success: 2, error: 1 }))), ['use.stored']);
});

test('steps without evidence are "not run", never passed', () => {
	assert.ok(evaluate({}).every((t) => t.result === 'not run'));
});

test('a full set of good evidence passes, and a fault-free "unfixed" move fails the suite', () => {
	const damaged = snap();
	for (const id of [1, 2, 3]) delete damaged.executions[id];
	damaged.workflows.a = 'other';
	const refusal = (log) => ({ exit: 1, log: `ERROR: ${log}` });
	const cut = { exit: 137, killed: true, log: '[3/4] importing into PostgreSQL\n📊 Importing executiondata entities...' };
	const e = {
		baseline: snap(), 'before-upgrade': snap(), 'interrupted.old': snap(), 'damage.snapshot': damaged,
		'unfixed.snapshot': snap(), 'unfixed.probe': faulty(), 'unfixed.log': DUPLICATE,
		'wrong-key': { ...refusal('N8N_ENCRYPTION_KEY is not the key in the old config file'), tables: 0 },
		'not-empty': refusal('the target database is not empty: workflow_entity'),
		interrupted: cut,
		'restart.probe': probe(),
	};
	for (const s of ['move', 'upgrade', 'downgrade', 'rollback']) Object.assign(e, { [`${s}.snapshot`]: snap(), [`${s}.probe`]: probe() });
	const results = (x) => evaluate(x).filter((t) => t.result !== 'passed').map((t) => t.id);
	assert.deepEqual(results(e), []);
	assert.deepEqual(results({ ...e, 'unfixed.probe': probe() }), ['unfixed']);
	assert.deepEqual(results({ ...e, interrupted: { ...cut, exit: 0, log: `${cut.log}\n[4/4] moving\nmigration finished` } }), ['interrupted']);
	const interrupted = (change) => results({ ...e, interrupted: { ...cut, ...change } });
	assert.deepEqual(interrupted({ exit: 1, killed: false, log: 'ERROR: no readable database.sqlite in SOURCE_DIR' }), ['interrupted'], 'died at the start');
	assert.deepEqual(interrupted({ killed: false }), ['interrupted'], 'the kill failed');
	assert.deepEqual(interrupted({ exit: 1 }), ['interrupted'], 'ended by itself');
	assert.deepEqual(interrupted({ log: '[3/4] importing into PostgreSQL\n🚀 Starting entity import...' }), ['interrupted'], 'killed before the first table');
	assert.deepEqual(interrupted({ log: `${cut.log}\n[4/4] moving id counters` }), ['interrupted'], 'killed after the import');
	const late = probe({ fromCalls: 2, fromSchedule: 0, success: 1, error: 1 });
	assert.deepEqual(results({ ...e, 'unfixed.probe': late }), ['unfixed'], 'only the schedule failed');
	assert.deepEqual(results({ ...e, 'unfixed.log': '' }), ['unfixed']);
	assert.equal(evaluate({ ...e, 'unfixed.log': undefined })[0].result, 'not run');
	assert.deepEqual(results({ ...e, 'wrong-key': { ...e['wrong-key'], tables: undefined } }), ['wrong-key']);
	assert.deepEqual(results({ ...e, 'wrong-key': { ...e['wrong-key'], tables: 40 } }), ['wrong-key']);
	assert.deepEqual(results({ ...e, 'damage.snapshot': snap() }), ['damage']);
	assert.deepEqual(results({ ...e, 'move.probe': probe(none) }), ['move']);
});
