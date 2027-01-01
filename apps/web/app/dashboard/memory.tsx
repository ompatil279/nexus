"use client";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Brain, ChevronDown } from "lucide-react";
import { Button } from "@/components/ui/button";
import { post } from "./project-request";

type Item = {
	id: string;
	mine: boolean;
	kind: string;
	content: string;
	revision: number;
	source_name?: string;
	source_id?: string;
	agent_name?: string;
	expires_at: string;
};
type Option = { id: string; name: string; state?: string };
type Choice = Record<string, number>;
const labels: Record<string, string> = {
	preference: "Workspace preference",
	session: "This session",
	project: "Project note",
	episodic: "Past outcome",
	semantic: "Fact",
	procedural: "Procedure",
	agent: "Agent note",
	organization: "Shared workspace policy",
};
const field =
	"mt-1 min-h-11 w-full rounded-xl bg-sidebar p-3 text-sm text-white border border-border";
export function Memory({
	id,
	pid,
	chosen,
	choose,
}: {
	id: string;
	pid: string;
	chosen: Choice;
	choose: (choice: Choice) => void;
}) {
	const [open, toggle] = useState(false);
	const [kind, change] = useState("preference");
	const [content, write] = useState("");
	const [consent, agree] = useState(false);
	const [days, expire] = useState(30);
	const [source, link] = useState("");
	const [agent, assign] = useState("");
	const [editing, edit] = useState<Item>();
	const [removing, remove] = useState("");
	const [busy, wait] = useState(false);
	const [message, report] = useState("");
	const scope = { id, pid, editable: false };
	const q = useQuery({
		queryKey: ["memories", id, pid],
		enabled: open,
		refetchInterval: open ? 30000 : false,
		queryFn: () => post<{ items: Item[]; agents: Option[] }>(scope, "memories"),
	});
	const sources = useQuery({
		queryKey: ["memory-sources", id, pid],
		enabled: open,
		queryFn: () => post<Option[]>(scope, "sources"),
	});
	const roles = useQuery({
		queryKey: ["spaces"],
		enabled: open,
		queryFn: async () => {
			const r = await fetch("/api/auth/workspaces");
			if (!r.ok) throw Error();
			return (await r.json()) as { id: string; role: string }[];
		},
	});
	const admin = roles.data?.some((w) => w.id === id && w.role !== "member");
	const count = Object.keys(chosen).length;
	function reset() {
		edit(undefined);
		agree(false);
		write("");
		link("");
		assign("");
		change("preference");
		remove("");
		expire(30);
	}
	async function submit(forget?: Item) {
		wait(true);
		report("");
		try {
			if (forget)
				await post(scope, "forget", {
					id: forget.id,
					revision: forget.revision,
				});
			else if (editing)
				await post(scope, "correct-memory", {
					id: editing.id,
					revision: editing.revision,
					content,
					consent,
				});
			else
				await post(scope, "remember", {
					kind,
					content,
					consent,
					source_id: source || null,
					agent_id: agent || null,
					days,
				});
			reset();
			choose({});
			report(
				forget
					? "Memory removed."
					: editing
						? "Correction saved."
						: "Memory saved.",
			);
		} catch {
			report(
				"Memory unavailable or changed. Review the latest entries and try again.",
			);
			choose({});
		} finally {
			await q.refetch();
			wait(false);
		}
	}
	return (
		<section
			aria-label="Memory controls"
			className="my-4 rounded-2xl border border-border bg-sidebar/50 text-sm text-slate-300"
		>
			<button
				type="button"
				className="flex min-h-12 w-full items-center gap-2 p-4 text-left"
				aria-expanded={open}
				onClick={() => toggle(!open)}
			>
				<Brain size={19} className="text-violet-300" />
				<strong className="text-white">Memory</strong>
				<span className="ml-auto text-xs text-cyan-200">
					{count ? `${count} selected` : "Off for this message"}
				</span>
				<ChevronDown size={16} />
			</button>
			{open && (
				<div className="px-4 pb-4">
					<p>
						Choose up to five notes for the next message. Forgetting removes the
						saved note. Previous chat replies stay in history.
					</p>
					{q.isError ? (
						<Button onClick={() => q.refetch()}>Reload memory</Button>
					) : q.data?.items.length === 0 ? (
						<p className="my-4 text-slate-400">No saved notes here.</p>
					) : null}
					<ul>
						{q.data?.items.map((m) => (
							<li
								key={m.id}
								className="my-3 rounded-xl border border-border bg-card p-4"
							>
								<label className="flex items-start gap-3">
									<input
										className="mt-1 size-4 shrink-0"
										type="checkbox"
										checked={chosen[m.id] === m.revision}
										disabled={count >= 5 && !chosen[m.id]}
										onChange={(e) => {
											const next = { ...chosen };
											if (e.target.checked) next[m.id] = m.revision;
											else delete next[m.id];
											choose(next);
										}}
									/>
									<span className="min-w-0 wrap-anywhere">
										<span className="block text-xs text-violet-200">
											{labels[m.kind]} · v{m.revision}
										</span>
										<strong className="my-1 block text-white">
											{m.content}
										</strong>
										<span className="text-xs">
											Expires {new Date(m.expires_at).toLocaleString()}
											{m.agent_name && ` · ${m.agent_name}`}
										</span>
									</span>
								</label>
								{m.source_id && (
									<a
										className="block py-2 text-cyan-300 underline wrap-anywhere"
										href={`#source-${m.source_id}`}
									>
										{m.source_name}
									</a>
								)}
								{(m.mine || admin) && (
									<div className="mt-2 flex flex-wrap gap-2">
										{removing === m.id ? (
											<>
												<Button disabled={busy} onClick={() => submit(m)}>
													Confirm forget
												</Button>
												<Button variant="outline" onClick={() => remove("")}>
													Keep
												</Button>
											</>
										) : (
											<>
												{(m.kind !== "organization" || admin) && (
													<Button
														disabled={busy}
														variant="outline"
														onClick={() => {
															reset();
															edit(m);
															write(m.content);
															change(m.kind);
														}}
													>
														Correct
													</Button>
												)}
												<Button
													disabled={busy}
													variant="outline"
													onClick={() => remove(m.id)}
												>
													Forget
												</Button>
											</>
										)}
									</div>
								)}
							</li>
						))}
					</ul>
					<form
						className="mt-5 grid gap-3 border-t border-border pt-4"
						onSubmit={(e) => {
							e.preventDefault();
							void submit();
						}}
					>
						<h3 className="font-semibold text-white">
							{editing ? "Correct a note" : "Save a note"}
						</h3>
						{!editing && (
							<div className="grid gap-3 sm:grid-cols-2">
								<label>
									Memory type
									<select
										value={kind}
										className={field}
										onChange={(e) => {
											change(e.target.value);
											agree(false);
											link("");
											assign("");
										}}
									>
										{Object.entries(labels)
											.filter(([k]) => k !== "organization" || admin)
											.map(([k, label]) => (
												<option key={k} value={k}>
													{label}
												</option>
											))}
									</select>
								</label>
								{kind !== "session" && (
									<label>
										Days to keep
										<input
											className={field}
											type="number"
											min={1}
											max={365}
											required
											value={days}
											onChange={(e) => expire(Number(e.target.value))}
										/>
									</label>
								)}
								{kind === "agent" && (
									<label>
										Published agent
										<select
											className={field}
											required
											value={agent}
											onChange={(e) => assign(e.target.value)}
										>
											<option value="">Choose an agent</option>
											{q.data?.agents.map((a) => (
												<option key={a.id} value={a.id}>
													{a.name}
												</option>
											))}
										</select>
									</label>
								)}
								{!["preference", "organization"].includes(kind) && (
									<label>
										Source document
										<select
											className={field}
											value={source}
											onChange={(e) => link(e.target.value)}
										>
											<option value="">Personal entry</option>
											{sources.data
												?.filter((s) => s.state === "ready")
												.map((s) => (
													<option key={s.id} value={s.id}>
														{s.name}
													</option>
												))}
										</select>
									</label>
								)}
							</div>
						)}
						<label>
							Note
							<textarea
								className={field}
								value={content}
								onChange={(e) => write(e.target.value)}
								required
								maxLength={600}
							/>
						</label>
						<label className="flex items-start gap-2">
							<input
								className="mt-1 size-4 shrink-0"
								type="checkbox"
								required
								checked={consent}
								onChange={(e) => agree(e.target.checked)}
							/>
							{kind === "organization"
								? "Share this policy with everyone in this workspace."
								: kind === "session"
									? "Keep this note until sign-out or session expiry."
									: "Save this private note until it expires or I forget it."}
						</label>
						<div className="flex flex-wrap gap-2">
							<Button disabled={busy || !consent || !content.trim()}>
								{editing ? "Save correction" : "Save memory"}
							</Button>
							{editing && (
								<Button variant="outline" type="button" onClick={reset}>
									Cancel
								</Button>
							)}
						</div>
						<p role="status">{message}</p>
					</form>
				</div>
			)}
		</section>
	);
}
