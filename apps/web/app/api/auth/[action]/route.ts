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
					"market",
					"package-release",
					"package-rate",
					"package-install",
					"publish",
					"revisions",
					"draft",
					"preview",
					"plan",
					"generate-plan",
					"code-propose",
					"github-branches",
					"github-preview",
					"github-publish",
					"save-plan",
					"accept-plan",
					"sources",
					"upload-source",
					"source-catalog",
					"research-plan",
					"claims",
					"check-claim",
					"workflow",
					"validate-workflow",
					"save-workflow",
					"documents",
					"document",
					"save-document",
					"decks",
					"code-tree",
					"code-change",
					"code-create",
					"code-history",
					"connectors",
					"connector-action",
					"run-code",
					"code-results",
					"save-deck",
					"export-deck",
					"scenarios",
					"scenario",
					"export-scenario",
					"export-document",
					"download",
					"execute-workflow",
					"schedules",
					"new-schedule",
					"preview-schedule",
					"pause-schedule",
					"executions",
					"vote",
					"notebooks",
					"research",
					"sample-research",
					"ask-vault",
					"profile-data",
					"evaluate",
					"evaluations",
					"memories",
					"remember",
					"correct-memory",
					"forget",
					"import-source",
					"delete-source",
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
	const upload = action === "upload-source";
	if (upload) {
		const length = Number(request.headers.get("content-length"));
		if (!Number.isSafeInteger(length) || length < 1 || length > 5242880)
			return Response.json(
				{ detail: "Select a file up to 5 MiB." },
				{ status: 413 },
			);
		headers.set("x-source-name", request.headers.get("x-source-name") ?? "");
		headers.set("content-type", "application/octet-stream");
	}
	const cookies = request.cookies
		.getAll()
		.filter((c) => ["nexus_local", "__Host-nexus"].includes(c.name))
		.map((c) => `${c.name}=${encodeURIComponent(c.value)}`);
	headers.set("cookie", cookies.join("; "));
	try {
		const upstream = await fetch(
			`${process.env.API_ORIGIN ?? "http://127.0.0.1:8000"}/auth/${action}${upload ? request.nextUrl.search : ""}`,
			{
				headers,
				method: request.method,
				body: upload
					? await request.arrayBuffer()
					: request.method === "POST"
						? await request.text()
						: undefined,
				cache: "no-store",
				redirect: "error",
				signal: AbortSignal.timeout(
					[
						"ask-vault",
						"profile-data",
						"evaluate",
						"evaluations",
						"memories",
						"remember",
						"correct-memory",
						"forget",
						"upload-source",
						"send",
						"preview",
						"generate-plan",
						"connector-action",
						"code-propose",
						"github-branches",
						"github-preview",
						"github-publish",
					].includes(action)
						? 125000
						: 9000,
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
		if (action === "download" && upstream.ok) {
			for (const key of [
				"content-disposition",
				"content-type",
				"x-content-type-options",
			]) {
				const value = upstream.headers.get(key);
				if (value) outgoing.set(key, value);
			}
		}
		if (action === "send" && upstream.ok)
			outgoing.set("content-type", "application/x-ndjson");
		return new Response(upstream.body, {
			status: upstream.status,
			headers: outgoing,
		});
	} catch {
		return Response.json(
			{
				detail: upload
					? "Private storage unavailable. Retry later."
					: "Account service unavailable. Try again.",
			},
			{ status: 503, headers: { "Cache-Control": "no-store" } },
		);
	}
}
export { forward as GET, forward as POST };
