"use client";
import { useEffect, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Activity, Network, List, Play, Square } from "lucide-react";
import { Button } from "@/components/ui/button";
import { post, type Props } from "./project-request";

type Task = {
	key: string;
	title: string;
	owner: string;
	status: string;
	needs: string[];
	cap: number;
};
type Entry = {
	sequence: number;
	kind: string;
	step: string | null;
	to: string | null;
};
type Snapshot = {
	revision: number;
	budget: number;
	status: string;
	cursor: number;
	events: Entry[];
	tasks: Task[];
};
const money = (cents: number) => `$${(cents / 100).toFixed(2)}`;
const tones: Record<string, string> = {
	completed: "text-emerald-300",
	running: "text-violet-300",
	failed: "text-rose-300",
	queued: "text-amber-300",
	cancelled: "text-slate-300",
};
function Graph({
	tasks,
	focus,
	select,
}: {
	tasks: Task[];
	focus: string;
	select: (key: string) => void;
}) {
	const levels = new Map<string, number>();
	function depth(t: Task): number {
		const cached = levels.get(t.key);
		if (cached !== undefined) return cached;
		const d =
			1 +
			Math.max(-1, ...tasks.filter((p) => t.needs.includes(p.key)).map(depth));
		levels.set(t.key, d);
		return d;
	}
	const cols = 1 + Math.max(...tasks.map(depth));
	const groups = Array.from({ length: cols }, (_, i) =>
		tasks.filter((t) => depth(t) === i),
	);
	const height = 136 * Math.max(...groups.map((g) => g.length));
	const width = 208 * cols;
	const points = groups.flatMap((g, i) =>
		g.map((t, j) => ({
			t,
			x: i * 208 + 104,
			y: ((j + 0.5) * height) / g.length,
		})),
	);
	return (
		<div
			className="overflow-auto rounded-xl border border-border bg-[#090d19]"
			style={{
				backgroundImage: "radial-gradient(#25304a 1px, transparent 1px)",
				backgroundSize: "18px 18px",
			}}
		>
			<div className="relative mx-auto" style={{ height, width }}>
				<svg
					aria-hidden="true"
					width={width}
					height={height}
					className="absolute inset-0"
				>
					{points.flatMap(({ t, x, y }) =>
						points
							.filter((p) => t.needs.includes(p.t.key))
							.map((p) => (
								<path
									key={p.t.key + t.key}
									d={`M ${p.x + 86} ${p.y} C ${p.x + 111} ${p.y} ${x - 111} ${y} ${x - 86} ${y}`}
									stroke={p.t.status === "completed" ? "#22d3ee" : "#64748b"}
									fill="none"
									strokeWidth="2"
									strokeDasharray={
										p.t.status === "completed" ? undefined : "4 4"
									}
								/>
							)),
					)}
				</svg>
				{points.map(({ t, x, y }) => (
					<button
						type="button"
						aria-pressed={focus === t.key}
						key={t.key}
						onClick={() => select(t.key)}
						style={{ left: x - 86, top: y - 54 }}
						className={
							"absolute h-[108px] w-[172px] rounded-xl border bg-card p-3 text-left text-xs " +
							(focus === t.key
								? "border-cyan-300"
								: t.status === "running"
									? "border-violet-400 shadow-[0_0_24px_#8b5cf638]"
									: "border-border")
						}
					>
						<span className="flex justify-between">
							<code>{t.key}</code>
							<span className={tones[t.status]}>{t.status}</span>
						</span>
						<strong className="my-1 line-clamp-2 text-sm text-white">
							{t.title}
						</strong>
						<span className="block truncate">{t.owner}</span>
					</button>
				))}
			</div>
		</div>
	);
}

