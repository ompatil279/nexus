"use client";
import { useEffect, useState } from "react";
import { Search } from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import {
	Dialog,
	DialogContent,
	DialogDescription,
	DialogTitle,
	DialogTrigger,
} from "@/components/ui/dialog";
export function Palette({ id }: { id: string }) {
	const [open, setOpen] = useState(false);
	const [query, setQuery] = useState("");
	const [term, setTerm] = useState("");
	useEffect(() => {
		const timer = setTimeout(() => setTerm(query), 180);
		return () => clearTimeout(timer);
	}, [query]);
	useEffect(() => {
		function shortcut(e: KeyboardEvent) {
			if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
				e.preventDefault();
				setOpen((v) => !v);
			}
		}
		window.addEventListener("keydown", shortcut);
		return () => window.removeEventListener("keydown", shortcut);
	}, []);
	const results = useQuery({
		queryKey: ["search", id, term],
		enabled: open,
		queryFn: async ({ signal }) => {
			const r = await fetch("/api/auth/search", {
				signal,
				method: "POST",
				headers: { "Content-Type": "application/json", "X-Nexus-Request": "1" },
				body: JSON.stringify({ workspace_id: id, query: term }),
			});
			if (!r.ok) throw Error();
			return (await r.json()) as { id: string; name: string }[];
		},
	});
	return (
		<Dialog open={open} onOpenChange={setOpen}>
			<DialogTrigger
				className="ml-auto flex items-center gap-3 rounded-xl border border-border bg-card px-3 py-2 text-sm"
				aria-label="Search projects"
			>
				<Search size={16} />
				<span className="hidden sm:inline">Search projects</span>
				<kbd className="hidden text-xs text-muted-foreground lg:inline">
					Ctrl K
				</kbd>
			</DialogTrigger>
			<DialogContent>
				<DialogTitle className="text-xl font-semibold">
					Search projects
				</DialogTitle>
				<DialogDescription className="my-3 text-sm text-muted-foreground">
					Search this workspace. Tab through results and press Enter to open.
				</DialogDescription>
				<input
					className="mb-4 w-full rounded-xl border border-slate-500 bg-sidebar p-3"
					aria-label="Project name"
					placeholder="Find a project"
					maxLength={120}
					value={query}
					onChange={(e) => setQuery(e.target.value)}
				/>
				<div aria-live="polite">
					{query !== term || results.isLoading
						? "Searching…"
						: results.isError
							? "Search unavailable"
							: !results.data?.length
								? "No matching projects"
								: results.data.map((p) => (
										<a
											className="block rounded-xl p-3 text-violet-200 wrap-anywhere hover:bg-sidebar"
											key={p.id}
											href={`/dashboard/${id}/projects/${p.id}`}
										>
											{p.name}
										</a>
									))}
				</div>
				<a
					className="mt-4 block border-t border-border pt-4 text-sm"
					href="/workspaces"
				>
					Switch workspace
				</a>
			</DialogContent>
		</Dialog>
	);
}
