import { readHealth } from "../../../lib/health";
export async function GET() {
	const data = await readHealth(
		`${process.env.API_ORIGIN ?? "http://127.0.0.1:8000"}/health/ready`,
	);
	return Response.json(data, {
		status: data ? (data.status === "ready" ? 200 : 503) : 502,
		headers: { "Cache-Control": "no-store" },
	});
}
