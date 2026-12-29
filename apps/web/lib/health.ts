import { z } from "zod";
const probe = z.object({
	online: z.boolean(),
	ms: z.number().int().nonnegative(),
});
const schema = z.object({
	status: z.enum(["ready", "degraded", "unavailable"]),
	postgres: probe,
	redis: probe,
});
export type Health = z.infer<typeof schema>;
export async function readHealth(
	url: string,
	request: typeof fetch = fetch,
): Promise<Health | null> {
	try {
		const res = await request(url, {
			cache: "no-store",
			signal: AbortSignal.timeout(4500),
		});
		const data = schema.parse(await res.json());
		const status = !data.postgres.online
			? "unavailable"
			: data.redis.online
				? "ready"
				: "degraded";
		return status === data.status &&
			res.status === (status === "ready" ? 200 : 503)
			? data
			: null;
	} catch {
		return null;
	}
}
