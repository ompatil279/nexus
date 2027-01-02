"use client";
import { Runner } from "./runner";
import { useState, useEffect, useEffectEvent } from "react";
import dynamic from "next/dynamic";
import {
	ArrowLeft,
	Files,
	History,
	ShieldCheck,
	GitCompare,
	CodeXml,
} from "lucide-react";
import { post } from "./project-request";
const Pane = dynamic(() => import("./code-pane"), {
	ssr: false,
	loading: () => <p className="p-8">Loading Monaco…</p>,
});
type Version = { source: string; revision: number };
type FileRow = Version & {
	path: string;
	token: string | null;
	draft: string | null;
	base: number | null;
};
const btn =
	"rounded-lg px-3 py-2 bg-slate-800 hover:bg-slate-700 disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-2";
const field =
	"bg-slate-950 border border-slate-700 px-3 py-2 rounded-lg min-w-0 w-full";
export function Studio({ id, pid }: { id: string; pid: string }) {
	const [files, setFiles] = useState<FileRow[]>([]);
	const [path, focus] = useState("");
	const [tabs, setTabs] = useState<string[]>([]);
	const [instruction, prompt] = useState("");
	const [generating, generate] = useState(false);
	const [query, filter] = useState("");
	const [name, rename] = useState("");
	const [user, identify] = useState("");
	const [admin, allow] = useState(false);
	const [text, write] = useState("");
	const [busy, wait] = useState(false);
	const [error, report] = useState("");
	const [compare, show] = useState<Version>();
	const [history, list] = useState<Version[]>([]);
	const [epoch, refresh] = useState(0);
	const scope = { id, pid, editable: admin };
	const selected = files.find((f) => f.path === path);
	const saved = selected?.draft ?? selected?.source ?? "";
	const dirty = saved !== text;
	const stale = !!selected?.token && selected.base !== selected.revision;
	const disabled = busy || dirty;
	const prefix = `studio:${user}:${id}:${pid}:`;
	function open(row: FileRow, base = prefix) {
		focus(row.path);
		prompt("");
		setTabs((t) => Array.from(new Set([...t, row.path])));
		show(undefined);
		list([]);
		report("");
		const key = base + row.path;
		const local = sessionStorage.getItem(key);
		const remote = row.draft ?? row.source;
		write(remote);
		if (local) {
			const cache = JSON.parse(local);
			if (cache.text === remote) sessionStorage.removeItem(key);
			else if (cache.token === row.token && cache.revision === row.revision)
				write(cache.text);
			else
				report(
					"Another session changed this file. Review your recovery copy before editing.",
				);
		}
		sessionStorage.setItem(base, row.path);
		refresh((n) => n + 1);
	}
	const restore = useEffectEvent(open);
	useEffect(() => {
		let active = true;
		const s = { id, pid, editable: false };
		Promise.all([
			post<FileRow[]>(s, "code-tree"),
			fetch("/api/auth/session").then((r) => r.json()),
			fetch("/api/auth/workspaces").then((r) => r.json()),
		])
			.then(([rows, me, spaces]) => {
				if (!active) return;
				identify(me.id);
				allow(
					spaces.some(
						(w: { id: string; role: string }) =>
							w.id === id && ["owner", "admin"].includes(w.role),
					),
				);
				setFiles(rows);
				const key = `studio:${me.id}:${id}:${pid}:`;
				if (rows.length)
					restore(
						rows.find((r) => r.path === sessionStorage.getItem(key)) ?? rows[0],
						key,
					);
			})
			.catch(() => report("Project unavailable. Reload to retry."));
		return () => {
			active = false;
		};
	}, [id, pid]);
	function edit(value: string) {
		if (!selected) return;
		write(value);
		report("");
		sessionStorage.setItem(
			prefix + path,
			JSON.stringify({
				text: value,
				token: selected.token,
				revision: selected.revision,
			}),
		);
	}
	async function run(fn: () => Promise<void>) {
		wait(true);
		report("");
		try {
			await fn();
		} catch (e) {
			report(e instanceof Error ? e.message : "Request failed. Please retry.");
		} finally {
			wait(false);
		}
	}
	function save(action: "draft" | "approve" | "reject") {
		if (!selected) return;
		const row = selected;
		run(async () => {
			const result = await post<{ token: string; revision: number }>(
				scope,
				"code-change",
				{
					action,
					path,
					source: text,
					token: row.token,
					revision: row.base ?? row.revision,
				},
			);
			const next: FileRow =
				action === "draft"
					? { ...row, token: result.token, draft: text, base: row.revision }
					: {
							...row,
							source: action === "approve" ? text : row.source,
							revision: result.revision,
							draft: null,
							token: null,
							base: null,
						};
			setFiles((all) => all.map((f) => (f === row ? next : f)));
			const local = JSON.parse(sessionStorage.getItem(prefix + path) ?? "null");
			if (local && local.text !== text && action === "draft")
				sessionStorage.setItem(
					prefix + path,
					JSON.stringify({ ...local, token: result.token }),
				);
			else sessionStorage.removeItem(prefix + path);
			if (action !== "draft") open(next);
		});
	}
	const autosave = useEffectEvent((value: string) => {
		if (text === value) save("draft");
	});
	useEffect(() => {
		if (!dirty || busy || error || stale || !admin) return;
		const timer = setTimeout(() => autosave(text), 550);
		return () => clearTimeout(timer);
	}, [dirty, busy, error, stale, admin, text]);
	const matches = files.filter((f) =>
		[f.path, f.draft ?? f.source]
			.join(" ")
			.toLowerCase()
			.includes(query.toLowerCase()),
	);
	const review = compare?.revision === selected?.revision && !!compare;
	return (
		<main className="min-h-screen bg-[#090e19] text-slate-100 text-sm p-4 md:p-8">
			<div className="max-w-[1500px] mx-auto">
				<header className="flex flex-wrap gap-4 items-center mb-7">
					<a href={`/dashboard/${id}/projects/${pid}`} aria-label="Project">
						<ArrowLeft size={19} />
					</a>
					<CodeXml className="text-violet-300" />
					<h1 className="font-semibold text-xl">Code Studio</h1>
					<span className="ml-auto flex items-center gap-2 text-xs text-slate-300">
						{admin && (
							<a
								className="px-3 py-2 mr-3 rounded-lg bg-slate-800 text-white"
								href={`/dashboard/${id}/projects/${pid}/github`}
							>
								GitHub review →
							</a>
						)}
						<ShieldCheck size={16} />
						Isolated Python · approval required
					</span>
				</header>
				{error && (
					<div
						role="alert"
						className="bg-rose-950 p-3 mb-3 rounded-lg break-words"
					>
						{error}{" "}
						{dirty && (
							<button type="button" className={btn} onClick={() => report("")}>
								Retry save
							</button>
						)}
						{selected && sessionStorage.getItem(prefix + path) && (
							<details>
								<summary>Recovery copy</summary>
								<pre className="whitespace-pre-wrap">
									{
										JSON.parse(sessionStorage.getItem(prefix + path) ?? "{}")
											.text
									}
								</pre>
							</details>
						)}
					</div>
				)}
				<div className="grid lg:grid-cols-[260px_1fr] gap-4">
					<aside className="rounded-2xl border border-slate-800 bg-[#101828] p-4 min-w-0">
						<h2 className="font-semibold flex items-center gap-2 mb-4">
							<Files size={17} className="text-violet-300" />
							Project files{" "}
							<span className="ml-auto text-slate-400">{files.length}</span>
						</h2>
						<input
							className={field}
							placeholder="Search files and code"
							aria-label="Search files and code"
							value={query}
							onChange={(e) => filter(e.target.value)}
						/>
						<div className="my-4 max-h-52 lg:max-h-[48vh] overflow-auto">
							{matches.map((f) => (
								<button
									type="button"
									className="block w-full text-left p-2.5 rounded-lg font-mono text-xs break-all aria-pressed:bg-violet-500/20 aria-pressed:text-violet-200 hover:bg-slate-800"
									key={f.path}
									aria-pressed={path === f.path}
									disabled={disabled}
									onClick={() => open(f)}
								>
									{f.path}
									{f.token ? " •" : ""}
								</button>
							))}
							{query && !matches.length && <p>No results</p>}
						</div>
						{admin && (
							<form
								className="flex gap-2"
								onSubmit={(e) => {
									e.preventDefault();
									run(async () => {
										await post(scope, "code-create", { path: name });
										const row = {
											path: name,
											source: "",
											draft: null,
											base: null,
											revision: 1,
											token: null,
										};
										setFiles((all) => [...all, row]);
										open(row);
										rename("");
										filter("");
									});
								}}
							>
								<input
									required
									className={field}
									aria-label="New path"
									placeholder="src/main.py"
									value={name}
									onChange={(e) => rename(e.target.value)}
								/>
								<button type="submit" disabled={disabled} className={btn}>
									Add
								</button>
							</form>
						)}
						<p className="mt-5 text-xs text-slate-400 leading-5">
							{admin
								? "Edits autosave privately. Review a diff to publish a revision. Keep credentials out of project files."
								: "Read-only project access"}
						</p>
						{admin && selected && !selected.token && !compare && (
							<form
								className="mt-6 space-y-3 border-t border-slate-700 pt-4"
								onSubmit={(e) => {
									e.preventDefault();
									generate(true);
									run(async () => {
										try {
											const result = await post<{ source: string }>(
												scope,
												"code-propose",
												{ path, revision: selected.revision, instruction },
											);
											edit(result.source);
											refresh((n) => n + 1);
											show(selected);
											prompt("");
										} finally {
											generate(false);
										}
									});
								}}
							>
								<label className="text-xs text-violet-200">
									Local Ollama
									<textarea
										required
										maxLength={500}
										className={[field, "mt-2"].join(" ")}
										placeholder="Describe a change"
										value={instruction}
										onChange={(e) => prompt(e.target.value)}
									/>
								</label>
								<button type="submit" disabled={disabled} className={btn}>
									Suggest patch
								</button>
							</form>
						)}
						{admin && selected?.path.endsWith(".py") && (
							<Runner
								key={path + selected.revision}
								id={id}
								pid={pid}
								editable
								path={path}
								revision={selected.revision}
								blocked={
									disabled || !!selected.token || !!compare || !text.trim()
								}
							/>
						)}
					</aside>
					<section className="min-w-0 rounded-2xl bg-[#101828] border border-slate-800 overflow-hidden">
						<nav className="flex overflow-auto" aria-label="Open files">
							{tabs.map((t) => (
								<button
									type="button"
									className="px-5 py-4 whitespace-nowrap border-b-2 border-transparent aria-pressed:border-violet-400 aria-pressed:bg-slate-800"
									key={t}
									aria-pressed={t === path}
									disabled={disabled}
									onClick={() => {
										const f = files.find((r) => r.path === t);
										if (f) open(f);
									}}
								>
									{t}
								</button>
							))}
						</nav>
						{selected ? (
							<>
								<div className="flex items-center flex-wrap p-3 gap-2 text-xs">
									<span role="status" className="text-teal-300 mr-auto">
										v{selected.revision} ·{" "}
										{busy
											? "Saving or loading…"
											: dirty
												? "Unsaved"
												: stale
													? "Outdated draft"
													: selected.token
														? "Private draft saved"
														: "Approved file"}
									</span>
									<button
										type="button"
										className={btn}
										disabled={disabled}
										onClick={() =>
											run(async () =>
												list(await post(scope, "code-history", { path })),
											)
										}
									>
										<History size={15} />
										History
									</button>
									{history.length > 0 && (
										<select
											className="bg-slate-800 p-2 rounded-lg"
											aria-label="Compare revision"
											value={compare?.revision ?? ""}
											disabled={disabled}
											onChange={(e) =>
												show(
													history.find(
														(v) => v.revision === Number(e.target.value),
													),
												)
											}
										>
											<option value="">Compare with…</option>
											{history.map((h) => (
												<option key={h.revision} value={h.revision}>
													v{h.revision}
												</option>
											))}
										</select>
									)}
									{!compare && admin && (
										<button
											type="button"
											className={btn}
											disabled={disabled || !selected.token}
											onClick={() => show(selected)}
										>
											<GitCompare size={15} />
											Review patch
										</button>
									)}
								</div>
								{compare && (
									<div className="flex flex-wrap gap-2 items-center p-3 bg-slate-900">
										<span className="mr-auto">
											v{compare.revision} →{" "}
											{selected.token ? "draft" : `v${selected.revision}`}
										</span>
										<button
											type="button"
											disabled={busy}
											className={btn}
											onClick={() => show(undefined)}
										>
											Back
										</button>
										{admin && review && selected.token && (
											<>
												<button
													type="button"
													className={btn}
													disabled={busy}
													onClick={() => save("reject")}
												>
													Reject
												</button>
												<button
													type="button"
													disabled={
														disabled || stale || text === selected.source
													}
													className={`${btn} bg-violet-600`}
													onClick={() => save("approve")}
												>
													Approve patch
												</button>
											</>
										)}
										{admin && !review && !stale && (
											<button
												type="button"
												className={btn}
												disabled={busy}
												onClick={() => {
													edit(compare.source);
													refresh((e) => e + 1);
													show(undefined);
												}}
											>
												Restore as draft
											</button>
										)}
									</div>
								)}
								<Pane
									key={`${epoch}:${compare?.revision ?? "edit"}`}
									path={path}
									initial={text}
									change={edit}
									baseline={compare?.source}
									locked={!admin || stale || generating}
								/>
							</>
						) : (
							<div className="py-28 px-6 text-center">
								<CodeXml size={40} className="text-violet-300 mx-auto mb-4" />
								<h2 className="text-lg font-semibold">Start a project file</h2>
								<p className="mt-2 text-slate-400">
									Enter a relative path in Project files to open the editor.
								</p>
							</div>
						)}
					</section>
				</div>
			</div>
		</main>
	);
}
