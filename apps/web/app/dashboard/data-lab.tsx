"use client";
import { useState, useEffect, useCallback } from "react";
import { ArrowLeft, ChartColumn, FlaskConical } from "lucide-react";
import { post } from "./project-request";
type Field = {
	name: string;
	kind: string;
	distinct: number;
	missing: number;
	low?: number;
	high?: number;
	bins?: number[];
	median?: number;
	top?: [string, number][];
};
type Profile = {
	columns: Field[];
	count: number;
	duplicates: number;
	fingerprint: string;
};
type Trial = {
	fingerprint: string;
	created_at: string;
	result: {
		run: string;
		seed: number;
		target: string;
		features: string[];
		medians: number[];
		model: string;
		train: number[];
		test: number[];
		excluded: number;
		metric: string;
		score: number;
	};
};
const panel = "rounded-2xl border border-slate-700 bg-[#121b2c] p-5";
const input = "w-full rounded-lg border border-slate-700 bg-[#080f1e] p-3";
function Distribution({ column }: { column: Field }) {
	const counts = column.bins ?? column.top?.map((p) => p[1]) ?? [];
	const peak = Math.max(1, ...counts);
	return (
		<div className="mt-4">
			<div className="flex h-24 items-end gap-2">
				{counts
					.map((v, i) => ({
						name: column.bins ? `Bin ${i + 1}` : column.top?.[i][0],
						v,
					}))
					.map((row) => (
						<div
							key={row.name}
							title={`${row.name} · ${row.v}`}
							className="flex h-full flex-1 flex-col justify-end gap-1 text-center text-xs text-slate-400"
						>
							<span>{row.v}</span>
							<div
								className="rounded-t bg-cyan-300"
								style={{ height: `${(row.v * 70) / peak}%` }}
							/>
						</div>
					))}
			</div>
			<p className="mt-2 text-xs text-slate-400">
				{column.bins
					? `Range ${column.low}–${column.high} · Median ${column.median}`
					: column.top?.map(([label, n]) => `${label} (${n})`).join(" · ")}
			</p>
		</div>
	);
}
export function DataLab({ id, pid }: { id: string; pid: string }) {
	const [data, load] = useState<Profile>();
	const [payload, store] = useState({ payload: "", format: "" });
	const [history, list] = useState<Trial[]>([]);
	const [busy, wait] = useState(false);
	const [mode, model] = useState("regression");
	const [target, select] = useState("");
	const [features, choose] = useState<string[]>([]);
	const [error, report] = useState("");
	const [write, permit] = useState(false);
	const scope = { id, pid, editable: write };
	const refresh = useCallback(async () => {
		list(await post<Trial[]>({ id, pid, editable: false }, "evaluations"));
	}, [id, pid]);
	useEffect(() => {
		refresh().catch(() => report("History unavailable."));
		fetch("/api/auth/workspaces")
			.then((r) => r.json())
			.then((rows) =>
				permit(
					rows.some(
						(w: { id: string; role: string }) =>
							w.id === id && w.role !== "member",
					),
				),
			)
			.catch(() => report("Check workspace access."));
	}, [id, refresh]);
	async function inspect(file: File) {
		wait(true);
		report("");
		load(undefined);
		choose([]);
		select("");
		try {
			if (file.size > 524288 || !file.name.match(/\.(csv|xlsx)$/i))
				throw Error("Choose a CSV or XLSX up to 512 KiB.");
			const bytes = new Uint8Array(await file.arrayBuffer());
			let s = "";
			for (const v of bytes) s += String.fromCharCode(v);
			const raw = {
				payload: btoa(s),
				format: file.name.toLowerCase().endsWith(".csv") ? "csv" : "xlsx",
			};
			const p = await post<Profile>(scope, "profile-data", raw);
			store(raw);
			load(p);
		} catch (e) {
			report(e instanceof Error ? e.message : "Could not read file.");
		} finally {
			wait(false);
		}
	}
	async function train() {
		wait(true);
		report("");
		try {
			await post(scope, "evaluate", { ...payload, target, features, mode });
			await refresh();
		} catch (e) {
			report(e instanceof Error ? e.message : "Evaluation failed.");
		} finally {
			wait(false);
		}
	}
	return (
		<main className="min-h-dvh bg-[#090f1c] p-4 text-sm text-slate-200 md:p-8">
			<div className="mx-auto max-w-6xl space-y-6 wrap-anywhere">
				<a
					className="inline-flex items-center gap-2"
					href={`/dashboard/${id}/projects/${pid}`}
				>
					<ArrowLeft size={16} /> Project
				</a>
				<h1 className="flex items-center gap-3 text-2xl font-semibold">
					<FlaskConical className="text-violet-300" /> AI Data Scientist
				</h1>
				<section className={panel}>
					<label className="block font-medium">
						Explore a dataset
						<input
							disabled={busy}
							type="file"
							accept=".csv,.xlsx"
							className="mt-3 block max-w-full text-xs file:mr-3 file:rounded-lg file:bg-violet-600 file:px-4 file:py-3 file:text-sm"
							onChange={(e) => {
								const f = e.target.files?.[0];
								if (f) inspect(f);
							}}
						/>
					</label>
					<p className="mt-3 text-slate-400">
						CSV or first XLSX sheet · 512 KiB · 5,000 rows · 40 columns · No
						formulas. Source rows are processed in memory. Evaluation metadata
						and statistics stay in this project.
					</p>
					{data && (
						<p className="mt-3 font-semibold text-cyan-200">
							{data.count} rows · {data.columns.length} columns ·{" "}
							{data.duplicates} duplicate rows
						</p>
					)}
				</section>
				<p role="status" className="text-amber-200">
					{busy ? "Processing locally…" : error}
				</p>
				<div className="grid grid-cols-1 gap-5 lg:grid-cols-[minmax(0,1fr)_340px]">
					<section>
						<h2 className="mb-4 flex items-center gap-2 text-lg font-semibold">
							<ChartColumn size={18} /> Column profiles
						</h2>
						{!data && (
							<p className="text-slate-400">
								Choose a file to inspect numeric ranges, category counts and
								missing values.
							</p>
						)}
						<div className="grid grid-cols-1 gap-3 md:grid-cols-2">
							{data?.columns.map((c) => (
								<article key={c.name} className={panel}>
									<div className="flex flex-wrap justify-between gap-2">
										<strong>{c.name}</strong>
										<span className="text-violet-200">{c.kind}</span>
									</div>
									<p className="mt-1 text-xs text-slate-400">
										{c.distinct} distinct · {c.missing} missing
									</p>
									<Distribution column={c} />
								</article>
							))}
						</div>
					</section>
					<div className="space-y-4">
						{data && write && (
							<fieldset className={`${panel} space-y-3`} disabled={busy}>
								<h2 className="font-semibold">Train a baseline</h2>
								<select
									aria-label="Task"
									value={mode}
									className={input}
									onChange={(e) => model(e.target.value)}
								>
									<option value="regression">Regression · Ridge</option>
									<option value="classification">
										Classification · Logistic
									</option>
								</select>
								<select
									aria-label="Target"
									className={input}
									value={target}
									onChange={(e) => {
										select(e.target.value);
										choose(features.filter((f) => f !== e.target.value));
									}}
								>
									<option value="" disabled>
										Select target
									</option>
									{data.columns.map((c) => (
										<option key={c.name}>{c.name}</option>
									))}
								</select>
								<p className="font-medium">Numeric predictors</p>
								{data.columns
									.filter((c) => c.kind === "numeric" && c.name !== target)
									.map((c) => (
										<label key={c.name} className="flex gap-2">
											<input
												type="checkbox"
												checked={features.includes(c.name)}
												onChange={(e) =>
													choose(
														e.target.checked
															? [...features, c.name]
															: features.filter((f) => f !== c.name),
													)
												}
											/>
											{c.name}
										</label>
									))}
								<p className="text-xs leading-relaxed text-slate-400">
									Use independent rows and at least 12 labels. Random 80/20
									holdout, seed 42. Median imputation and scaling fit on
									training rows only. Avoid time series and duplicated records.
								</p>
								<button
									disabled={!target || !features.length}
									type="button"
									onClick={train}
									className="w-full rounded-lg bg-violet-600 p-3 font-semibold disabled:opacity-50"
								>
									Evaluate model
								</button>
							</fieldset>
						)}
						<h2 className="text-lg font-semibold">Recent evaluations</h2>
						{!history.length && (
							<p className="text-slate-400">No evaluations yet.</p>
						)}
						{history.map(({ fingerprint, result: r }) => (
							<article className={`${panel} space-y-2`} key={r.run}>
								<p>
									{r.model} · {r.target}
								</p>
								<strong className="block text-xl text-cyan-200">
									{r.metric.toUpperCase()} {r.score.toFixed(4)}
								</strong>
								<p>
									{r.train.length} training · {r.test.length} held out ·{" "}
									{r.excluded} unlabelled
								</p>
								<p className="text-xs text-slate-400">
									MLflow {r.run.slice(0, 10)} · Seed {r.seed} · Data{" "}
									{fingerprint.slice(0, 10)}
								</p>
								<details>
									<summary>Training details</summary>
									<p>Predictors · {r.features.join(", ")}</p>
									<p>Medians · {r.medians.join(", ")}</p>
									<p>Holdout row indices (zero-based) · {r.test.join(", ")}</p>
								</details>
							</article>
						))}
					</div>
				</div>
			</div>
		</main>
	);
}
