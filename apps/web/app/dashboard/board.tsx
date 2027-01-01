"use client";
import { Schedules } from "./schedules";
import { Executions } from "./executions";
import "@xyflow/react/dist/style.css";
import {
	ReactFlow,
	Background,
	Controls,
	Handle,
	Position,
	MarkerType,
	ReactFlowProvider,
	useReactFlow,
	type NodeProps,
	type Node,
} from "@xyflow/react";
import { useState, useEffect, useRef } from "react";
import {
	ArrowLeft,
	Download,
	Upload,
	Undo2,
	Layers,
	Trash2,
	Workflow,
	Plus,
	GitBranch,
	Check,
	LoaderCircle,
} from "lucide-react";
import { post, type Props } from "./project-request";

type Spec = {
	group: string;
	inputs: string[];
	output: string;
	ports: string[];
};
type Block = {
	id: string;
	kind: string;
	x: number;
	y: number;
	instruction: string;
};
type Link = { source: string; port: string; target: string };
type Graph = { version: 1; nodes: Block[]; edges: Link[] };
type Snapshot = {
	editable: boolean;
	types: Record<string, Spec>;
	revision: number;
	graph: Graph;
};
type FlowNode = Node<{ spec: Spec; block: Block; active: boolean }, "block">;
const control =
	"min-h-10 rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-slate-100 hover:border-violet-400 disabled:opacity-50";
