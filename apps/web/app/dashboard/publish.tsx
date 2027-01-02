"use client";
import dynamic from "next/dynamic";
import { useState, useEffect } from "react";
import { ArrowLeft, GitPullRequest, GitBranch } from "lucide-react";
import { post } from "./project-request";
const Diff = dynamic(() => import("./code-pane"), { ssr: false });
type Review = {
	id: string;
	repository: string;
	path: string;
	revision: number;
	head: string;
	base: string;
	original: string;
	source: string;
};
type Receipt = { commit: string; branch: string; number: number };
type Repo = { repository: string; branches: string[] };
type Entry = { source: string; revision: number; path: string };
const field =
	"mt-2 mb-5 p-3 block w-full text-sm bg-slate-950 border border-slate-700 rounded-lg";
const btn =
	"py-3 w-full text-sm rounded-lg bg-violet-600 hover:bg-violet-500 disabled:opacity-50";
export function Publish({ id, pid }: { id: string; pid: string }) {
	const scope = { id, pid, editable: true };
	const [files, list] = useState<Entry[]>([]);
	const [repo, connect] = useState<Repo>();
	const [path, file] = useState("");
	const [base, branch] = useState("");
	const [preview, review] = useState<Review>();
	const [approved, consent] = useState(false);
	const [receipt, result] = useState<Receipt>();
	const [busy, wait] = useState(false);
	const [error, report] = useState("");
	function reset() {
		review(undefined);
		result(undefined);
		consent(false);
		report("");
	}
	useEffect(() => {
		let active = true;
		const s = { id, pid, editable: true };
		Promise.all([
			post<Repo>(s, "github-branches"),
			post<Entry[]>(s, "code-tree"),
		])
			.then(([data, rows]) => {
				if (!active) return;
				const available = rows.filter((r) => r.source.trim());
				list(available);
				file(available[0]?.path ?? "");
				connect(data);
				branch(data.branches[0] ?? "");
			})
			.catch((e) => report(e.message));
		return () => {
			active = false;
		};
	}, [id, pid]);
	async function request() {
		wait(true);
		report("");
		try {
			if (preview && approved)
				result(
					await post<Receipt>(scope, "github-publish", {
						preview_id: preview.id,
						approved,
					}),
				);
			else review(await post<Review>(scope, "github-preview", { path, base }));
		} catch (e) {
			report(e instanceof Error ? e.message : "Check GitHub before retrying.");
			consent(false);
		} finally {
			wait(false);
		}
	}
	return (
		<main className="min-h-screen bg-[#090e19] p-4 md:p-9 text-slate-100 text-sm">
			<div className="mx-auto max-w-7xl">
				<header className="flex items-center gap-4 mb-8">
					<a
						aria-label="Code Studio"
						href={`/dashboard/${id}/projects/${pid}/code`}
					>
						<ArrowLeft />
					</a>
					<GitPullRequest className="text-violet-300" />
					<h1 className="font-semibold text-xl">GitHub review</h1>
				</header>
				<div className="grid gap-5 lg:grid-cols-[300px_1fr]">
					<aside className="p-5 bg-slate-900 border border-slate-800 rounded-xl min-w-0">
						<p className="text-xs uppercase tracking-widest text-violet-300">
							GitHub App
						</p>
						<h2 className="font-semibold my-4 text-lg break-all">
							{repo?.repository ?? (error ? "Unavailable" : "Connecting…")}
						</h2>
						<label>
							Base branch
							<select
								className={field}
								value={base}
								disabled={busy}
								onChange={(e) => {
									reset();
									branch(e.target.value);
								}}
							>
								{repo?.branches.map((b) => (
									<option key={b}>{b}</option>
								))}
							</select>
						</label>
						<label>
							Approved file
							<select
								className={field}
								value={path}
								disabled={busy}
								onChange={(e) => {
									reset();
									file(e.target.value);
								}}
							>
								{files.map((f) => (
									<option value={f.path} key={f.path}>
										{f.path} · v{f.revision}
									</option>
								))}
							</select>
						</label>
						{!preview ? (
							<button
								type="button"
								className={btn}
								disabled={busy || !base || !path}
								onClick={request}
							>
								Preview diff
							</button>
						) : receipt ? (
							<div
								role="status"
								className="rounded-lg bg-teal-950 p-4 text-teal-100 break-all"
							>
								<strong>PR #{receipt.number} opened</strong>
								<p className="font-mono my-2">{receipt.commit.slice(0, 12)}</p>
								<a
									className="underline"
									href={`https://github.com/${preview.repository}/pull/${receipt.number}`}
								>
									View pull request
								</a>
							</div>
						) : (
							<>
								<p className="text-xs leading-5 break-all mb-4">
									Create nexus/{preview.id.replaceAll("-", "")} from{" "}
									{preview.base} and open a pull request. The base branch stays
									unchanged.
								</p>
								<label className="flex gap-2 items-start mb-4">
									<input
										type="checkbox"
										disabled={busy || !!error}
										checked={approved}
										onChange={(e) => consent(e.target.checked)}
									/>
									I approve sharing this revision and creating the commit and
									PR.
								</label>
								<button
									type="button"
									className={btn}
									disabled={!approved || busy || !!error}
									onClick={request}
								>
									Create commit and PR
								</button>
								<button
									type="button"
									className="p-3 w-full"
									disabled={busy}
									onClick={reset}
								>
									Discard preview
								</button>
							</>
						)}
						{error && (
							<p role="alert" className="text-rose-200 my-4">
								{error}
							</p>
						)}
						{repo && !path && (
							<p>Approve a nonempty file in Code Studio first.</p>
						)}
					</aside>
					<section className="min-w-0 overflow-hidden rounded-xl border border-slate-800 bg-slate-900">
						{preview ? (
							<>
								<div className="p-4 flex gap-3 items-center flex-wrap break-all">
									<GitBranch size={18} />
									{preview.repository} · {preview.base} @{" "}
									{preview.head.slice(0, 10)}
									<strong className="ml-auto">
										{preview.path} · v{preview.revision}
									</strong>
								</div>
								<Diff
									key={preview.id}
									path={preview.path}
									baseline={preview.original}
									initial={preview.source}
									change={() => {}}
									locked
								/>
							</>
						) : (
							<div className="p-10 text-center text-slate-300">
								Compare the approved file with the selected branch before
								sharing.
							</div>
						)}
					</section>
				</div>
			</div>
		</main>
	);
}
