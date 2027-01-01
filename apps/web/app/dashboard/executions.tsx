"use client";
import { useState, useEffect, useCallback } from "react";
import { post, type Props } from "./project-request";
import { Play, CirclePause } from "lucide-react";
type Run = {
	id: string;
	revision: number;
	status: string;
	decided: boolean;
	pending: string | null;
	preview: string | null;
	files: string[] | null;
	outputs: Record<string, { text: string; kind: string; port: string }>;
};
const button =
	"rounded-lg border border-slate-600 px-3 py-2 text-xs font-semibold min-h-10 disabled:opacity-50";
export function Executions({
	scope,
	revision,
	disabled,
}: {
	scope: Props;
	revision: number;
	disabled: boolean;
}) {
	const [runs, show] = useState<Run[]>([]);
	const [busy, wait] = useState(false);
	const [message, report] = useState("");
	const [offline, warn] = useState(false);
	const load = useCallback(async () => {
		try {
			show(await post<Run[]>(scope, "executions"));
			warn(false);
		} catch {
			warn(true);
		}
	}, [scope]);
	const current = runs[0];
	const active =
		current && ["queued", "waiting", "running"].includes(current.status);
	useEffect(() => {
		load();
		const timer = setInterval(load, active ? 2000 : 15000);
		return () => clearInterval(timer);
	}, [load, active]);
	async function act(approved?: boolean) {
		wait(true);
		report("");
		try {
			if (approved === undefined)
				await post(scope, "execute-workflow", { revision });
			else
				await post(scope, "vote", {
					execution_id: current.id,
					node: current.pending,
					approved,
				});
		} catch (e) {
			report(e instanceof Error ? e.message : "Could not apply action.");
		} finally {
			await load();
			wait(false);
		}
	}
	return (
		<section
			aria-label="Execution history"
			className="mb-5 space-y-3 border-b border-slate-700 pb-5 text-xs wrap-anywhere"
		>
			{scope.editable && (
				<button
					disabled={disabled || busy || active || offline}
					className={`${button} flex w-full items-center justify-center gap-2 bg-violet-600 text-white`}
					type="button"
					onClick={() => act()}
				>
					<Play size={15} />
					Run saved version
				</button>
			)}
			{offline && <span>Run history unavailable. Retrying…</span>}
			{message && (
				<p role="alert" className="text-amber-200">
					{message}
				</p>
			)}
			{runs.map((run, i) => (
				<article
					key={run.id}
					className="space-y-2 rounded-xl border border-slate-700 bg-[#0a0f1b] p-3"
				>
					<div className="flex flex-wrap items-center justify-between gap-1">
						<strong>
							v{run.revision} · {run.id.slice(0, 6)}
						</strong>
						<span className="text-cyan-200">{run.status}</span>
					</div>
					{run.status === "queued" && <p>Waiting for a Temporal worker.</p>}
					{!i && run.status === "waiting" && (
						<div className="space-y-3">
							<p className="flex items-center gap-2 font-semibold text-amber-200">
								<CirclePause size={16} />
								Approval needed
							</p>
							<pre className="max-h-56 overflow-auto whitespace-pre-wrap rounded-lg bg-slate-800 p-2 font-sans">
								{run.preview}
							</pre>
							<p className="leading-relaxed">
								Approval resumes this version and permits connected project file
								saves. Rejection stops the run.
							</p>
							{run.decided ? (
								<p>Decision recorded</p>
							) : (
								scope.editable && (
									<div className="flex flex-wrap gap-2">
										{[true, false].map((approved) => (
											<button
												key={String(approved)}
												disabled={busy || offline}
												type="button"
												className={`${button} ${approved ? "bg-violet-600" : "text-rose-200"}`}
												onClick={() => act(approved)}
											>
												{approved ? "Approve" : "Reject"}
											</button>
										))}
									</div>
								)
							)}
						</div>
					)}
					<details>
						<summary className="cursor-pointer text-slate-300">
							{Object.keys(run.outputs).length} steps recorded
						</summary>
						{Object.entries(run.outputs).map(([id, o]) => (
							<div className="mt-2" key={id}>
								<strong>
									{o.kind} · {o.port}
								</strong>
								<p className="whitespace-pre-wrap text-slate-400">{o.text}</p>
								{run.files?.includes(id) && (
									<a
										className="text-cyan-200 underline"
										download={`output-${id}.txt`}
										href={`data:text/plain;charset=utf-8,${encodeURIComponent(o.text)}`}
									>
										Download text
									</a>
								)}
							</div>
						))}
					</details>
				</article>
			))}
		</section>
	);
}
