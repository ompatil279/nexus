"use client";
import { useState, useEffect } from "react";
import {
	ArrowLeft,
	Plug,
	Database,
	Cloud,
	Webhook,
	KeyRound,
	RefreshCw,
} from "lucide-react";
import { post } from "./project-request";
type Row = {
	provider: string;
	name: string;
	scope: string;
	resource: string;
	state: string;
	configured: boolean;
	generation: string | null;
	checked_at: string | null;
	amount: number | null;
	attempts: number | null;
};
const btn =
	"inline-flex min-h-10 items-center justify-center gap-2 rounded-lg bg-violet-600 px-4 py-2 font-medium disabled:opacity-50";
export function Hub({ id, pid }: { id: string; pid: string }) {
	const [rows, list] = useState<Row[]>([]);
	const [filter, search] = useState("");
	const [all, show] = useState(false);
	const [selected, pick] = useState("");
	const [error, report] = useState("");
	const [busy, wait] = useState(false);
	const [approved, consent] = useState(false);
	const scope = { id, pid, editable: true };
	useEffect(() => {
		post<Row[]>({ id, pid, editable: true }, "connectors")
			.then(list)
			.catch(() =>
				report("Administrator access required. Check the project and reload."),
			);
	}, [id, pid]);
	const configured = rows.filter((r) => r.configured);
	const visible = rows.filter(
		(r) =>
			(all || r.configured || r.generation || !configured.length) &&
			r.name.toLowerCase().includes(filter.toLowerCase()),
	);
	const row = visible.find((r) => r.provider === selected) ?? visible[0];
	const connected = row && ["ready", "healthy", "failed"].includes(row.state);
	async function act(operation: string) {
		wait(true);
		report("");
		try {
			await post(scope, "connector-action", {
				operation,
				provider: row.provider,
				generation: row.generation,
				consent: approved,
			});
			list(await post<Row[]>(scope, "connectors"));
			consent(false);
		} catch (e) {
			report(e instanceof Error ? e.message : "Reload and try again.");
		} finally {
			wait(false);
		}
	}
	return (
		<main className="min-h-screen bg-[#090e19] p-4 text-sm text-slate-100 md:p-10">
			<div className="max-w-6xl mx-auto">
				<header className="flex items-center gap-3 mb-7">
					<a aria-label="Project" href={`/dashboard/${id}/projects/${pid}`}>
						<ArrowLeft />
					</a>
					<Plug className="text-violet-300" />
					<h1 className="font-semibold text-xl">Integration Hub</h1>
				</header>
				<div className="flex flex-wrap gap-4 mb-6">
					{[
						["Adapters", rows.length],
						["Configured", configured.length],
						["Healthy", rows.filter((r) => r.state === "healthy").length],
						[
							"Needs attention",
							rows.filter((r) =>
								["changed", "failed", "revoked"].includes(r.state),
							).length,
						],
					].map(([label, count]) => (
						<div
							key={label}
							className="p-4 rounded-xl border border-slate-800 bg-slate-900 flex-1 min-w-32"
						>
							<p className="text-slate-300 text-xs">{label}</p>
							<strong className="text-2xl">{count}</strong>
						</div>
					))}
				</div>
				{error && (
					<p role="alert" className="mb-4 text-rose-200">
						{error}
					</p>
				)}
				<div className="grid gap-5 lg:grid-cols-[1fr_420px]">
					<section className="min-w-0">
						<div className="flex items-center gap-3 mb-3">
							<input
								className="p-3 rounded-lg bg-slate-900 border border-slate-700 min-w-0 flex-1"
								aria-label="Search adapters"
								placeholder="Search adapters"
								value={filter}
								disabled={busy}
								onChange={(e) => {
									consent(false);
									search(e.target.value);
								}}
							/>
							<button
								type="button"
								className="p-2 text-violet-200"
								disabled={busy}
								onClick={() => {
									show(!all);
									consent(false);
								}}
							>
								{all ? "Configured only" : "Show all"}
							</button>
						</div>
						<div className="max-h-64 lg:max-h-[58vh] overflow-y-auto space-y-2">
							{visible.map((r) => (
								<button
									type="button"
									key={r.provider}
									disabled={busy}
									aria-pressed={r === row}
									className="w-full flex items-center p-4 gap-3 text-left bg-slate-900 border border-slate-800 aria-pressed:border-violet-400 aria-pressed:bg-violet-950/50 rounded-xl"
									onClick={() => {
										pick(r.provider);
										consent(false);
										report("");
									}}
								>
									{r.provider === "webhook" ? (
										<Webhook />
									) : ["postgres", "mysql", "mongo"].includes(r.provider) ? (
										<Database />
									) : (
										<Cloud />
									)}
									<span className="flex-1">{r.name}</span>
									<span
										className={
											r.state === "healthy" ? "text-teal-300" : "text-slate-300"
										}
									>
										{r.state}
									</span>
								</button>
							))}
							{!visible.length && <p>No matching adapters</p>}
						</div>
					</section>
					{row && (
						<section className="min-w-0 rounded-xl bg-slate-900 border border-slate-800 p-6 space-y-5">
							<p className="text-xs tracking-widest text-violet-300 uppercase">
								Project connection
							</p>
							<h2 className="font-semibold text-2xl">{row.name}</h2>
							<div className="rounded-xl p-4 bg-slate-950 space-y-2">
								<div className="flex gap-2 text-slate-300">
									<KeyRound size={16} />
									Required access
								</div>
								<code className="block break-all text-violet-200">
									{row.scope}
								</code>
								<p>
									{row.provider === "webhook"
										? "Count authenticated deliveries."
										: "Read metadata and save the returned count. Lists may be limited to one page."}
								</p>
							</div>
							{row.amount !== null && (
								<p className="text-lg text-teal-300">
									{row.amount} {row.resource}
								</p>
							)}
							{row.checked_at && (
								<p className="text-slate-300 text-xs">
									Last check {new Date(row.checked_at).toLocaleString()}{" "}
									{row.attempts && ` · Attempts ${row.attempts}`}
								</p>
							)}
							{row.state === "failed" && (
								<p role="alert">
									Read failed. Check permissions and provider availability
									before retrying.
								</p>
							)}
							{connected ? (
								<div className="flex flex-wrap gap-3">
									{row.provider !== "webhook" && (
										<button
											type="button"
											disabled={busy}
											className={btn}
											onClick={() => act("sync")}
										>
											<RefreshCw size={14} />
											Sync now
										</button>
									)}
									<button
										type="button"
										disabled={busy}
										className="text-rose-200 border border-rose-900 rounded-lg p-3"
										onClick={() => act("revoke")}
									>
										Revoke access
									</button>
								</div>
							) : row.configured ? (
								<>
									<label className="flex gap-2">
										<input
											type="checkbox"
											checked={approved}
											disabled={busy}
											onChange={(e) => consent(e.target.checked)}
										/>
										I authorize this scope for this project.
									</label>
									<button
										type="button"
										className={btn}
										disabled={!approved || busy}
										onClick={() => act("connect")}
									>
										Connect
									</button>
								</>
							) : (
								<p>
									Configure the project credential on the API server to enable
									this adapter.
								</p>
							)}
							<p className="text-slate-400 text-xs">
								Revocation stops NEXUS reads. Remove the grant at the provider
								to invalidate its token everywhere.
							</p>
						</section>
					)}
				</div>
			</div>
		</main>
	);
}
