// The demo workflows, called the way an outside system would call them.
const BASE = 'http://127.0.0.1:5678/webhook';

/** One round: every workflow with a webhook, each saved login used once, and one enquiry that has to fail. */
export const round = (tag) => [
	{ path: 'demo-order', body: { order_no: `${tag}-1`, customer: 'Harbor Books (fictional)', amount: 250 }, ok: true },
	{ path: 'demo-partner', body: {}, ok: true },
	{ path: 'demo-report', body: {}, ok: true },
	{ path: 'demo-enquiry', body: { name: 'Ruth Adler', email: 'ruth.adler@example.com' }, ok: true },
	{ path: 'demo-enquiry', body: { name: 'No Address' }, ok: false },
];

export async function call({ path, body }) {
	const res = await fetch(`${BASE}/${path}`, {
		method: 'POST',
		headers: { 'content-type': 'application/json' },
		body: JSON.stringify(body),
		signal: AbortSignal.timeout(60_000),
	});
	await res.text();
	return res.status;
}

/** n8n reports ready slightly before its webhooks exist. A 404 starts no workflow, so asking again is harmless. */
export async function callWhenRegistered(c) {
	for (let i = 0; ; i++) {
		const status = await call(c);
		if (status !== 404 || i === 60) return status;
		await new Promise((r) => setTimeout(r, 1000));
	}
}
