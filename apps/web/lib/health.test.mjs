import { test } from "node:test";
import assert from "node:assert/strict";
import { readHealth } from "./health.ts";
const postgres = { online: true, ms: 1 };
const data = { status: "degraded", postgres, redis: { online: false, ms: 2 } };
test("preserves structured service outages", async () => {
	assert.deepEqual(
		await readHealth("/", async () => Response.json(data, { status: 503 })),
		data,
	);
});
test("fails closed on network errors, malformed and inconsistent replies", async () => {
	for (const request of [
		async () => {
			throw Error();
		},
		async () => Response.json({}),
		async () => Response.json(data),
		async () => Response.json({ ...data, status: "ready" }),
	]) {
		assert.equal(await readHealth("/", request), null);
	}
});
test("removes unknown fields", async () => {
	const good = { ...data, status: "ready", redis: postgres };
	assert.deepEqual(
		await readHealth("/", async () =>
			Response.json({ ...good, internal: "private" }),
		),
		good,
	);
});
