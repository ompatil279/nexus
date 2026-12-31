import type { NextRequest } from "next/server";
async function forward(
	request: NextRequest,
	context: { params: Promise<{ action: string }> },
) {
	const { action } = await context.params;
	if (
		!(request.method === "GET"
			? ["session", "workspaces"].includes(action)
			: [
					"signup",
					"login",
					"logout",
					"preferences",
					"dashboard",
					"project",
					"search",
					"new-project",
					"agents",
					"publish",
					"revisions",
					"draft",
					"preview",
					"plan",
					"generate-plan",
					"save-plan",
					"accept-plan",
					"start-run",
					"cancel-run",
					"run-result",
					"history",
					"send",
					"stop",
					"create",
					"members",
					"change",
					"invite",
					"join",
				].includes(action))
	)
		return new Response(null, { status: 404 });
	const headers = new Headers({ "content-type": "application/json" });
	for (const key of ["origin", "x-nexus-request"]) {
		const value = request.headers.get(key);
		if (value) headers.set(key, value);
	}
	const cookies = request.cookies
		.getAll()
		.filter((c) => ["nexus_local", "__Host-nexus"].includes(c.name))
		.map((c) => `${c.name}=${encodeURIComponent(c.value)}`);
	headers.set("cookie", cookies.join("; "));
	try {
		const upstream = await fetch(
			`${process.env.API_ORIGIN ?? "http://127.0.0.1:8000"}/auth/${action}`,
			{
				headers,
				method: request.method,
				body: request.method === "POST" ? await request.text() : undefined,
				cache: "no-store",
				redirect: "error",
				signal: AbortSignal.timeout(
					["send", "preview", "generate-plan"].includes(action) ? 125000 : 9000,
				),
			},
		);
		const outgoing = new Headers({
			"cache-control": "no-store",
			"content-type": "application/json",
		});
		for (const cookie of upstream.headers.getSetCookie())
			outgoing.append("set-cookie", cookie);
		if (upstream.status >= 500) throw Error();
		if (action === "send" && upstream.ok)
			outgoing.set("content-type", "application/x-ndjson");
		return new Response(upstream.body, {
			status: upstream.status,
			headers: outgoing,
		});
	} catch {
		return Response.json(
			{ detail: "Account service unavailable. Try again." },
			{ status: 503, headers: { "Cache-Control": "no-store" } },
		);
	}
}
export { forward as GET, forward as POST };
