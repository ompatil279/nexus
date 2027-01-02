"use client";
import { useState } from "react";
import {
	QueryClient,
	QueryClientProvider,
	useQuery,
} from "@tanstack/react-query";
import {
	Bot,
	Copy,
	History,
	ShieldCheck,
	Save,
	ArrowUpRight,
} from "lucide-react";
import { Shell } from "../../shell";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";

type Def = {
	name: string;
	role: string;
	instructions: string;
	specialization: string;
	tools: string[];
	model: string;
	seconds: number;
	budget_cents: number;
	max_tokens: number;
	status: string;
	memory: string;
	output: string;
	approval: string;
};
type Version = { revision: number; definition: Def };
type Published = Version & { agent_id: string };
type Draft = {
	agent_id: string | null;
	expected_revision: number;
	definition: Def;
};
type Data = {
	editable: boolean;
	templates: Def[];
	agents: Published[];
	models: string[];
	roles: Record<string, { tools: string[]; group: string }>;
	draft: Draft | null;
};
async function post<T>(
	action: string,
	id: string,
	body: object = {},
): Promise<T> {
	const r = await fetch(`/api/auth/${action}`, {
		method: "POST",
		headers: { "Content-Type": "application/json", "X-Nexus-Request": "1" },
		body: JSON.stringify({ ...body, workspace_id: id }),
		cache: "no-store",
	});
	const data = await r.json();
	if (!r.ok)
		throw Error(
			typeof data.detail === "string"
				? data.detail
				: "Check your settings and try again.",
		);
	return data;
}
export default function Studio({ id }: { id: string }) {
	const [client] = useState(() => new QueryClient());
	return (
		<QueryClientProvider client={client}>
			<Load id={id} />
		</QueryClientProvider>
	);
}
function Load({ id }: { id: string }) {
	const q = useQuery({
		queryKey: ["agents", id],
		queryFn: () => post<Data>("agents", id),
		retry: false,
	});
	if (!q.data)
		return (
			<main className="m-10">
				{q.isError ? (
					<>
						<p>Studio unavailable.</p>
						<Button onClick={() => q.refetch()}>Retry</Button>{" "}
						<a href="/workspaces">Workspaces</a>
					</>
				) : (
					"Loading agent roles…"
				)}
			</main>
		);
	return (
		<Shell id={id} role={q.data.editable ? "admin" : "member"} studio>
			<Editor id={id} data={q.data} refresh={() => q.refetch()} />
		</Shell>
	);
}
const input =
	"mt-2 block min-h-11 w-full min-w-0 rounded-xl border border-border bg-sidebar px-3 py-2 text-sm text-slate-100";
