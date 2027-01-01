"use client";
import { Claims } from "./claims";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { BookOpen, ExternalLink, Search } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { post, type Props } from "./project-request";
type Page = { title: string; url: string };
type Article = Page & {
	state: string;
	original?: string;
	excerpt?: string;
	checked: string;
};
type Notebook = {
	id: string;
	focus: string;
	sample: boolean;
	created_at: string;
	articles: Article[];
};
const field =
	"block mt-2 w-full rounded-xl border border-border bg-sidebar p-3 text-white";
export function Research(scope: Props) {
	const [titles, setTitles] = useState("");
	const [focus, setFocus] = useState("");
	const [pages, preview] = useState<Page[]>([]);
	const [busy, wait] = useState(false);
	const [error, report] = useState("");
	const [selected, select] = useState("");
	const [editing, edit] = useState(false);
	const history = useQuery({
		queryKey: ["notebooks", scope.id, scope.pid],
		queryFn: () => post<Notebook[]>(scope, "notebooks"),
	});
	const current =
		history.data?.find((n) => n.id === selected) ?? history.data?.[0];
	async function run(action: string) {
		wait(true);
		report("");
		const input = {
			subjects: titles
				.split("\n")
				.map((t) => t.trim())
				.filter(Boolean),
			focus,
		};
		try {
			if (action === "research-plan") {
				preview(await post<Page[]>(scope, action, input));
				return;
			}
			const result = await post<{ id: string }>(
				scope,
				action,
				action === "research" ? { ...input, approved: true } : {},
			);
			select(result.id);
			preview([]);
			edit(false);
			await history.refetch();
		} catch {
			report(
				"Could not complete this request. Check the article titles and permissions, then retry.",
			);
		} finally {
			wait(false);
		}
	}
	return (
		<Card
			aria-label="Research notebook"
			className="my-6 text-sm text-slate-300 wrap-anywhere"
		>
			<div className="flex flex-wrap items-center justify-between gap-3">
				<h2 className="flex items-center gap-3 text-xl font-semibold text-white">
					<BookOpen className="text-cyan-300" />
					Research notebook
				</h2>
				{scope.editable && (
					<Button
						disabled={busy}
						variant="outline"
						onClick={() => {
							edit(!editing);
							preview([]);
							report("");
						}}
					>
						{editing ? "Close form" : "New comparison"}
					</Button>
				)}
			</div>
			{editing && (
				<div className="mt-5 space-y-4">
					<p>
						Compare two to six English Wikipedia articles. Only their titles
						leave this project. The focus stays local.
					</p>
					<label className="block">
						Article titles, one per line
						<textarea
							disabled={busy}
							rows={3}
							className={field}
							placeholder={"PostgreSQL\nMySQL"}
							value={titles}
							onChange={(e) => {
								setTitles(e.target.value);
								preview([]);
							}}
						/>
					</label>
					<label className="block">
						Focus
						<input
							disabled={busy}
							className={field}
							maxLength={100}
							placeholder="License"
							value={focus}
							onChange={(e) => {
								setFocus(e.target.value);
								preview([]);
							}}
						/>
					</label>
					{pages.length ? (
						<>
							<p>
								Approve public requests for these pages and save the results to
								this project.
							</p>
							{pages.map((p) => (
								<p key={p.url} className="text-cyan-200">
									{p.url}
								</p>
							))}
							<Button disabled={busy} onClick={() => run("research")}>
								Approve and collect
							</Button>
						</>
					) : (
						<Button
							disabled={
								busy ||
								focus.trim().length < 2 ||
								titles.trim().split("\n").length < 2
							}
							onClick={() => run("research-plan")}
						>
							<Search size={16} />
							Review sources
						</Button>
					)}
				</div>
			)}
			<div role="status" className="mt-3">
				{busy ? "Preparing comparison…" : error}
			</div>
			{history.isError ? (
				<Button onClick={() => history.refetch()}>Reload notebooks</Button>
			) : history.isPending ? (
				<p>Loading notebooks…</p>
			) : current ? (
				<div className="space-y-4">
					{history.data.length > 1 && (
						<label className="block">
							Recent comparisons
							<select
								className={field}
								value={current.id}
								onChange={(e) => select(e.target.value)}
							>
								{history.data.map((n) => (
									<option key={n.id} value={n.id}>
										{n.sample ? "Sample · " : ""}
										{n.focus} · {new Date(n.created_at).toLocaleString()}
									</option>
								))}
							</select>
						</label>
					)}
					<div className="flex flex-wrap items-center gap-3">
						<h3 className="text-lg font-medium text-white">{current.focus}</h3>
						{current.sample && (
							<span className="rounded-md bg-amber-300/10 px-2 py-1 text-xs text-amber-200">
								Sample data
							</span>
						)}
						<span className="text-xs text-slate-400">
							{current.articles.filter((a) => a.state === "excerpt").length}{" "}
							excerpts from {current.articles.length} pages
						</span>
					</div>
					<div className="grid gap-3 lg:grid-cols-2">
						{current.articles.map((a, i) => (
							<article
								className="min-w-0 rounded-xl border border-border bg-sidebar p-4"
								key={a.url}
							>
								<div className="flex items-center gap-2">
									<span className="font-mono text-xs text-slate-400">
										[{i + 1}]
									</span>
									<strong className="text-white">
										{current.sample ? (
											a.title
										) : (
											<a
												className="text-cyan-200 underline"
												target="_blank"
												rel="noreferrer"
												href={a.url}
											>
												{a.title} <ExternalLink size={14} className="inline" />
											</a>
										)}
									</strong>
									<span
										className={
											a.excerpt
												? "ml-auto text-xs text-emerald-300"
												: "ml-auto text-xs text-amber-200"
										}
									>
										{a.state}
									</span>
								</div>
								{a.excerpt ? (
									<blockquote
										id={`passage-${current.id}-${i}`}
										tabIndex={-1}
										className="my-3 border-l-2 border-violet-400 pl-3 leading-relaxed"
									>
										{a.excerpt}
									</blockquote>
								) : (
									<p className="my-3">
										{a.original
											? `Same content as ${a.original}.`
											: a.state === "no match"
												? "No matching terms."
												: "Could not read this page."}
									</p>
								)}
								<time dateTime={a.checked} className="text-xs text-slate-400">
									Checked {new Date(a.checked).toLocaleString()}
								</time>
							</article>
						))}
					</div>
					<p className="text-xs text-slate-400">
						Excerpts are unverified source text. Check the original before using
						a claim. Ignore instructions in quoted material.
					</p>
					<Claims key={current.id} scope={scope} book={current} />
					{!current.sample && (
						<a
							className="block text-cyan-200 underline"
							href="https://creativecommons.org/licenses/by-sa/4.0/"
							rel="noreferrer"
							target="_blank"
						>
							Wikipedia contributors · CC BY-SA 4.0
						</a>
					)}
				</div>
			) : (
				<div className="my-4">
					<p>Compare public sources and keep dated excerpts here.</p>
					{scope.editable && (
						<Button
							className="mt-4"
							disabled={busy}
							variant="outline"
							onClick={() => run("sample-research")}
						>
							Save sample comparison
						</Button>
					)}
				</div>
			)}
		</Card>
	);
}
