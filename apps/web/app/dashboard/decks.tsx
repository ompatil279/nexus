"use client";
import { useState, useEffect } from "react";
import { ArrowLeft, Presentation } from "lucide-react";
import { post } from "./project-request";
import { ExportLinks } from "./export-links";
type Case = {
	id: string;
	assumptions: { name: string };
	projection: { monthly: number[]; sensitivity: number[] };
};
type Source = { title: string; excerpt: string; sample: boolean };
const labels = ["Cover", "Evidence", "Cash flow", "Sensitivity"];
const initial = {
	brand: "NEXUS",
	accent: "#6942d0",
	titles: [
		"Investment outlook",
		"Competitive pricing",
		"Projected monthly cash",
		"Hiring cost sensitivity",
	],
	notes: [
		"Review the scenario assumptions.",
		"Verify the source before use.",
		"Values are projections in INR.",
		"Compare changes in hiring cost.",
	],
};
type Deck = {
	id: string;
	scenario_id: string;
	notebook_id: string;
	article: number;
	outline: typeof initial;
};
const input =
	"my-2 block w-full rounded-lg border border-slate-700 bg-slate-950 p-3";
const box = "rounded-xl border border-slate-700 bg-[#121b2c] p-4";
export function Decks({ id, pid }: { id: string; pid: string }) {
	const [cases, setCases] = useState<Case[]>([]);
	const [refs, sources] = useState<Record<string, Source>>({});
	const [history, list] = useState<Deck[]>([]);
	const [outline, edit] = useState(initial);
	const [chosen, choose] = useState("");
	const [cite, link] = useState("");
	const [agree, approve] = useState(false);
	const [saved, select] = useState("");
	const [write, permit] = useState(false);
	const [busy, wait] = useState(false);
	const [message, report] = useState("");
	const [page, view] = useState(0);
	useEffect(() => {
		const s = { id, pid, editable: false };
		Promise.all([
			post<Case[]>(s, "scenarios"),
			post<{ sources: Record<string, Source>; editable: boolean }>(
				s,
				"documents",
			),
			post<Deck[]>(s, "decks"),
		])
			.then(([c, r, d]) => {
				setCases(c);
				sources(r.sources);
				permit(r.editable);
				list(d);
			})
			.catch(() => report("Cannot open this project."));
	}, [id, pid]);
	const scope = { id, pid, editable: write };
	const scenario = cases.find((c) => c.id === chosen);
	const source = refs[cite];
	function reset() {
		select("");
		approve(false);
		report("");
	}
	async function save() {
		wait(true);
		try {
			const [notebook_id, index] = cite.split("/");
			const result = await post<{ id: string }>(scope, "save-deck", {
				outline,
				approved: agree,
				notebook_id,
				article: Number(index),
				scenario_id: chosen,
			});
			list(await post<Deck[]>(scope, "decks"));
			select(result.id);
			report("Approved outline saved.");
		} catch {
			report("Check the source, scenario and titles before saving.");
		} finally {
			wait(false);
		}
	}
	const values =
		page === 2
			? scenario?.projection.monthly
			: scenario?.projection.sensitivity;
	return (
		<main className="min-h-dvh bg-[#090f1c] p-4 text-sm text-slate-200 md:p-8">
			<div className="mx-auto max-w-6xl space-y-5 wrap-anywhere">
				<header className="flex flex-wrap items-center gap-3">
					<a aria-label="Project" href={`/dashboard/${id}/projects/${pid}`}>
						<ArrowLeft />
					</a>
					<Presentation className="text-violet-300" />
					<h1 className="text-xl font-semibold">Presentation Studio</h1>
					<select
						aria-label="Saved decks"
						className={`${input} ml-auto max-w-56`}
						value={saved}
						onChange={(e) => {
							const d = history.find((x) => x.id === e.target.value);
							if (d) {
								reset();
								select(d.id);
								edit(d.outline);
								choose(d.scenario_id);
								link(`${d.notebook_id}/${d.article}`);
								approve(true);
							}
						}}
					>
						<option value="" disabled>
							Saved decks
						</option>
						{history.map((d) => (
							<option key={d.id} value={d.id}>
								{d.outline.titles[0]} · {d.id.slice(0, 6)}
							</option>
						))}
					</select>
				</header>
				<div className="grid grid-cols-1 gap-5 lg:grid-cols-[300px_minmax(0,1fr)]">
					<aside className="space-y-4">
						<fieldset className={box} disabled={!write || busy}>
							<h2 className="mb-4 font-semibold">Deck sources</h2>
							<label>
								Saved projection
								<select
									className={input}
									value={chosen}
									onChange={(e) => {
										reset();
										choose(e.target.value);
									}}
								>
									<option value="" disabled>
										Choose scenario
									</option>
									{cases.map((c) => (
										<option value={c.id} key={c.id}>
											{c.assumptions.name} · {c.id.slice(0, 6)}
										</option>
									))}
								</select>
							</label>
							<label>
								Notebook excerpt
								<select
									className={input}
									value={cite}
									onChange={(e) => {
										reset();
										link(e.target.value);
									}}
								>
									<option value="" disabled>
										Choose evidence
									</option>
									{Object.entries(refs).map(([key, r]) => (
										<option value={key} key={key}>
											{r.title}
											{r.sample ? " · Sample" : ""}
										</option>
									))}
								</select>
							</label>
							{source ? (
								<blockquote className="my-4 rounded-lg bg-slate-950 p-3 leading-relaxed">
									{source.excerpt}
								</blockquote>
							) : (
								<p className="my-4 text-slate-400">
									Save a financial scenario and collect evidence in your
									research notebook to begin.
								</p>
							)}
							<label>
								Brand
								<input
									maxLength={26}
									className={input}
									value={outline.brand}
									onChange={(e) => {
										reset();
										edit({ ...outline, brand: e.target.value });
									}}
								/>
							</label>
							<label className="flex items-center justify-between">
								Accent
								<input
									type="color"
									value={outline.accent}
									onChange={(e) => {
										reset();
										edit({ ...outline, accent: e.target.value });
									}}
								/>
							</label>
							<label className="my-4 flex items-start gap-2">
								<input
									type="checkbox"
									checked={agree}
									disabled={!source || !scenario || !!saved}
									onChange={(e) => approve(e.target.checked)}
								/>
								I reviewed this excerpt and projection for use in the deck.
							</label>
							<button
								type="button"
								className="w-full rounded-lg bg-violet-600 p-3 font-semibold disabled:opacity-50"
								disabled={!agree || !!saved}
								onClick={save}
							>
								Save approved outline
							</button>
						</fieldset>
						<p role="status">{message}</p>
						{saved && (
							<ExportLinks
								key={saved}
								scope={scope}
								data={{ deck_id: saved }}
								action="export-deck"
								formats={["pptx"]}
							/>
						)}
					</aside>
					<section className="min-w-0 space-y-4">
						<div className="grid grid-cols-2 gap-2 md:grid-cols-4">
							{labels.map((name, i) => (
								<button
									className="min-h-11 rounded-lg border border-slate-700 aria-pressed:border-violet-400 aria-pressed:bg-violet-950"
									type="button"
									aria-pressed={page === i}
									key={name}
									onClick={() => view(i)}
								>
									0{i + 1} · {name}
								</button>
							))}
						</div>
						<div
							className="flex aspect-video flex-col justify-between gap-4 rounded-xl border-l-8 bg-[#12213a] p-6 md:p-10"
							style={{ borderColor: outline.accent }}
						>
							<p className="flex justify-between gap-2 font-semibold text-teal-200">
								{outline.brand}
								<span>0{page + 1} / 04</span>
							</p>
							<h2 className="text-xl font-semibold text-white md:text-3xl">
								{outline.titles[page]}
							</h2>
							{page === 1 ? (
								<p>{source?.excerpt}</p>
							) : page === 0 ? (
								<p className="text-lg text-slate-300">
									{scenario?.assumptions.name ?? "Financial scenario"}
								</p>
							) : (
								values && (
									<div className="flex h-32 items-end gap-1">
										{values
											.map((v, i) => ({
												v,
												label: page === 2 ? `M${i + 1}` : `${i * 10 - 20}%`,
											}))
											.map(({ v, label }) => (
												<div
													key={label}
													className="flex h-full min-w-0 flex-1 flex-col justify-end text-center text-[10px]"
												>
													<div
														title={String(v)}
														style={{
															height: `${(Math.abs(v) * 80) / Math.max(1, ...values.map(Math.abs))}%`,
															background: v < 0 ? "#f87171" : outline.accent,
														}}
													/>
													{label}
												</div>
											))}
									</div>
								)
							)}
							<p className="text-xs uppercase tracking-widest text-teal-200">
								{page === 1
									? source?.sample
										? "Sample data"
										: source?.title
									: "Hypothetical projection · INR"}
							</p>
						</div>
						<fieldset className={box} disabled={!write || busy}>
							<label>
								Slide title
								<input
									className={input}
									maxLength={44}
									value={outline.titles[page]}
									onChange={(e) => {
										reset();
										edit({
											...outline,
											titles: outline.titles.map((v, i) =>
												i === page ? e.target.value : v,
											),
										});
									}}
								/>
							</label>
							<label>
								Speaker notes
								<textarea
									rows={3}
									maxLength={1500}
									className={input}
									value={outline.notes[page]}
									onChange={(e) => {
										reset();
										edit({
											...outline,
											notes: outline.notes.map((v, i) =>
												i === page ? e.target.value : v,
											),
										});
									}}
								/>
							</label>
						</fieldset>
					</section>
				</div>
			</div>
		</main>
	);
}
