"use client";
import { useState, useCallback, useEffect } from "react";
import { CalendarClock } from "lucide-react";
import { post, type Props } from "./project-request";
type Row = {
	id: string;
	revision: number;
	cron: string;
	zone: string;
	missed: string;
	next_at: string;
	paused: boolean;
	history: { due: string; result: string; execution_id?: string }[];
};
const field =
	"mb-3 mt-1 w-full rounded-lg border border-slate-700 bg-slate-950 px-2 py-3 text-slate-100";
const action =
	"min-h-10 rounded-lg border border-slate-700 px-3 py-2 text-xs font-medium disabled:opacity-50";
function local(s: string, zone: string) {
	try {
		return new Date(s).toLocaleString("en-GB", {
			timeZone: zone,
			day: "2-digit",
			month: "short",
			year: "numeric",
			hour: "2-digit",
			minute: "2-digit",
			timeZoneName: "shortOffset",
		});
	} catch {
		return new Date(s).toISOString();
	}
}
export function Schedules({
	scope,
	revision,
	disabled,
}: {
	scope: Props;
	revision: number;
	disabled: boolean;
}) {
	const [rows, list] = useState<Row[]>([]);
	const [cron, setCron] = useState("0 0 * * *");
	const [zone, setZone] = useState("Asia/Kolkata");
	const [missed, policy] = useState("skip");
	const [dates, preview] = useState<string[]>([]);
	const [message, report] = useState("");
	const [busy, wait] = useState(false);
	const [open, toggle] = useState(false);
	const load = useCallback(async () => {
		try {
			list(await post<Row[]>(scope, "schedules"));
		} catch {
			report("Cannot load schedules. Reopen to retry.");
		}
	}, [scope]);
	useEffect(() => {
		if (!open) return;
		load();
		const t = setInterval(load, 15000);
		return () => clearInterval(t);
	}, [open, load]);
	async function submit(row?: Row) {
		wait(true);
		report("");
		try {
			if (row)
				await post(scope, "pause-schedule", {
					id: row.id,
					paused: !row.paused,
				});
			else {
				const data = { revision, zone, cron, missed };
				if (!dates.length) {
					preview(await post<string[]>(scope, "preview-schedule", data));
					return;
				}
				await post(scope, "new-schedule", data);
				preview([]);
				report("Schedule saved.");
			}
			await load();
		} catch (e) {
			report(e instanceof Error ? e.message : "Unable to save. Try again.");
		} finally {
			wait(false);
		}
	}
	return (
		<section
			aria-label="Scheduled automation"
			className="mb-5 text-xs wrap-anywhere"
		>
			<button
				type="button"
				className={`${action} flex w-full items-center justify-center gap-2 bg-slate-800`}
				aria-expanded={open}
				onClick={() => toggle(!open)}
			>
				<CalendarClock size={16} />
				Schedules
			</button>
			{open && (
				<div className="mt-4 space-y-3">
					{scope.editable && (
						<fieldset disabled={busy || disabled}>
							<legend className="mb-3 font-semibold text-white">
								Schedule version {revision}
							</legend>
							<label>
								Cron expression
								<input
									value={cron}
									className={field}
									onChange={(e) => {
										setCron(e.target.value);
										preview([]);
									}}
								/>
							</label>
							<label>
								Time zone
								<input
									value={zone}
									className={field}
									onChange={(e) => {
										setZone(e.target.value);
										preview([]);
									}}
								/>
							</label>
							<label>
								Missed runs
								<select
									className={field}
									value={missed}
									onChange={(e) => {
										policy(e.target.value);
										preview([]);
									}}
								>
									<option value="skip">Skip late runs</option>
									<option value="once">Catch up once</option>
								</select>
							</label>
							<p className="mb-3 leading-relaxed text-slate-400">
								Skip missing local times. Run repeated times once. Active runs
								block overlaps. Pausing skips future starts until resumed.
							</p>
							{dates.length > 0 && (
								<div className="mb-3 space-y-1 rounded-xl bg-slate-950 p-3 text-cyan-200">
									<strong>Next three starts</strong>
									{dates.map((d) => (
										<p key={d}>{local(d, zone)}</p>
									))}
								</div>
							)}
							<button
								type="button"
								className={`${action} w-full bg-violet-600 text-white`}
								onClick={() => submit()}
							>
								{dates.length ? "Create schedule" : "Preview starts"}
							</button>
						</fieldset>
					)}
					<p role="status">{message}</p>
					{rows.map((row) => (
						<article
							className="space-y-2 rounded-xl border border-slate-700 p-3"
							key={row.id}
						>
							<div className="flex justify-between">
								<strong>v{row.revision}</strong>
								<span className="text-cyan-200">
									{row.paused ? "Paused" : "Active"}
								</span>
							</div>
							<p>
								{row.cron} · {row.zone}
							</p>
							<p>
								{row.missed === "once" ? "Catch up once" : "Skip late runs"}
							</p>
							{!row.paused && <p>Next · {local(row.next_at, row.zone)}</p>}
							{scope.editable && (
								<button
									type="button"
									className={action}
									disabled={busy}
									onClick={() => submit(row)}
								>
									{row.paused ? "Resume" : "Pause"}
								</button>
							)}
							<details>
								<summary className="cursor-pointer">Recent starts</summary>
								{row.history.length === 0
									? "No starts yet."
									: row.history.map((t) => (
											<p key={t.due} className="mt-2">
												{local(t.due, row.zone)} · {t.result}{" "}
												{t.execution_id?.slice(0, 6)}
											</p>
										))}
							</details>
						</article>
					))}
				</div>
			)}
		</section>
	);
}
