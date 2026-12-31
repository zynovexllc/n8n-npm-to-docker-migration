// Stand-in for two outside services. It answers 401 unless the login is right, and counts the good ones.
import http from 'node:http';

const LOGINS = {
	'/customers': { credential: 'demoPartnerKey01', header: 'x-api-key', value: 'demo-partner-key' },
	'/report': { credential: 'demoReportLogin1', header: 'authorization', value: `Basic ${btoa('demo-reports:demo-report-password')}` },
};
const accepted = {}, refused = {};

http.createServer((req, res) => {
	const reply = (status, body) => res.writeHead(status, { 'content-type': 'application/json' }).end(JSON.stringify(body));
	if (req.url === '/counts') return reply(200, { accepted, refused });
	const login = LOGINS[req.url];
	if (!login) return reply(404, { error: 'not found' });
	const count = req.headers[login.header] === login.value ? accepted : refused;
	count[login.credential] = (count[login.credential] ?? 0) + 1;
	return count === accepted ? reply(200, { ok: true, path: req.url }) : reply(401, { error: 'wrong login' });
}).listen(8080);
