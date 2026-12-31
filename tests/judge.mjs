// Decides what counts as a good move. Pure functions, no Docker: tests/judge.test.mjs checks them.

/** n8n prints this for every table it starts to import. demo.sh waits for the same words before it kills the move. */
const IMPORTING = /Importing \w+ entities\.\.\./;
const KINDS = ['workflows', 'credentials', 'executions'];

/** Counts what is missing, changed or additional in `after`, by id and content. */
export function compare(before, after) {
	return Object.fromEntries(KINDS.map((kind) => {
		const a = before[kind], b = after[kind];
		return [kind, {
			before: Object.keys(a).length,
			after: Object.keys(b).length,
			missing: Object.keys(a).filter((id) => !(id in b)).length,
			changed: Object.keys(a).filter((id) => id in b && a[id] !== b[id]).length,
			extra: Object.keys(b).filter((id) => !(id in a)).length,
		}];
	}));
}

/** The same rules for every system, repaired or not. `mayGrow`: the new system already ran before it was read. */
export function requirements(before, after, probe, { mayGrow = false } = {}) {
	const diff = compare(before, after);
	const rules = KINDS.map((kind) => ({
		id: `data.${kind}`,
		rule: `All ${kind} are there, unchanged`,
		pass: diff[kind].before > 0 && diff[kind].missing + diff[kind].changed === 0
			&& (diff[kind].extra === 0 || (mayGrow && kind === 'executions')),
		measured: `${diff[kind].before} before, ${diff[kind].after} after; ${diff[kind].missing} missing, ${diff[kind].changed} changed`,
	}));
	const answered = probe.calls.filter((c) => (c.status === 200) === (c.expected === 'success')).length;
	const logins = Object.values(probe.logins);
	const good = probe.calls.filter((c) => c.expected === 'success').length;
	const { fromCalls, fromSchedule } = probe.stored;
	rules.push(
		{ id: 'use.answers', rule: 'New calls are answered correctly', pass: answered === probe.calls.length, measured: `${answered} of ${probe.calls.length} calls (${probe.calls.map((c) => c.status).join(', ')})` },
		{ id: 'use.logins', rule: 'Every saved login is accepted by its service', pass: logins.length === 3 && logins.every((n) => n > 0), measured: `${logins.filter((n) => n > 0).length} of ${logins.length}` },
		{
			id: 'use.stored',
			rule: 'New executions are stored',
			pass: fromCalls === probe.calls.length && fromSchedule > 0 && probe.stored.error === probe.calls.length - good,
			measured: `${fromCalls} from ${probe.calls.length} calls, ${fromSchedule} from the schedule`,
		},
	);
	return rules;
}

const allPass = (rules) => rules.every((r) => r.pass);

/** The primary key of execution_entity. TypeORM derives the name: "pk_" and 27 digits of sha1("execution_entity_id"). */
export const EXECUTION_KEY = 'pk_e3e63bbf986767844bbe1166d4e';

/**
 * What this one fault looks like from outside. All of it has to be seen: a schedule that is merely late, a single lost
 * execution or a server that is down for another reason must not count as the fault.
 */
export function signs(before, after, probe, log) {
	const data = requirements(before, after, probe).filter((r) => r.id.startsWith('data.'));
	const good = probe.calls.filter((c) => c.expected === 'success');
	const refused = good.filter((c) => c.status === 500).length;
	const { fromCalls, fromSchedule } = probe.stored;
	const errors = log.split(`duplicate key value violates unique constraint "${EXECUTION_KEY}"`).length - 1;
	return [
		{ rule: 'The copy looks complete: nothing missing, nothing changed', pass: data.length === 3 && allPass(data), measured: `${data.filter((r) => r.pass).length} of ${data.length} kinds of data` },
		{ rule: 'Every good call is answered with HTTP 500', pass: good.length > 0 && refused === good.length, measured: `${refused} of ${good.length}` },
		{ rule: 'Not one new execution is stored', pass: fromCalls === 0 && fromSchedule === 0, measured: `${fromCalls} from calls, ${fromSchedule} from the schedule` },
		{ rule: 'n8n reports an execution id that is already taken', pass: errors > 0, measured: `${errors} times "duplicate key", ${EXECUTION_KEY}` },
	];
}

