"use client";
import { useState, useEffect } from "react";
import { ArrowLeft, ChartNoAxesCombined } from "lucide-react";
import { ExportLinks } from "./export-links";
import { post } from "./project-request";
const fields = {
	opening: "Opening cash",
	receipts: "Monthly receipts",
	fixed: "Other monthly costs",
	hires: "New hires",
	salary: "Monthly cost per hire",
};
const keys = Object.keys(fields) as (keyof typeof fields)[];
const defaults = {
	name: "Base case",
	opening: 1200000,
	receipts: 250000,
	fixed: 220000,
	hires: 2,
	salary: 50000,
};
type Case = {
	id: string;
	assumptions: typeof defaults;
	projection: {
		monthly: number[];
		change: number;
		runway: number | null;
		sensitivity: number[];
	};
};
const money = (n: number) =>
	new Intl.NumberFormat("en-IN", {
		style: "currency",
		currency: "INR",
		maximumFractionDigits: 0,
	}).format(n);
const control =
	"mt-1 block w-full min-h-10 rounded-lg bg-[#0c1220] border border-slate-700 p-2 text-white";
const box = "rounded-2xl border border-slate-800 bg-[#121a2b] p-5";
export function Finance({ id, pid }: { id: string; pid: string }) {
	const [items, list] = useState<Case[]>([]);
	const [choice, pick] = useState("");
	const [draft, edit] = useState(defaults);
	const [busy, wait] = useState(false);
	const [write, permit] = useState(false);
	const [error, report] = useState("");
	const scope = { id, pid, editable: write };
	useEffect(() => {
		Promise.all([
			post<Case[]>({ id, pid, editable: false }, "scenarios"),
			fetch("/api/auth/workspaces").then(
				(r) => r.json() as Promise<{ id: string; role: string }[]>,
			),
		])
			.then(([rows, spaces]) => {
				list(rows);
				if (rows.length) {
					pick(rows[0].id);
					edit(rows[0].assumptions);
				}
				permit(spaces.some((w) => w.id === id && w.role !== "member"));
			})
			.catch(() => report("Could not load this project."));
	}, [id, pid]);
	const saved = items.find((row) => row.id === choice);
	const same =
		saved &&
		keys.every((k) => saved.assumptions[k] === draft[k]) &&
		saved.assumptions.name === draft.name;
	const change = draft.receipts - draft.fixed - draft.hires * draft.salary;
	const monthly = Array.from(
		{ length: 12 },
		(_, i) => draft.opening + (i + 1) * change,
	);
	const runway =
		draft.opening <= 0 ? 0 : change >= 0 ? null : draft.opening / -change;
	const low = Math.min(0, ...monthly);
	const high = Math.max(0, ...monthly);
	const span = high - low || 1;
	const zero = (100 * high) / span;
	async function save() {
		wait(true);
		report("");
		try {
			const r = await post<{ id: string }>(scope, "scenario", {
				assumptions: draft,
			});
			const rows = await post<Case[]>(scope, "scenarios");
			list(rows);
			pick(r.id);
			edit(rows.find((x) => x.id === r.id)?.assumptions ?? draft);
		} catch {
			report("Check the scenario name, whole amounts and project access.");
		} finally {
			wait(false);
		}
	}
	return (
		<main className="min-h-dvh bg-[#090f1b] p-4 text-slate-200 md:p-8">
			<div className="mx-auto max-w-6xl">
				<a
					href={`/dashboard/${id}/projects/${pid}`}
					className="inline-flex items-center gap-2 text-sm text-slate-300"
				>
					<ArrowLeft size={16} />
					Project
				</a>
				<header className="my-6 flex flex-wrap items-center justify-between gap-4">
					<div>
						<div className="flex items-center gap-3">
							<ChartNoAxesCombined className="text-cyan-300" />
							<h1 className="text-2xl font-semibold">Financial model</h1>
						</div>
						<p className="mt-2 text-sm text-slate-400">
							12-month projection · INR · Hypothetical, with all hires starting
							in month one
						</p>
					</div>
					<select
						aria-label="Saved scenarios"
						className={`${control} max-w-64`}
						value={choice}
						onChange={(e) => {
							pick(e.target.value);
							edit(
								items.find((row) => row.id === e.target.value)?.assumptions ??
									defaults,
							);
						}}
					>
						<option value="">Example assumptions</option>
						{items.map((row) => (
							<option key={row.id} value={row.id}>
								{row.assumptions.name} · {row.id.slice(0, 6)}
							</option>
						))}
					</select>
				</header>
				<div className="grid grid-cols-1 gap-5 lg:grid-cols-[280px_minmax(0,1fr)]">
					<div className="space-y-4">
						<form
							className={`${box} space-y-3 text-sm`}
							onSubmit={(e) => {
								e.preventDefault();
								save();
							}}
						>
							<h2 className="text-lg font-semibold">Assumptions</h2>
							<label className="block">
								Scenario name
								<input
									required
									maxLength={60}
									className={control}
									value={draft.name}
									onChange={(e) => edit({ ...draft, name: e.target.value })}
								/>
							</label>
							{keys.map((k) => (
								<label key={k} className="block">
									{fields[k]}
									<input
										type="number"
										required
										min={k === "opening" ? -1e10 : 0}
										max={k === "hires" ? 10000 : 1e10}
										className={control}
										value={draft[k]}
										onChange={(e) =>
											edit({ ...draft, [k]: Number(e.target.value) })
										}
									/>
								</label>
							))}
							{write && (
								<button
									disabled={busy || same || !draft.name.trim()}
									className="mt-2 min-h-11 w-full rounded-xl bg-violet-600 font-semibold text-white disabled:opacity-50"
									type="submit"
								>
									{same ? "Scenario saved" : "Save scenario"}
								</button>
							)}
							<p role="alert" className="text-rose-200">
								{error}
							</p>
						</form>
						{same && (
							<ExportLinks
								key={saved.id}
								scope={scope}
								action="export-scenario"
								formats={["xlsx"]}
								data={{ scenario_id: saved.id }}
							/>
						)}
					</div>
					<div className="min-w-0 space-y-5">
						<section className="grid gap-3 sm:grid-cols-3">
							{[
								["Monthly change", money(change)],
								["Month 12 cash", money(monthly[11])],
								[
									"Opening runway",
									runway === null ? "No burn" : `${runway.toFixed(1)} months`,
								],
							].map(([label, value]) => (
								<div key={label} className={box}>
									<p className="text-xs text-slate-400">{label}</p>
									<p className="mt-2 text-xl font-semibold tabular-nums text-white wrap-anywhere">
										{value}
									</p>
								</div>
							))}
						</section>
						<section className={box}>
							<h2 className="font-semibold">Projected closing cash</h2>
							<div className="mt-3 flex justify-between gap-2 text-xs text-slate-400">
								<span>
									{money(low)} to {money(high)}
								</span>
								<span>Monthly · INR</span>
							</div>
							<div className="relative mt-6 flex h-48 gap-1 border-y border-slate-700 bg-[linear-gradient(180deg,#19283a,transparent)] sm:gap-3">
								<div
									className="absolute w-full border-t border-slate-400"
									style={{ top: `${zero}%` }}
								/>
								{monthly
									.map((amount, i) => ({ amount, month: i + 1 }))
									.map(({ amount, month }) => (
										<div key={month} className="relative flex-1">
											<div
												className={`absolute w-full rounded-sm ${amount < 0 ? "bg-rose-400" : "bg-cyan-300"}`}
												title={`Month ${month} · ${money(amount)}`}
												style={{
													height: `${(Math.abs(amount) * 100) / span}%`,
													top: `${zero - (Math.max(0, amount) * 100) / span}%`,
												}}
											/>
											<span className="absolute -bottom-6 w-full text-center text-xs text-slate-400">
												{month}
											</span>
										</div>
									))}
							</div>
							<details className="mt-10 text-sm">
								<summary className="cursor-pointer text-cyan-200">
									Monthly balances
								</summary>
								{monthly
									.map((v, i) => ({ month: i + 1, v }))
									.map(({ v, month }) => (
										<p className="mt-2 flex justify-between" key={month}>
											Month {month}
											<span>{money(v)}</span>
										</p>
									))}
							</details>
						</section>
						<section className={box}>
							<h2 className="font-semibold">Hiring cost sensitivity</h2>
							<p className="mt-1 text-sm text-slate-400">
								Month 12 balance if cost per hire changes
							</p>
							{[-20, -10, 0, 10, 20].map((p) => {
								const v =
									monthly[11] - (12 * draft.hires * draft.salary * p) / 100;
								return (
									<div
										className="mt-3 flex flex-wrap justify-between gap-1 border-t border-slate-700 pt-2 text-sm"
										key={p}
									>
										<span>{p === 0 ? "Base" : `${p > 0 ? "+" : ""}${p}%`}</span>
										<strong
											className={v < 0 ? "text-rose-300" : "text-cyan-200"}
										>
											{money(v)}
										</strong>
									</div>
								);
							})}
						</section>
					</div>
				</div>
			</div>
		</main>
	);
}