export function Mission({
	scope,
	revision,
	ready,
}: {
	scope: Props;
	revision: number;
	ready: boolean;
}) {
	const [chosen, choose] = useState("");
	const [finished, finish] = useState("");
	const rid = chosen || scope.latest;
	const [pending, setPending] = useState(false);
	const [error, report] = useState("");
	const request = useRef({ revision: -1, key: "" });
	async function launch() {
		setPending(true);
		report("");
		try {
			if (request.current.revision !== revision)
				request.current = { revision, key: crypto.randomUUID() };
			const result = await post<{ run_id: string }>(scope, "start-run", {
				revision,
				request_key: request.current.key,
			});
			choose(result.run_id);
			request.current.revision = -1;
		} catch {
			report(
				"Could not confirm launch. Retry this version or reload to check run history.",
			);
		} finally {
			setPending(false);
		}
	}
	if (!rid && !ready) return null;
	return (
		<section
			aria-label="Mission Control"
			className="mt-6 min-w-0 border-t border-border pt-6"
		>
			<div className="mb-4 flex flex-wrap items-center justify-between gap-3">
				<h2 className="flex items-center gap-2 text-xl font-semibold text-white">
					<Activity className="text-cyan-300" />
					Mission Control
				</h2>
				{scope.editable && ready && (!rid || finished === rid) && (
					<Button disabled={pending} onClick={launch}>
						<Play size={15} />
						Run plan v{revision}
					</Button>
				)}
			</div>
			{error && <p role="alert">{error}</p>}
			{rid ? (
				<Monitor finish={finish} key={rid} scope={scope} rid={rid} />
			) : (
				<p>
					Start a local run to follow tasks and handoffs. A worker and Ollama
					must be running.
				</p>
			)}
		</section>
	);
}

