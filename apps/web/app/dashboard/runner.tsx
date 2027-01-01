"use client";
import { useEffect, useState } from "react";
import { Play } from "lucide-react";
import { post, type Props } from "./project-request";
type Job = {
	id: string;
	revision: number;
	state: string;
	output: string;
	truncated: boolean;
	exit_code: number | null;
	approved_at: string;
};
export function Runner({
	id,
	pid,
	editable,
	path,
	revision,
	blocked,
}: Props & { path: string; revision: number; blocked: boolean }) {
	const [rows, list] = useState<Job[]>([]);
	const [error, report] = useState("");
	const [sending, send] = useState(false);
	const [review, approve] = useState(false);
	const [refresh, reload] = useState(0);
	const [older, select] = useState("");
	const active = rows.some((j) => ["queued", "running"].includes(j.state));
	const job = rows.find((j) => j.id === older) ?? rows[0];
	useEffect(() => {
		let current = true;
		if (refresh) report("");
		let timer: ReturnType<typeof setTimeout>;
		async function load() {
			try {
				const data = await post<Job[]>({ id, pid, editable }, "code-results", {
					path,
				});
				if (!current) return;
				list(data);
				if (data.some((j) => ["queued", "running"].includes(j.state)))
					timer = setTimeout(load, 800);
			} catch {
				if (current) report("Could not load results.");
			}
		}
		load();
		return () => {
			current = false;
			clearTimeout(timer);
		};
	}, [id, pid, path, editable, refresh]);
	async function submit() {
		send(true);
		report("");
		try {
			await post({ id, pid, editable }, "run-code", {
				path,
				revision,
				approved: true,
				request_id: crypto.randomUUID(),
			});
			select("");
			reload((n) => n + 1);
		} catch (err) {
			report(err instanceof Error ? err.message : "Approval failed.");
		} finally {
			send(false);
			approve(false);
		}
	}
	return (
		<section className="mt-6 border-t border-slate-700 pt-4 space-y-3">
			<h2 className="font-semibold flex gap-2 items-center">
				<Play size={14} className="text-teal-300" />
				Python sandbox
			</h2>
			<p className="text-xs text-slate-300">
				One file · offline · 4 s · 128 MiB · ½ CPU · 16 KiB output
			</p>
			{blocked ? (
				<p className="text-xs">Approve a nonempty file before running.</p>
			) : (
				<>
					<label className="flex items-start gap-2 text-xs break-all">
						<input
							type="checkbox"
							disabled={sending || active}
							checked={review}
							onChange={(e) => approve(e.target.checked)}
						/>
						I approve running {path} v{revision} once
					</label>
					<button
						type="button"
						className="rounded-lg bg-violet-600 w-full py-2 disabled:opacity-50"
						disabled={!review || active || sending}
						onClick={submit}
					>
						Run approved revision
					</button>
				</>
			)}
			{error && (
				<div role="alert">
					{error}
					<button
						type="button"
						className="underline ml-2"
						onClick={() => {
							report("");
							reload((n) => n + 1);
						}}
					>
						Refresh
					</button>
				</div>
			)}
			{job && (
				<div className="bg-slate-950 rounded-lg p-3 space-y-2 text-xs">
					<select
						aria-label="Recent runs"
						className="w-full bg-slate-900 rounded p-2"
						value={job.id}
						onChange={(e) => select(e.target.value)}
					>
						{rows.map((r) => (
							<option key={r.id} value={r.id}>
								v{r.revision} · {new Date(r.approved_at).toLocaleTimeString()}
							</option>
						))}
					</select>
					<p
						role="status"
						className={
							job.state === "passed" ? "text-teal-300" : "text-amber-200"
						}
					>
						{job.state === "unavailable" ? "Isolation unavailable" : job.state}
						{job.exit_code !== null ? ` · exit ${job.exit_code}` : ""}
					</p>
					{job.state === "unavailable" && (
						<p>Check the sandbox worker and image. No host fallback.</p>
					)}
					{job.output && (
						<pre className="max-h-52 overflow-auto whitespace-pre-wrap break-all">
							{job.output}
						</pre>
					)}
					{job.truncated && <p>Output truncated at 16 KiB.</p>}
				</div>
			)}
		</section>
	);
}