function fresh(definition: Def): Draft {
	return { agent_id: null, expected_revision: 0, definition };
}
function Editor({
	data,
	id,
	refresh,
}: {
	data: Data;
	id: string;
	refresh: () => Promise<unknown>;
}) {
	const [draft, set] = useState<Draft>(
		fresh(
			data.templates.find((t) => t.role === "Research Analyst") ??
				data.templates[0],
		),
	);
	const [note, notify] = useState("");
	const [busy, working] = useState(false);
	const d = draft.definition;
	const role = data.roles[d.role];
	const revisions = useQuery({
		queryKey: ["versions", id, draft.agent_id, draft.expected_revision],
		enabled: !!draft.agent_id,
		queryFn: () =>
			post<Version[]>("revisions", id, { agent_id: draft.agent_id }),
	});
	function load(next: Draft) {
		set(next);
		notify("");
	}
	function patch(change: Partial<Def>) {
		load({ ...draft, definition: { ...d, ...change } });
	}
	const valid =
		d.name.trim() &&
		d.instructions.trim().length >= 10 &&
		data.models.includes(d.model) &&
		[
			[d.seconds, 1, 900],
			[d.max_tokens, 1, 2048],
			[d.budget_cents, 0, 10000],
		].every(([n, min, max]) => Number.isInteger(n) && n >= min && n <= max);
	async function save(action: "publish" | "draft") {
		working(true);
		notify("");
		try {
			const r = await post<Published>(action, id, draft);
			if (action === "publish") {
				set({ ...draft, agent_id: r.agent_id, expected_revision: r.revision });
				notify(`Published revision ${r.revision}`);
			} else notify("Private draft saved");
			await refresh();
		} catch (e) {
			notify(e instanceof Error ? e.message : "Could not save changes.");
		} finally {
			working(false);
		}
	}
	function choice(
		label: string,
		key: "model" | "memory" | "approval" | "output" | "status",
		values: string[],
	) {
		return (
			<label>
				{label}
				<select
					className={input}
					value={d[key]}
					onChange={(e) => patch({ [key]: e.target.value })}
				>
					{values.map((v) => (
						<option key={v}>{v}</option>
					))}
				</select>
			</label>
		);
	}
	return (
		<>
			<div className="mb-7 flex flex-wrap items-center justify-between gap-4">
				<div>
					<h1 className="text-3xl font-semibold tracking-tight">
						Agent Studio
					</h1>
					<p className="mt-2 text-sm text-slate-300">
						Choose a role, set its limits and publish a version.
					</p>
				</div>
				<a
					className="rounded-xl border border-slate-600 px-4 py-3 text-sm"
					href={`/dashboard/${id}/market`}
				>
					Agent marketplace →
				</a>
				{data.draft && (
					<Button
						variant="outline"
						disabled={busy}
						onClick={() => data.draft && load(data.draft)}
					>
						Resume saved draft
					</Button>
				)}
			</div>
			<div className="grid items-start gap-5 text-sm text-slate-300 xl:grid-cols-[minmax(0,1.5fr)_minmax(320px,1fr)]">
				<div className="min-w-0">
					<Card className="min-w-0 space-y-5">
						<div className="grid gap-4 sm:grid-cols-2">
							<label>
								Role template · {data.templates.length}
								<select
									className={input}
									value={d.role}
									disabled={busy}
									onChange={(e) => {
										const t = data.templates.find(
											(t) => t.role === e.target.value,
										);
										if (t) load(fresh(t));
									}}
								>
									{Array.from(
										new Set(Object.values(data.roles).map((r) => r.group)),
									).map((g) => (
										<optgroup key={g} label={g}>
											{data.templates
												.filter((t) => data.roles[t.role].group === g)
												.map((t) => (
													<option key={t.role}>{t.role}</option>
												))}
										</optgroup>
									))}
								</select>
							</label>
							<label>
								Published agents
								<select
									className={input}
									value={draft.agent_id ?? ""}
									disabled={busy}
									onChange={(e) => {
										const agent = data.agents.find(
											(a) => a.agent_id === e.target.value,
										);
										if (agent)
											load({
												agent_id: agent.agent_id,
												expected_revision: agent.revision,
												definition: agent.definition,
											});
									}}
								>
									<option disabled value="">
										Select an agent
									</option>
									{data.agents.map((a) => (
										<option key={a.agent_id} value={a.agent_id}>
											{a.definition.name} · v{a.revision}
										</option>
									))}
								</select>
							</label>
						</div>
						<div className="flex flex-wrap items-center gap-3 border-y border-border py-4">
							<div className="rounded-xl bg-violet-500/15 p-3 text-violet-300">
								<Bot />
							</div>
							<div className="mr-auto">
								<p className="font-semibold text-white">{d.role}</p>
								<p className="text-xs">
									{role.group} ·{" "}
									{draft.agent_id ? `v${draft.expected_revision}` : "New agent"}
								</p>
							</div>
							<Button
								variant="outline"
								disabled={busy || !data.editable}
								onClick={() =>
									load(fresh({ ...d, name: `${d.name.slice(0, 73)} copy` }))
								}
							>
								<Copy size={16} />
								Clone
							</Button>
						</div>
						<fieldset className="space-y-4" disabled={!data.editable || busy}>
							<div className="grid gap-4 sm:grid-cols-2">
								<label>
									Agent name
									<input
										className={input}
										maxLength={80}
										value={d.name}
										onChange={(e) => patch({ name: e.target.value })}
									/>
								</label>
								{choice("Local model", "model", data.models)}
							</div>
							<label className="block">
								Specialization
								<input
									className={input}
									placeholder="Optional focus area"
									maxLength={200}
									value={d.specialization}
									onChange={(e) => patch({ specialization: e.target.value })}
								/>
							</label>
							<label className="block">
								Instructions
								<textarea
									rows={4}
									maxLength={6000}
									className={input}
									value={d.instructions}
									onChange={(e) => patch({ instructions: e.target.value })}
								/>
							</label>
							<div className="grid grid-cols-2 gap-4">
								{choice("Memory", "memory", ["none", "project"])}
								{choice("Output", "output", ["markdown", "json", "pdf"])}
								{choice("Require approval", "approval", ["external", "always"])}
								{choice("Status", "status", ["available", "paused"])}
							</div>
						</fieldset>
					</Card>
					{data.editable && valid && (
						<Preview key={JSON.stringify(d)} id={id} d={d} />
					)}
				</div>
				<div className="min-w-0 space-y-5">
					<Card>
						<h2 className="mb-5 flex items-center gap-2 text-lg font-semibold text-white">
							<ShieldCheck className="text-teal-300" size={20} />
							Permissions & limits
						</h2>
						<fieldset disabled={busy || !data.editable}>
							<legend className="mb-2">Allowed tools</legend>
							{role.tools.map((t) => (
								<label
									key={t}
									className="flex min-h-10 items-center gap-3 font-mono text-xs"
								>
									<input
										type="checkbox"
										className="size-4 accent-violet-500"
										checked={d.tools.includes(t)}
										onChange={(e) =>
											patch({
												tools: e.target.checked
													? [...d.tools, t]
													: d.tools.filter((x) => x !== t),
											})
										}
									/>
									{t}
								</label>
							))}
							<p className="mt-2 text-xs leading-relaxed">
								Permissions apply to future runs. External actions require
								approval.
							</p>
							<div className="mt-5 grid gap-3 border-t border-border pt-4">
								{(["seconds", "max_tokens", "budget_cents"] as const).map(
									(k, i) => (
										<label
											className="grid grid-cols-[1fr_110px] items-center gap-2"
											key={k}
										>
											{
												[
													"Time (seconds)",
													"Output tokens",
													"Budget (US cents)",
												][i]
											}
											<input
												className={input}
												type="number"
												min={i === 2 ? 0 : 1}
												max={[900, 2048, 10000][i]}
												value={Number.isNaN(d[k]) ? "" : d[k]}
												onChange={(e) => patch({ [k]: e.target.valueAsNumber })}
											/>
										</label>
									),
								)}
							</div>
						</fieldset>
						<div className="mt-5 flex flex-wrap gap-2">
							<Button
								disabled={!data.editable || busy || !valid}
								variant="outline"
								onClick={() => save("draft")}
							>
								<Save size={16} />
								Save draft
							</Button>
							<Button
								disabled={!data.editable || busy || !valid}
								onClick={() => save("publish")}
							>
								Publish
								<ArrowUpRight size={16} />
							</Button>
						</div>
						<p role="status" className="mt-4 text-xs leading-relaxed">
							{!data.editable
								? "View only. Ask an administrator to edit."
								: !valid
									? "Enter a name, 10+ instruction characters, 1–900 seconds, 1–2048 tokens and 0–10000 cents."
									: note ||
										"Saving replaces your private draft for this workspace."}
						</p>
					</Card>
					{draft.agent_id && (
						<Card>
							<h2 className="mb-3 flex items-center gap-2 text-base font-semibold text-white">
								<History size={18} />
								Revision history
							</h2>
							{revisions.isError && (
								<Button onClick={() => revisions.refetch()}>
									Reload history
								</Button>
							)}
							{revisions.data?.map((v) => (
								<div
									key={v.revision}
									className="flex flex-wrap items-center justify-between gap-2 py-1"
								>
									<span>
										v{v.revision} · {v.definition.seconds}s
									</span>
									{v.revision < draft.expected_revision ? (
										<Button
											variant="outline"
											disabled={busy || !data.editable}
											onClick={() => {
												load({ ...draft, definition: v.definition });
												notify("Review and publish to restore this version.");
											}}
										>
											Restore v{v.revision}
										</Button>
									) : (
										"Published"
									)}
								</div>
							))}
						</Card>
					)}
				</div>
			</div>
		</>
	);
}
type Line = { key: string; role: "user" | "assistant"; content: string };
function Preview({ id, d }: { id: string; d: Def }) {
	const [question, ask] = useState("");
	const [lines, show] = useState<Line[]>([]);
	const [error, report] = useState(false);
	const [busy, setBusy] = useState(false);
	async function send() {
		if (!question.trim() || busy) return;
		setBusy(true);
		report(false);
		const messages: Line[] = [
			...lines.slice(-6),
			{ key: crypto.randomUUID(), role: "user", content: question.trim() },
		];
		try {
			const r = await post<{ reply: string }>("preview", id, {
				definition: d,
				messages: messages.map(({ role, content }) => ({ role, content })),
			});
			show([
				...messages,
				{ key: crypto.randomUUID(), role: "assistant", content: r.reply },
			]);
			ask("");
		} catch {
			report(true);
		} finally {
			setBusy(false);
		}
	}
	return (
		<Card className="mt-5 min-w-0">
			<h2 className="flex items-center gap-2 text-lg font-semibold text-white">
				<Bot className="text-violet-300" />
				Test chat
			</h2>
			<p className="mt-2 text-xs leading-relaxed">
				Local preview · No tools, memory or external actions. Editing settings
				resets this chat.
			</p>
			<section
				aria-label="Preview transcript"
				aria-live="polite"
				className="mt-3 max-h-72 space-y-3 overflow-auto wrap-anywhere"
			>
				{lines.map((m) => (
					<p
						key={m.key}
						className="whitespace-pre-wrap rounded-xl bg-sidebar p-3 leading-relaxed"
					>
						<strong className="mb-2 block text-violet-300">
							{m.role === "user" ? "You" : d.name}
						</strong>
						{m.content}
					</p>
				))}
			</section>
			{error && (
				<p role="alert" className="my-3 text-rose-300">
					No response. Check Ollama and the time limit, then retry.
				</p>
			)}
			<form
				onSubmit={(e) => {
					e.preventDefault();
					void send();
				}}
				className="mt-4 flex flex-wrap items-end gap-2"
			>
				<input
					aria-label="Preview message"
					className={`${input} flex-1 basis-48`}
					value={question}
					disabled={busy}
					onChange={(e) => ask(e.target.value)}
					placeholder="Ask your agent…"
					maxLength={4000}
				/>
				<Button disabled={!question.trim() || busy}>
					{busy ? "Testing…" : "Test agent"}
				</Button>
			</form>
		</Card>
	);
}
