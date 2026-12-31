// Reads the database of the n8n this container is configured for, SQLite or PostgreSQL. Read-only.
import { createRequire } from 'node:module';
import { realpathSync } from 'node:fs';

const e = process.env;

export async function open() {
	if (e.DB_TYPE !== 'postgresdb') {
		const { DatabaseSync } = await import('node:sqlite');
		const db = new DatabaseSync('/home/node/.n8n/database.sqlite', { readOnly: true });
		return { query: async (sql) => db.prepare(sql).all(), close: async () => db.close() };
	}
	const { Client } = createRequire(realpathSync('/usr/local/lib/node_modules/n8n/package.json'))('pg');
	const db = new Client({
		host: e.DB_POSTGRESDB_HOST, database: e.DB_POSTGRESDB_DATABASE, user: e.DB_POSTGRESDB_USER, password: e.DB_POSTGRESDB_PASSWORD,
		options: '-c default_transaction_read_only=on',
	});
	await db.connect();
	return { query: async (sql) => (await db.query(sql)).rows, close: () => db.end() };
}