/** All tests of one run. `e` maps an evidence name to its content, or to undefined if that step never ran. */
export function evaluate(e) {
	const tests = [];
	const add = (id, name, needs, check) => {
		const absent = needs.filter((n) => e[n] === undefined);
		tests.push(absent.length ? { id, name, result: 'not run', detail: `no evidence: ${absent.join(', ')}` } : { id, name, ...check() });
	};
	const verdict = (pass, detail, rules, faultSigns) => ({ result: pass ? 'passed' : 'failed', detail, rules, signs: faultSigns });
	const usable = (id, name, base, snapshot, probe, options) =>
		add(id, name, [base, snapshot, probe], () => {
			const rules = requirements(e[base], e[snapshot], e[probe], options);
			return verdict(allPass(rules), rules.filter((r) => !r.pass).map((r) => r.rule).join('; ') || 'every rule kept', rules);
		});
	const refused = (id, name, evidence, reason, { emptyTarget = false } = {}) =>
		add(id, name, [evidence], () => {
			const { exit, log, tables } = e[evidence];
			const pass = exit !== 0 && log.includes(reason) && !log.includes('migration finished') && (!emptyTarget || tables === 0);
			return verdict(pass, `exit code ${exit}; ${log.includes(reason) ? `said "${reason}"` : 'gave another reason'}`);
		});

	add('unfixed', 'Official tools only: the fault is reproduced and caught', ['baseline', 'unfixed.snapshot', 'unfixed.probe', 'unfixed.log'], () => {
		const evidence = [e.baseline, e['unfixed.snapshot'], e['unfixed.probe']];
		const found = signs(...evidence, e['unfixed.log']);
		const absent = found.filter((s) => !s.pass).map((s) => s.rule);
		return verdict(!absent.length, absent.length ? `this is not the fault; not seen: ${absent.join('; ')}` : 'nothing is missing, no good call works, no new execution is stored',
			requirements(...evidence), found);
	});
	refused('wrong-key', 'Wrong encryption key: refused, target left empty', 'wrong-key', 'N8N_ENCRYPTION_KEY is not the key in the old config file', { emptyTarget: true });
	add('interrupted', 'Move killed half way: reported as failed, old system untouched', ['baseline', 'interrupted', 'interrupted.old'], () => {
		const { exit, log, killed } = e.interrupted;
		const diff = Object.values(compare(e.baseline, e['interrupted.old']));
		const same = diff.every((d) => d.missing + d.changed + d.extra === 0);
		const problems = [
			!IMPORTING.test(log) && 'the import had not begun',
			!killed && 'the kill did not succeed',
			exit !== 137 && 'it did not end by the kill',
			/^\[4\/4\]|migration finished/m.test(log) && 'the import was already over',
			!same && 'the old system CHANGED',
		].filter(Boolean);
		return verdict(!problems.length, `exit code ${exit}; ${problems.join('; ') || 'killed while importing, old system unchanged'}`);
	});
	usable('move', 'Repaired move, same version', 'baseline', 'move.snapshot', 'move.probe');
	usable('restart', 'Still works after a restart', 'baseline', 'move.snapshot', 'restart.probe');
	refused('not-empty', 'Second move into the same database: refused', 'not-empty', 'the target database is not empty');
	add('damage', 'Three deleted executions and one altered workflow are noticed', ['baseline', 'damage.snapshot'], () => {
		const d = compare(e.baseline, e['damage.snapshot']);
		const found = [d.executions.missing, d.workflows.changed];
		return verdict(found[0] === 3 && found[1] === 1, `${found[0]} executions missing, ${found[1]} workflow changed`);
	});
	usable('upgrade', 'Upgrade to 3.7.6', 'before-upgrade', 'upgrade.snapshot', 'upgrade.probe', { mayGrow: true });
	usable('downgrade', 'Way back from 3.7.6 to 2.50.21 with the PostgreSQL backup', 'before-upgrade', 'downgrade.snapshot', 'downgrade.probe');
	usable('rollback', 'Way back to the old npm and SQLite system with its backup', 'baseline', 'rollback.snapshot', 'rollback.probe');
	return tests;
}
