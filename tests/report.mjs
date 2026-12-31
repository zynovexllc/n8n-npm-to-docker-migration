// Reads the evidence in work/ and prints the acceptance report. Exit code 1 unless every test passed.
//   node tests/report.mjs              JSON
//   node tests/report.mjs --markdown   Markdown, always exit code 0
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { evaluate } from './judge.mjs';

const dir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../work');
const read = (name) => { try { return fs.readFileSync(path.join(dir, name), 'utf8'); } catch { return undefined; } };
const evidence = {};
for (const f of fs.existsSync(dir) ? fs.readdirSync(dir) : []) {
	if (f.endsWith('.json') && f !== 'acceptance.json') evidence[f.slice(0, -5)] = JSON.parse(read(f));
	if (f.endsWith('.exit')) {
		const name = f.slice(0, -5), tables = read(`${name}.tables`);
		evidence[name] = { exit: Number(read(f)), log: read(`${name}.log`) ?? '', killed: read(`${name}.killed`)?.trim() === 'yes', ...(tables && { tables: Number(tables) }) };
	}
}
evidence['unfixed.log'] = read('unfixed.server.log');

const tests = evaluate(evidence);
const passed = tests.filter((t) => t.result === 'passed').length;
const base = evidence.baseline;
const report = {
	started: read('started')?.trim() ?? null,
	commit: process.env.GIT_COMMIT || null,
	passed,
	total: tests.length,
	old: base && { n8n: base.n8n, database: base.database, ...base.counts, byStatus: base.executionsByStatus },
	upgradedTo: evidence['upgrade.snapshot']?.n8n ?? null,
	movedCounters: (read('move.log') ?? '').split('\n').filter((l) => /next id was .*; moved$/.test(l)).map((l) => l.trim()),
	tests,
};

if (!process.argv.includes('--markdown')) {
	console.log(JSON.stringify(report, null, 2));
	process.exit(passed === tests.length ? 0 : 1);
}

const cell = (s) => String(s).replaceAll('|', '\\|').replaceAll('\n', ' ');
const out = [
	'# Acceptance report',
	'',
	'Written by `tests/report.mjs` from measured evidence. Do not edit. Fictional data, run in containers; not a client system.',
	'',
	`**${passed} of ${tests.length} tests passed.** Started ${report.started ?? 'never'}${report.commit ? `, commit ${report.commit}` : ''}.`,
	'',
];
if (base) {
	const s = Object.entries(base.executionsByStatus).map(([k, v]) => `${v} ${k}`).join(', ');
	out.push(`Old system: n8n ${base.n8n} from npm, ${base.database}, with ${base.counts.workflows} workflows, ${base.counts.credentials} credentials and ${base.counts.executions} executions (${s}).`, '');
}
out.push('| Test | Result | Detail |', '|---|---|---|', ...tests.map((t) => `| ${cell(t.name)} | **${t.result}** | ${cell(t.detail)} |`), '');
for (const t of tests.filter((x) => x.rules)) {
	out.push(`## ${t.name}`, '', '| Rule | Kept | Measured |', '|---|---|---|', ...t.rules.map((r) => `| ${cell(r.rule)} | ${r.pass ? 'yes' : '**no**'} | ${cell(r.measured)} |`), '');
	if (t.signs) out.push('This test passes only if every sign of the fault was seen:', '', '| Sign | Seen | Measured |', '|---|---|---|', ...t.signs.map((s) => `| ${cell(s.rule)} | ${s.pass ? 'yes' : '**no**'} | ${cell(s.measured)} |`), '');
	if (t.id === 'move' && report.movedCounters.length) out.push('Id counters that the script had to move:', '', ...report.movedCounters.map((l) => `- ${l}`), '');
}
console.log(out.join('\n').trimEnd());
