"use client";
import { Research } from "../../../research";
import { Vault } from "../../../vault";
import { Chat } from "../../../chat";
import { Planner } from "../../../planner";
import {
	QueryClient,
	QueryClientProvider,
	useQuery,
} from "@tanstack/react-query";
import { useState } from "react";
import { Shell } from "../../../shell";
import { fetchData, Project } from "../../dashboard";
import { Card, Skeleton } from "@/components/ui/card";
function Body({ id, pid }: { id: string; pid: string }) {
	const q = useQuery({
		queryKey: ["project", id, pid],
		queryFn: () =>
			fetchData<{
				project: { name: string };
				runs: { id: string; plan_revision: number | null }[];
			}>("project", {
				workspace_id: id,
				project_id: pid,
			}),
	});
	const spaces = useQuery({
		queryKey: ["spaces"],
		queryFn: () => fetchData<{ id: string; role: string }[]>("workspaces"),
	});
	if (q.isError || spaces.isError)
		return (
			<main className="mx-auto max-w-lg p-8">
				<h1 className="text-2xl">Project unavailable</h1>
				<a href="/workspaces" className="mt-4 block text-violet-300">
					Return to workspaces
				</a>
			</main>
		);
	if (!q.data || !spaces.data) return <Skeleton className="h-52" />;
	return (
		<Shell
			id={id}
			role={spaces.data.find((w) => w.id === id)?.role ?? "member"}
			project={q.data.project.name}
		>
			<h1 className="mb-8 text-4xl font-semibold wrap-anywhere">
				{q.data.project.name}
			</h1>
			<a
				className="mb-6 inline-flex rounded-xl bg-primary px-4 py-3 text-sm font-semibold text-white"
				href={`/dashboard/${id}/projects/${pid}/workflow`}
			>
				Open workflow builder →
			</a>
			<a
				className="mb-6 ml-2 inline-flex rounded-xl border border-border px-4 py-3 text-sm font-semibold"
				href={`/dashboard/${id}/projects/${pid}/documents`}
			>
				Document Studio →
			</a>
			<a
				className="mb-6 ml-2 inline-flex rounded-xl border border-border px-4 py-3 text-sm font-semibold"
				href={`/dashboard/${id}/projects/${pid}/finance`}
			>
				Financial model →
			</a>
			<a
				className="mb-6 ml-2 inline-flex rounded-xl border border-border px-4 py-3 text-sm font-semibold"
				href={`/dashboard/${id}/projects/${pid}/data`}
			>
				AI Data Scientist →
			</a>
			<a
				className="mb-6 ml-2 inline-flex rounded-xl border border-border px-4 py-3 text-sm font-semibold"
				href={`/dashboard/${id}/projects/${pid}/decks`}
			>
				Presentation Studio →
			</a>
			<a
				className="mb-6 ml-2 inline-flex rounded-xl border border-border px-4 py-3 text-sm font-semibold"
				href={`/dashboard/${id}/projects/${pid}/code`}
			>
				Code Studio →
			</a>
			<a
				className="mb-6 ml-2 inline-flex rounded-xl border border-border px-4 py-3 text-sm font-semibold"
				href={`/dashboard/${id}/projects/${pid}/integrations`}
			>
				Integration Hub →
			</a>
			<Chat id={id} pid={pid} />
			<Vault
				id={id}
				pid={pid}
				editable={["owner", "admin"].includes(
					spaces.data.find((w) => w.id === id)?.role ?? "",
				)}
			/>
			<Research
				id={id}
				pid={pid}
				editable={["owner", "admin"].includes(
					spaces.data.find((w) => w.id === id)?.role ?? "",
				)}
			/>
			<Planner
				latest={q.data.runs.find((r) => r.plan_revision)?.id}
				id={id}
				pid={pid}
				editable={["owner", "admin"].includes(
					spaces.data.find((w) => w.id === id)?.role ?? "",
				)}
			/>
			<Card>
				<h2 className="text-xl font-semibold">Run history</h2>
				<Project wid={id} id={pid} />
			</Card>
		</Shell>
	);
}
export default function Detail({ id, pid }: { id: string; pid: string }) {
	const [client] = useState(
		() =>
			new QueryClient({
				defaultOptions: {
					queries: { retry: false, staleTime: 1000, gcTime: 0 },
				},
			}),
	);
	return (
		<QueryClientProvider client={client}>
			<Body id={id} pid={pid} />
		</QueryClientProvider>
	);
}
