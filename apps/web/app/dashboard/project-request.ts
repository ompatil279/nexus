export type Props = {
	latest?: string;
	id: string;
	pid: string;
	editable: boolean;
};
export async function post<T>(
	scope: Props,
	action: string,
	body: object = {},
): Promise<T> {
	const r = await fetch(`/api/auth/${action}`, {
		method: "POST",
		headers: { "X-Nexus-Request": "1", "Content-Type": "application/json" },
		body: JSON.stringify({
			...body,
			workspace_id: scope.id,
			project_id: scope.pid,
		}),
	});
	const out = await r.json();
	if (!r.ok)
		throw Error(
			typeof out.detail === "string"
				? out.detail
				: "Check all fields and cost limits.",
		);
	return out;
}