function Monitor({
	scope,
	rid,
	finish,
}: {
	scope: Props;
	rid: string;
	finish: (id: string) => void;
}) {
	const { id, pid } = scope;
	const client = useQueryClient();
	const [data, set] = useState<Snapshot>();
	const [connection, status] = useState("Connecting");
	const [attempt, retry] = useState(0);
	const [list, view] = useState(false);
	const [filter, select] = useState("");
	const [notice, report] = useState("");
	const [output, show] = useState("");
	useEffect(() => {
		if (attempt > 0) status("Connecting");
		let closed = false,
			cursor = 0,
			delay = 500;
		let socket: WebSocket, timer: number;
		let events: Entry[] = [];
		function connect() {
			const origin =
				process.env.NEXT_PUBLIC_MISSION_ORIGIN ??
				(location.protocol === "https:"
					? `wss://${location.host}`
					: `ws://${location.hostname}:8000`);
			socket = new WebSocket(
				`${origin}/mission/${id}/${pid}/${rid}?cursor=${cursor}`,
			);
			socket.onmessage = (e) => {
				if (closed) return;
				const next: Snapshot = JSON.parse(e.data);
				events = events.concat(next.events);
				cursor = next.cursor;
				delay = 500;
				set({ ...next, events });
				status("Live");
			};
			socket.onclose = (e) => {
				if (closed) return;
				if (e.code === 1000) {
					status("Synced");
					finish(rid);
					client.invalidateQueries({ queryKey: ["project", id, pid] });
				} else if (e.code === 1008 || delay >= 8000) {
					status("Disconnected");
				} else {
					status("Reconnecting");
					timer = window.setTimeout(connect, delay);
					delay *= 2;
				}
			};
		}
		connect();
		return () => {
			closed = true;
			clearTimeout(timer);
			socket.close();
		};
	}, [id, pid, rid, attempt, client, finish]);
	async function action(cancel: boolean) {
		report("");
		try {
			const r = await post<{ output?: string }>(
				scope,
				cancel ? "cancel-run" : "run-result",
				{ run_id: rid },
			);
			if (r.output) show(r.output);
		} catch {
			report("Unable to update this run. Check your access or reload.");
		}
	}
	const selected = data?.tasks.find((t) => t.key === filter);
	const done = data?.tasks.filter((t) => t.status === "completed").length;
	const entries = data?.events
		.filter((e) => !filter || e.step === filter || e.to === filter)
		.slice()
		.reverse();
	return (
		<>
			<div className="flex flex-wrap items-center gap-3 text-xs">
				<code>RUN / {rid.slice(0, 8)}</code>
				<span role="status" className="text-cyan-300">
					{connection} · {data?.status}
				</span>
				{connection === "Disconnected" && (
					<Button
						onClick={() => {
							status("Connecting");
							retry(attempt + 1);
						}}
					>
						Reconnect
					</Button>
				)}
				{data && (
					<span>
						Plan v{data.revision} · {done}/{data.tasks.length} complete
					</span>
				)}
			</div>
			{data && (
				<>
					<progress
						aria-label="Completed tasks"
						className="my-3 h-1.5 w-full accent-cyan-400"
						value={done}
						max={data.tasks.length}
					/>
					<p>Budget {money(data.budget)} · Actual cost unavailable</p>
					{data.status === "queued" && (
						<p className="mt-2 text-amber-200">Waiting for a local worker.</p>
					)}
					{data.status === "failed" && (
						<p role="alert">
							Run failed. Check the worker and model before starting another
							run.
						</p>
					)}
					<div className="my-4 flex flex-wrap items-center gap-2">
						<Button variant="outline" onClick={() => view(!list)}>
							{list ? (
								<>
									<Network size={16} />
									Graph view
								</>
							) : (
								<>
									<List size={16} />
									List view
								</>
							)}
						</Button>
						<select
							aria-label="Filter timeline"
							className="min-h-11 max-w-full rounded-xl border border-border bg-sidebar px-3"
							value={filter}
							onChange={(e) => select(e.target.value)}
						>
							<option value="">All tasks</option>
							{data.tasks.map((t) => (
								<option key={t.key} value={t.key}>
									{t.key} · {t.owner}
								</option>
							))}
						</select>
						{scope.editable && ["running", "queued"].includes(data.status) && (
							<Button variant="outline" onClick={() => action(true)}>
								<Square size={14} />
								Cancel run
							</Button>
						)}
						{data.status === "completed" && (
							<Button onClick={() => action(false)}>View report</Button>
						)}
					</div>
					{notice && <p role="alert">{notice}</p>}
					{list ? (
						<ol>
							{data.tasks.map((t) => (
								<li
									key={t.key}
									className="border-b border-border py-3 wrap-anywhere"
								>
									<strong className="block mb-1 text-white">
										{t.key} · {t.title}
									</strong>{" "}
									<span className={tones[t.status]}>{t.status}</span>
									<p>
										{t.owner} · Requires {t.needs.join(", ") || "no tasks"} ·
										Cap {money(t.cap)}
									</p>
								</li>
							))}
						</ol>
					) : (
						<Graph tasks={data.tasks} focus={filter} select={select} />
					)}
					{selected && (
						<p className="mt-3 wrap-anywhere">
							{selected.title} · {selected.owner} · Requires{" "}
							{selected.needs.join(", ") || "no tasks"} · Cap{" "}
							{money(selected.cap)}
						</p>
					)}
					<h3 className="my-3 font-semibold text-white">
						Timeline · {entries?.length}
					</h3>
					<ol
						aria-label="Run timeline"
						className="max-h-48 overflow-auto rounded-xl bg-sidebar px-4"
					>
						{entries?.map((e) => (
							<li
								key={e.sequence}
								className="flex gap-3 border-b border-border py-2"
							>
								<code className="text-slate-400">#{e.sequence}</code>
								<span className="text-cyan-200">
									{e.step}
									{e.to && ` → ${e.to}`}
								</span>
								{e.kind.replace(".", " ")}
							</li>
						))}
					</ol>
					{output && (
						<pre className="mt-5 whitespace-pre-wrap wrap-anywhere">
							{output}
						</pre>
					)}
				</>
			)}
		</>
	);
}