const colors: Record<string, string> = {
	Logic: "#fbbf24",
	AI: "#c4b5fd",
	Research: "#67e8f9",
	Triggers: "#6ee7b7",
	Approval: "#fda4af",
};
function Tile({ data: { spec, block, active } }: NodeProps<FlowNode>) {
	const tint = colors[spec.group] ?? "#93c5fd";
	return (
		<div
			className="w-44 rounded-xl border bg-[#151b2b] p-3 text-white shadow-xl"
			style={{
				borderColor: active ? tint : "#384459",
				boxShadow: active ? `0 0 0 3px ${tint}33` : undefined,
			}}
		>
			{spec.inputs.length > 0 && (
				<Handle
					type="target"
					position={Position.Left}
					style={{ background: tint, width: 12, height: 12 }}
				/>
			)}
			<div
				className="flex items-center gap-2 text-[10px] uppercase tracking-widest"
				style={{ color: tint }}
			>
				<Layers size={13} />
				{spec.group}
			</div>
			<div className="mt-2 font-semibold text-sm">{block.kind}</div>
			{block.instruction && (
				<div className="mt-1 truncate text-xs text-slate-300">
					{block.instruction}
				</div>
			)}
			<div className="mt-2 text-xs text-slate-400">
				{spec.output} · {spec.ports.join(" / ")}
			</div>
			{spec.ports.map((p, i) => (
				<Handle
					key={p}
					type="source"
					id={p}
					title={p}
					position={Position.Right}
					style={{
						background: tint,
						width: 12,
						height: 12,
						top: `${((i + 1) * 100) / (spec.ports.length + 1)}%`,
					}}
				/>
			))}
		</div>
	);
}
const nodeTypes = { block: Tile };
const example: Graph = {
	version: 1,
	nodes: ["Manual", "Condition", "Agent", "Search"].map((kind, i) => ({
		id: String(i + 1),
		kind,
		instruction: [
			"Start review",
			"Enough evidence?",
			"Draft a brief",
			"Collect sources",
		][i],
		x: [0, 255, 530, 530][i],
		y: [115, 115, 0, 230][i],
	})),
	edges: [
		{ source: "1", port: "out", target: "2" },
		{ source: "2", port: "yes", target: "3" },
		{ source: "2", port: "no", target: "4" },
	],
};
export function Board({ id, pid }: { id: string; pid: string }) {
	const [snapshot, load] = useState<Snapshot>();
	const [failed, fail] = useState(false);
	useEffect(() => {
		post<Snapshot>({ id, pid, editable: false }, "workflow")
			.then(load)
			.catch(() => fail(true));
	}, [id, pid]);
	if (!snapshot)
		return (
			<main className="p-10">
				{failed
					? "Workflow unavailable. Check access and reload."
					: "Opening workflow…"}
			</main>
		);
	return (
		<ReactFlowProvider>
			<Editor
				initial={snapshot}
				scope={{ id, pid, editable: snapshot.editable }}
			/>
		</ReactFlowProvider>
	);
}
function Editor({ scope, initial }: { scope: Props; initial: Snapshot }) {
	const { types } = initial;
	const readOnly = !scope.editable;
	const [graph, draw] = useState(initial.graph);
	const [revision, version] = useState(initial.revision);
	const [saved, remember] = useState(initial.graph);
	const [saving, wait] = useState(false);
	const [paused, pause] = useState("");
	const [message, report] = useState("");
	const [history, stack] = useState<Graph[]>([]);
	const [active, select] = useState("");
	const [drag, move] = useState<Block>();
	const [filter, search] = useState("");
	const [busy, lock] = useState(false);
	const [port, pick] = useState("");
	const input = useRef<HTMLInputElement>(null);
	const flow = useReactFlow();
	const current = graph.nodes.find((n) => n.id === active);
	const dirty = graph !== saved;
	const pending = dirty || saving || busy;
	function centre() {
		setTimeout(
			() => flow.fitView({ padding: 0.16, maxZoom: 1, duration: 240 }),
			90,
		);
	}
	function change(next: Graph) {
		if (readOnly || busy) return;
		stack((h) => [...h.slice(-49), graph]);
		draw(next);
		report("");
	}
	useEffect(() => {
		if (!dirty || saving || paused || readOnly) return;
		const timeout = setTimeout(async () => {
			wait(true);
			try {
				const result = await post<{ revision: number }>(
					scope,
					"save-workflow",
					{ graph, revision },
				);
				version(result.revision);
				remember(graph);
			} catch (e) {
				pause(
					e instanceof Error
						? e.message
						: "Save failed. Export before leaving.",
				);
			} finally {
				wait(false);
			}
		}, 600);
		return () => clearTimeout(timeout);
	}, [graph, dirty, saving, paused, revision, readOnly, scope]);
	useEffect(() => {
		if (!pending) return;
		function warn(e: BeforeUnloadEvent) {
			e.preventDefault();
			e.returnValue = true;
		}
		window.addEventListener("beforeunload", warn);
		return () => window.removeEventListener("beforeunload", warn);
	}, [pending]);
	function add(kind: string, pos?: { x: number; y: number }) {
		if (!Object.hasOwn(types, kind) || graph.nodes.length >= 100)
			return report("Choose an available type. Maximum 100 nodes.");
		const i = graph.nodes.length;
		const block = {
			id: crypto.randomUUID(),
			kind,
			instruction: "",
			...(pos ?? { x: (i % 4) * 235, y: Math.floor(i / 4) * 175 }),
		};
		change({ ...graph, nodes: [...graph.nodes, block] });
		select(block.id);
		pick("");
		if (!pos) centre();
	}
	async function validate(next: unknown) {
		lock(true);
		try {
			const checked = await post<Graph>(scope, "validate-workflow", {
				revision,
				graph: next,
			});
			change(checked);
			select("");
			centre();
		} catch {
			report("Invalid workflow or incompatible ports. Edits preserved.");
		} finally {
			lock(false);
		}
	}
	async function restore(rev: number) {
		lock(true);
		try {
			const prior = await post<Snapshot>(scope, "workflow", { revision: rev });
			change(prior.graph);
			select("");
			centre();
		} catch {
			report("Cannot load this revision. Edits preserved.");
		} finally {
			lock(false);
		}
	}
	function connect(source: string, handle: string, target: string) {
		if (busy || readOnly) return;
		validate({
			...graph,
			edges: [...graph.edges, { source, port: handle, target }],
		});
	}
	function download() {
		const url = URL.createObjectURL(
			new Blob([JSON.stringify(graph, null, 2)], { type: "application/json" }),
		);
		const link = document.createElement("a");
		link.href = url;
		link.download = `nexus-workflow-${revision}.json`;
		link.click();
		setTimeout(() => URL.revokeObjectURL(url), 1000);
	}
	const nodes: FlowNode[] = graph.nodes.map((n) => ({
		id: n.id,
		position: drag?.id === n.id ? { x: drag.x, y: drag.y } : { x: n.x, y: n.y },
		type: "block",
		data: { block: n, spec: types[n.kind], active: n.id === active },
	}));
	const edges = graph.edges.map((e, i) => ({
		id: String(i),
		source: e.source,
		target: e.target,
		sourceHandle: e.port,
		label: e.port === "out" ? "" : e.port,
		labelStyle: { fill: "#ddd6fe", fontWeight: 600 },
		labelBgStyle: { fill: "#2c2454" },
		style: { stroke: "#9c8aff", strokeWidth: 2 },
		markerEnd: { type: MarkerType.ArrowClosed, color: "#9c8aff" },
	}));
	return (
		<main className="min-h-dvh bg-[#090d17] text-slate-200">
			<header className="flex flex-wrap items-center gap-3 border-b border-slate-800 bg-[#101522] p-4">
				<a
					aria-label="Back to project"
					href={`/dashboard/${scope.id}/projects/${scope.pid}`}
				>
					<ArrowLeft size={20} />
				</a>
				<Workflow className="text-violet-400" />
				<h1 className="font-semibold">Workflow builder</h1>
				<span
					className="flex items-center gap-1 text-xs text-cyan-200"
					role="status"
				>
					{pending ? <LoaderCircle size={14} /> : <Check size={14} />}
					{readOnly
						? "Read only"
						: paused
							? "Unsaved"
							: pending
								? "Saving…"
								: `Saved · v${revision}`}
				</span>
				<div className="ml-auto flex flex-wrap gap-2">
					<button
						type="button"
						className={control}
						disabled={!history.length || busy}
						onClick={() => {
							const old = history.at(-1);
							if (old) {
								draw(old);
								stack(history.slice(0, -1));
								select("");
								report("");
								centre();
							}
						}}
					>
						<Undo2 className="inline" size={15} /> Undo
					</button>
					<button
						type="button"
						className={control}
						disabled={readOnly || busy}
						onClick={() => input.current?.click()}
					>
						<Upload className="inline" size={15} /> Import
					</button>
					<input
						ref={input}
						hidden
						type="file"
						accept=".json"
						aria-label="Import workflow"
						onChange={async (e) => {
							const file = e.target.files?.[0];
							e.target.value = "";
							if (!file) return;
							try {
								if (file.size > 500000) throw Error();
								await validate(JSON.parse(await file.text()));
							} catch {
								report("Invalid JSON or file over 500 KB. Edits preserved.");
							}
						}}
					/>
					<button type="button" className={control} onClick={download}>
						<Download className="inline" size={15} /> Export
					</button>
					<select
						className={control}
						aria-label="Restore revision"
						disabled={readOnly || pending}
						value=""
						onChange={(e) => restore(Number(e.target.value))}
					>
						<option value="" disabled>
							Restore version
						</option>
						{Array.from({ length: revision }, (_, i) => revision - i).map(
							(rev) => (
								<option key={rev} value={rev}>
									v{rev}
								</option>
							),
						)}
					</select>
				</div>
			</header>
			{paused && (
				<div role="alert" className="p-3 text-amber-200">
					{paused}{" "}
					<button type="button" className={control} onClick={() => pause("")}>
						Retry save
					</button>
				</div>
			)}
			{message && (
				<div role="alert" className="p-3 text-amber-200">
					{message}
				</div>
			)}
			<div className="grid grid-cols-1 lg:grid-cols-[215px_minmax(0,1fr)_240px]">
				<aside className="min-w-0 border-r border-slate-800 bg-[#101522] p-4">
					<h2 className="font-semibold">Node library</h2>
					<input
						aria-label="Search nodes"
						placeholder="Find a node…"
						value={filter}
						onChange={(e) => search(e.target.value)}
						className={`${control} my-3 w-full`}
					/>
					<div className="flex gap-2 overflow-auto lg:block lg:h-[calc(100dvh-190px)]">
						{Object.keys(types)
							.filter((k) => k.toLowerCase().includes(filter.toLowerCase()))
							.map((kind, i, all) => (
								<div key={kind}>
									{types[all[i - 1]]?.group !== types[kind].group && (
										<h3 className="mb-2 mt-4 hidden text-[10px] uppercase tracking-widest text-slate-400 lg:block">
											{types[kind].group}
										</h3>
									)}
									<button
										className="mb-1 flex min-h-10 w-full items-center gap-2 whitespace-nowrap rounded-lg bg-slate-800/70 px-3 text-sm hover:bg-slate-700"
										draggable={!readOnly}
										onDragStart={(e) =>
											e.dataTransfer.setData("application/nexus", kind)
										}
										type="button"
										disabled={readOnly || busy}
										onClick={() => add(kind)}
									>
										<Plus
											size={15}
											color={colors[types[kind].group] ?? "#93c5fd"}
										/>
										{kind}
									</button>
								</div>
							))}
					</div>
				</aside>
				<section
					aria-label="Workflow canvas"
					className="relative h-[55dvh] min-h-96 lg:h-[calc(100dvh-75px)]"
					onDragOver={(e) => e.preventDefault()}
					onDrop={(e) => {
						e.preventDefault();
						add(
							e.dataTransfer.getData("application/nexus"),
							flow.screenToFlowPosition({ x: e.clientX, y: e.clientY }),
						);
					}}
				>
					<ReactFlow
						nodes={nodes}
						edges={edges}
						nodeTypes={nodeTypes}
						fitView
						minZoom={0.1}
						maxZoom={2}
						colorMode="dark"
						nodesDraggable={!readOnly && !busy}
						nodesConnectable={!readOnly && !busy}
						deleteKeyCode={null}
						onNodeClick={(_, n) => {
							select(n.id);
							pick("");
						}}
						onPaneClick={() => select("")}
						onNodeDrag={(_, n) => move({ ...n.data.block, ...n.position })}
						onNodeDragStop={(_, node) => {
							move(undefined);
							change({
								...graph,
								nodes: graph.nodes.map((n) =>
									n.id === node.id ? { ...n, ...node.position } : n,
								),
							});
						}}
						onConnect={(c) =>
							connect(c.source, c.sourceHandle ?? "out", c.target)
						}
					>
						<Background gap={22} color="#334155" />
						<Controls showInteractive={false} />
					</ReactFlow>
					{!graph.nodes.length && (
						<div className="absolute left-1/2 top-1/2 w-60 -translate-1/2 text-center">
							<GitBranch className="mx-auto mb-4 text-violet-300" size={36} />
							<h2 className="font-semibold">Start a workflow</h2>
							<p className="my-3 text-sm text-slate-400">
								Add a trigger from the library or try a branching example.
							</p>
							<button
								type="button"
								className={control}
								disabled={readOnly || busy}
								onClick={() => {
									change(example);
									centre();
								}}
							>
								Load example
							</button>
						</div>
					)}
				</section>
				<aside className="border-l border-slate-800 bg-[#101522] p-4 text-sm">
					<Schedules
						key={revision}
						scope={scope}
						revision={revision}
						disabled={pending || !revision}
					/>
					<Executions
						scope={scope}
						revision={revision}
						disabled={pending || !revision}
					/>
					<h2 className="mb-3 font-semibold">
						{current?.kind ?? "Workflow details"}
					</h2>
					<p className="text-xs text-slate-400">
						{graph.nodes.length} nodes · {graph.edges.length} connections
					</p>
					{!current ? (
						<p className="mt-5 text-slate-400">
							Select a node to edit its instructions and connections. Changes
							save automatically. Running a revision requires a worker.
						</p>
					) : (
						<fieldset disabled={readOnly || busy} className="mt-5 space-y-4">
							<p className="text-xs text-cyan-200">
								Input · {types[current.kind].inputs.join(", ") || "Trigger"}
								<br />
								Output · {types[current.kind].output}
							</p>
							<label className="block">
								Instructions
								<textarea
									className={`${control} mt-2 block w-full`}
									rows={4}
									maxLength={500}
									value={current.instruction}
									onChange={(e) =>
										change({
											...graph,
											nodes: graph.nodes.map((n) =>
												n.id === active
													? { ...n, instruction: e.target.value }
													: n,
											),
										})
									}
								/>
							</label>
							<label className="block">
								Output port
								<select
									className={`${control} mt-2 block w-full`}
									value={port || types[current.kind].ports[0]}
									onChange={(e) => pick(e.target.value)}
								>
									{types[current.kind].ports.map((p) => (
										<option key={p}>{p}</option>
									))}
								</select>
							</label>
							<select
								className={`${control} w-full`}
								aria-label="Connect to"
								value=""
								onChange={(e) =>
									connect(
										active,
										port || types[current.kind].ports[0],
										e.target.value,
									)
								}
							>
								<option value="" disabled>
									Connect to…
								</option>
								{graph.nodes.map(
									(n, i) =>
										n.id !== active && (
											<option key={n.id} value={n.id}>
												{i + 1} · {n.kind}
											</option>
										),
								)}
							</select>
							{graph.edges.map(
								(e, i) =>
									e.source === active && (
										<button
											key={edges[i].id}
											className={`${control} w-full`}
											type="button"
											onClick={() =>
												change({
													...graph,
													edges: graph.edges.filter((link) => link !== e),
												})
											}
										>
											Unlink {e.port} →{" "}
											{graph.nodes.find((n) => n.id === e.target)?.kind}
										</button>
									),
							)}
							<button
								type="button"
								className={control}
								onClick={() => {
									change({
										...graph,
										nodes: graph.nodes.filter((n) => n.id !== active),
										edges: graph.edges.filter(
											(e) => e.source !== active && e.target !== active,
										),
									});
									select("");
								}}
							>
								<Trash2 size={15} className="inline" /> Delete node
							</button>
						</fieldset>
					)}
				</aside>
			</div>
		</main>
	);
}
