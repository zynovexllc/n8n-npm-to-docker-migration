// Gives the old n8n a history: 100 enquiries, every fifth without an email address, and one full round.
import { call, callWhenRegistered, round } from './calls.mjs';

const calls = [
	...round('history'),
	...Array.from({ length: 100 }, (_, i) => {
		const ok = i % 5 !== 4;
		return { path: 'demo-enquiry', ok, body: { name: `Visitor ${i + 1}`, ...(ok && { email: `visitor${i + 1}@example.com` }) } };
	}),
];
let wrong = 0;
for (const [i, c] of calls.entries()) {
	const status = await (i < 5 ? callWhenRegistered(c) : call(c));
	if ((status === 200) !== c.ok) {
		wrong++;
		console.error(`${c.path}: HTTP ${status}, expected ${c.ok ? 'success' : 'an error'}`);
	}
}
console.error(`${calls.length} calls, ${wrong} unexpected answers`);
process.exit(wrong ? 1 : 0);
