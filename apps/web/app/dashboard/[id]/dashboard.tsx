"use client";
import { NewProject } from "../new-project";
import {
	QueryClient,
	QueryClientProvider,
	useQuery,
} from "@tanstack/react-query";
import { Shell } from "../shell";
import { useState } from "react";
import dynamic from "next/dynamic";
import {
	ArrowUpRight,
	Layers,
	Folder,
	Activity,
	Bot,
	Files,
	RefreshCw,
} from "lucide-react";
import { Card, Skeleton } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import {
	Dialog,
	DialogTrigger,
	DialogContent,
	DialogTitle,
	DialogDescription,
	DialogClose,
} from "@/components/ui/dialog";

const Chart = dynamic(() => import("./chart"), { ssr: false });
type Workspace = {
	id: string;
	name: string;
	organization: string;
	role: string;
};
type Summary = {
	totals: {
		tasks: number;
		completed: number;
		artifacts: number;
		agents: number;
		projects: number;
		events: number;
	};
	runs: { status: string; total: number }[];
	projects: { name: string; id: string; runs: number }[];
	workload: {
		id: string;
		name: string;
		role: string;
		assigned: number;
		completed: number;
		running: number;
	}[];
};
export async function fetchData<T>(path: string, body?: object): Promise<T> {
	const r = await fetch(`/api/auth/${path}`, {
		method: body ? "POST" : "GET",
		headers: { "X-Nexus-Request": "1", "Content-Type": "application/json" },
		cache: "no-store",
		body: body ? JSON.stringify(body) : undefined,
	});
	if (r.status === 401) location.replace("/account");
	if (!r.ok)
		throw Error("Workspace unavailable. Check your access and try again.");
	return r.json();
}
export function Project({ wid, id }: { wid: string; id: string }) {
	const q = useQuery({
		queryKey: ["project", wid, id],
		queryFn: () =>
			fetchData<{ runs: { id: string; status: string; tasks: number }[] }>(
				"project",
				{ workspace_id: wid, project_id: id },
			),
	});
	return q.isError ? (
		<p role="alert">{q.error.message}</p>
	) : q.data ? (
		<div>
			{q.data.runs.length === 0
				? "No runs yet."
				: q.data.runs.map((r) => (
						<div
							className="my-4 flex flex-wrap justify-between gap-3 text-sm"
							key={r.id}
						>
							<code>{r.id.slice(0, 8)}</code>
							<span>{r.status}</span>
							<span>
								{r.tasks} {r.tasks === 1 ? "task" : "tasks"}
							</span>
						</div>
					))}
		</div>
	) : (
		<Skeleton className="h-12" />
	);
}
function Overview({ id }: { id: string }) {
	const q = useQuery({
		queryKey: ["overview", id],
		queryFn: async () => {
			const [list, data] = await Promise.all([
				fetchData<Workspace[]>("workspaces"),
				fetchData<Summary>("dashboard", { workspace_id: id }),
			]);
			return { list, ...data };
		},
		refetchInterval: 15000,
	});
	if (q.isError)
		return (
			<Card>
				<p className="mb-4" role="alert">
					{q.error.message}
				</p>
				<Button onClick={() => q.refetch()}>Retry</Button>{" "}
				<a href="/workspaces">Workspaces</a>
			</Card>
		);
	if (!q.data) return <Skeleton className="h-72" />;
	const { totals, projects, workload, runs, list } = q.data;
	const active = list.find((w) => w.id === id);
	const stats = [
		{ label: "Projects", value: totals.projects, icon: Folder },
		{ label: "Agents", value: totals.agents, icon: Bot },
		{
			label: "Tasks completed",
			value: `${totals.completed} / ${totals.tasks}`,
			icon: Activity,
		},
		{ label: "Artifacts", value: totals.artifacts, icon: Files },
	];
	return (
		<Shell id={id} role={active?.role ?? "member"}>
			<header className="flex flex-wrap items-center justify-between gap-4">
				<a
					className="flex items-center gap-2 font-bold tracking-widest"
					href="/workspaces"
				>
					<Layers className="text-violet-400" />
					NEXUS AI
				</a>
				<select
					aria-label="Active workspace"
					className="max-w-full rounded-xl border border-border bg-card p-3 text-sm"
					value={id}
					onChange={(e) => location.assign(`/dashboard/${e.target.value}`)}
				>
					{list.map((w) => (
						<option key={w.id} value={w.id}>
							{w.organization} / {w.name}
						</option>
					))}
				</select>
				<NewProject id={id} />
			</header>
			<div className="my-9 flex flex-wrap items-end justify-between gap-4">
				<div>
					<p className="mb-2 text-sm font-medium text-violet-300">
						{active?.organization} · {active?.name}
					</p>
					<h1 className="text-4xl font-semibold tracking-tight">
						Command centre
					</h1>
				</div>
				<Button
					variant="outline"
					onClick={() => q.refetch()}
					disabled={q.isFetching}
				>
					<RefreshCw size={15} />
					Refresh
				</Button>
			</div>
			<div className="grid grid-cols-2 gap-3 md:grid-cols-4">
				{stats.map(({ icon: Icon, label, value }) => (
					<Card className="p-4" key={label}>
						<Icon className="mb-5 text-violet-300" size={21} />
						<p className="text-3xl font-semibold">{value}</p>
						<p className="mt-2 text-sm text-slate-300">{label}</p>
					</Card>
				))}
			</div>
			{totals.projects === 0 ? (
				<Card className="mt-5 text-center">
					<h2 className="text-xl font-semibold">No projects yet</h2>
					<p className="my-4 text-muted-foreground">
						Runs and activity will appear here when this workspace has projects.
					</p>
					<Button asChild variant="outline">
						<a href="/workspaces">Manage workspaces</a>
					</Button>
				</Card>
			) : (
				<div className="mt-5 grid gap-5 md:grid-cols-2">
					<Card>
						<h2 className="text-lg font-semibold">Run status</h2>
						{runs.length ? (
							<div className="mt-5 flex flex-wrap items-center gap-7">
								<Chart data={runs} />
								<ul>
									{runs.map((r) => (
										<li key={r.status} className="my-2 capitalize">
											{r.status} · {r.total}
										</li>
									))}
								</ul>
							</div>
						) : (
							<p>No runs yet.</p>
						)}
					</Card>
					<Card>
						<h2 className="mb-4 text-lg font-semibold">Agent workload</h2>
						{workload.length === 0
							? "No agents assigned."
							: workload.map((a) => (
									<div key={a.id} className="mt-4">
										<b>{a.name}</b> · {a.role}
										<p className="my-2 text-sm text-muted-foreground">
											{a.running} running · {a.completed} completed ·{" "}
											{a.assigned} assigned
										</p>
										<progress
											aria-label={a.name}
											className="h-2 w-full accent-violet-500"
											value={a.completed}
											max={a.assigned || 1}
										/>
									</div>
								))}
					</Card>
					<Card className="md:col-span-2">
						<h2 className="mb-4 text-lg font-semibold">Recent projects</h2>
						{projects.map((p) => (
							<Dialog key={p.id}>
								<DialogTrigger className="flex w-full items-center justify-between gap-4 border-t border-border py-4 text-left">
									<span className="wrap-anywhere">{p.name}</span>
									<span className="flex shrink-0 items-center gap-2 text-sm text-violet-300">
										{p.runs} {p.runs === 1 ? "run" : "runs"}{" "}
										<ArrowUpRight size={16} />
									</span>
								</DialogTrigger>
								<DialogContent>
									<DialogTitle className="text-xl font-semibold">
										{p.name}
									</DialogTitle>
									<DialogDescription className="text-muted-foreground">
										Latest runs and task counts
									</DialogDescription>
									<Project id={p.id} wid={id} />
									<a
										className="block my-4 text-violet-300"
										href={`/dashboard/${id}/projects/${p.id}`}
									>
										Open project
									</a>
									<DialogClose asChild>
										<Button variant="outline">Close</Button>
									</DialogClose>
								</DialogContent>
							</Dialog>
						))}
					</Card>
				</div>
			)}
			<footer className="mt-5 text-sm text-muted-foreground">
				{totals.events} recorded {totals.events === 1 ? "event" : "events"} ·
				Updates every 15 seconds
			</footer>
		</Shell>
	);
}
export default function Dashboard({ id }: { id: string }) {
	const [client] = useState(
		() =>
			new QueryClient({
				defaultOptions: { queries: { retry: false, gcTime: 0 } },
			}),
	);
	return (
		<QueryClientProvider client={client}>
			<Overview id={id} />
		</QueryClientProvider>
	);
}
