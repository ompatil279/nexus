"use client";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { GitBranch, Plus, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";

type Task = {
	key: string;
	owner: string;
	title: string;
	output: string;
	criteria: string;
	needs: string[];
	cap: number;
};
type Plan = { goal: string; tasks: Task[]; budget: number };
type Saved = {
	plan: Plan | null;
	roles: string[];
	revision: number;
	accepted: boolean;
};
type Props = { id: string; pid: string; editable: boolean };
const field =
	"mt-1 block min-h-11 min-w-0 w-full rounded-xl border border-border bg-sidebar p-3 text-sm text-white";
async function post<T>(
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
export function Planner(props: Props) {
	const q = useQuery({
		queryKey: ["plan", props.id, props.pid],
		queryFn: () => post<Saved>(props, "plan"),
	});
	return (
		<Card className="mb-6 min-w-0 text-sm text-slate-300">
			<h2 className="mb-4 flex items-center gap-2 text-xl font-semibold text-white">
				<GitBranch className="text-violet-300" />
				Task plan
			</h2>
			{q.data ? (
				<Edit {...props} initial={q.data} />
			) : q.isError ? (
				<Button onClick={() => q.refetch()}>Reload plan</Button>
			) : (
				"Loading plan…"
			)}
		</Card>
	);
}
function Edit(props: Props & { initial: Saved }) {
	const { editable, initial } = props;
	const [plan, set] = useState(initial.plan);
	const [goal, write] = useState(initial.plan?.goal ?? "");
	const [method, choose] = useState("rules");
	const [revision, bump] = useState(initial.revision);
	const [accepted, approve] = useState(initial.accepted);
	const [dirty, mark] = useState(false);
	const [busy, wait] = useState(false);
	const [error, report] = useState("");
	function update(p: Plan) {
		set(p);
		mark(true);
		report("");
	}
	async function submit(action: "generate-plan" | "save-plan" | "accept-plan") {
		wait(true);
		report("");
		try {
			if (action === "generate-plan") {
				update(await post<Plan>(props, action, { goal, method }));
			} else if (action === "save-plan") {
				const saved = await post<Saved>(props, action, { revision, plan });
				bump(saved.revision);
				approve(false);
				mark(false);
			} else {
				await post(props, action, { revision });
				approve(true);
			}
		} catch (e) {
			report(e instanceof Error ? e.message : "Unable to update plan.");
		} finally {
			wait(false);
		}
	}
	const tasks = plan?.tasks ?? [];
	const keys = tasks.map((t) => t.key);
	function patch(key: string, fields: Partial<Task>) {
		if (plan)
			update({
				...plan,
				tasks: tasks.map((t) => (t.key === key ? { ...t, ...fields } : t)),
			});
	}
	const total = tasks.reduce((n, t) => n + t.cap, 0);
	if (!editable && !plan) return <p>No saved plan.</p>;
	return (
		<fieldset disabled={busy || !editable} className="min-w-0">
			{editable && (
				<div className="mb-5 flex flex-wrap items-end gap-3">
					<label className="min-w-0 flex-1 basis-80">
						Project goal
						<textarea
							className={field}
							rows={2}
							placeholder="Describe the outcome and deliverables…"
							value={goal}
							onChange={(e) => write(e.target.value)}
							maxLength={2000}
						/>
					</label>
					<label>
						Planner
						<select
							className={field}
							value={method}
							onChange={(e) => choose(e.target.value)}
						>
							<option value="rules">Offline rules</option>
							<option value="ollama">Local AI</option>
						</select>
					</label>
					<Button
						variant="outline"
						disabled={goal.trim().length < 8}
						onClick={() => submit("generate-plan")}
					>
						{plan ? "Replace draft" : "Generate plan"}
					</Button>
				</div>
			)}
			{plan && (
				<>
					<p className="mb-4 wrap-anywhere text-base font-medium text-white">
						{plan.goal}
					</p>
					<div className="mb-4 flex flex-wrap items-center justify-between gap-3">
						<span
							className="rounded-full bg-violet-500/15 px-3 py-2 text-violet-200"
							role="status"
						>
							{dirty
								? "Unsaved draft"
								: `v${revision} · ${accepted ? "Accepted" : "Awaiting acceptance"}`}
						</span>
						<span>
							{tasks.length} tasks · {total}¢ allocated
						</span>
						<label className="flex items-center gap-3">
							Plan budget (US cents)
							<input
								className={`${field} max-w-24`}
								type="number"
								min="0"
								max="100000"
								value={plan.budget}
								onChange={(e) =>
									update({ ...plan, budget: Number(e.target.value) })
								}
							/>
						</label>
					</div>
					<div className="space-y-2">
						{tasks.map((t) => (
							<details
								className="rounded-xl border border-border bg-sidebar p-3"
								key={t.key}
							>
								<summary className="cursor-pointer">
									<span className="mr-2 font-mono text-violet-300">
										{t.key}
									</span>
									<span className="font-medium wrap-anywhere text-white">
										{t.title || "New task"}
									</span>
									<span className="mt-1 block pl-5 text-xs leading-5 text-slate-300">
										{t.owner} ·{" "}
										{t.needs.length
											? `After ${t.needs.join(", ")}`
											: "No prerequisites"}{" "}
										· {t.cap}¢
									</span>
								</summary>
								<div className="mt-4 grid gap-3 md:grid-cols-2">
									{(["title", "output", "criteria"] as const).map((k) => (
										<label key={k}>
											{k === "title"
												? "Task title"
												: k === "output"
													? "Output"
													: "Completion criteria"}
											<input
												maxLength={240}
												className={field}
												value={t[k]}
												onChange={(e) => patch(t.key, { [k]: e.target.value })}
											/>
										</label>
									))}
									<label>
										Owner role
										<select
											className={field}
											value={t.owner}
											onChange={(e) => patch(t.key, { owner: e.target.value })}
										>
											{initial.roles.map((role) => (
												<option key={role}>{role}</option>
											))}
										</select>
									</label>
									<label>
										Cost cap (US cents)
										<input
											className={field}
											type="number"
											min="0"
											max="100000"
											value={t.cap}
											onChange={(e) =>
												patch(t.key, { cap: Number(e.target.value) })
											}
										/>
									</label>
									<fieldset>
										<legend>Dependencies</legend>
										<div className="flex flex-wrap gap-3">
											{keys
												.filter((k) => k !== t.key)
												.map((k) => (
													<label className="flex min-h-11 gap-1" key={k}>
														<input
															type="checkbox"
															checked={t.needs.includes(k)}
															onChange={(e) =>
																patch(t.key, {
																	needs: e.target.checked
																		? [...t.needs, k]
																		: t.needs.filter((n) => n !== k),
																})
															}
														/>
														<span className="self-center">{k}</span>
													</label>
												))}
										</div>
									</fieldset>
								</div>
								<Button
									variant="outline"
									disabled={
										tasks.length === 1 ||
										tasks.some((other) => other.needs.includes(t.key))
									}
									onClick={() =>
										update({
											...plan,
											tasks: tasks.filter((other) => other.key !== t.key),
										})
									}
								>
									<Trash2 size={14} />
									Remove task
								</Button>
							</details>
						))}
					</div>
					{editable && (
						<div className="mt-5 flex flex-wrap gap-3">
							<Button
								variant="outline"
								disabled={tasks.length >= 24}
								onClick={() => {
									const key = Array.from(
										{ length: 25 },
										(_, i) => `T${String(i + 1).padStart(2, "0")}`,
									).find((k) => !keys.includes(k));
									if (key)
										update({
											...plan,
											tasks: [
												...tasks,
												{
													key,
													owner: initial.roles[0],
													needs: [],
													title: "",
													criteria: "",
													output: "",
													cap: 0,
												},
											],
										});
								}}
							>
								<Plus size={16} />
								Add task
							</Button>
							<Button
								variant="outline"
								disabled={!dirty}
								onClick={() => submit("save-plan")}
							>
								Save plan
							</Button>
							<Button
								disabled={dirty || accepted || !revision}
								onClick={() => submit("accept-plan")}
							>
								Accept plan
							</Button>
						</div>
					)}
					<p className="mt-3 text-xs">
						Acceptance applies to the saved version. Execution requires a
						separate action.
					</p>
				</>
			)}
			{busy && <p role="status">Updating plan…</p>}
			{error && (
				<p role="alert" className="mt-3 text-rose-300">
					{error}
				</p>
			)}
		</fieldset>
	);
}
