"use client";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ScanSearch } from "lucide-react";
import { Button } from "@/components/ui/button";
import { post, type Props } from "./project-request";
type Citation = { index: number; start: number; quote: string; stance: string };
type Result = {
	id: string;
	statement: string;
	assessment: {
		status: string;
		review: boolean;
		unsupported_number: boolean;
		evidence: Citation[];
	};
};
type Book = { id: string; sample: boolean; articles: { title: string }[] };
export function Claims({ scope, book }: { scope: Props; book: Book }) {
	const [draft, write] = useState("");
	const [busy, wait] = useState(false);
	const [message, report] = useState("");
	const body = { notebook_id: book.id };
	const list = useQuery({
		queryKey: ["claims", scope.id, scope.pid, book.id],
		queryFn: () => post<Result[]>(scope, "claims", body),
	});
	async function check() {
		wait(true);
		report("");
		try {
			const result = await post<Result["assessment"]>(scope, "check-claim", {
				...body,
				statement: draft.trim(),
			});
			report(
				result.review ? "Review required." : "Found in the selected notebook.",
			);
			write("");
			await list.refetch();
		} catch {
			report("Claim could not be checked. Review access and retry.");
		} finally {
			wait(false);
		}
	}
	return (
		<section
			aria-label="Claim checks"
			className="space-y-4 border-t border-border pt-5"
		>
			<div className="flex items-center gap-2">
				<ScanSearch className="text-violet-300" />
				<h3 className="text-lg font-semibold text-white">Claim checks</h3>
				{book.sample && (
					<span className="ml-auto text-xs text-amber-200">Sample data</span>
				)}
			</div>
			<p>
				Compare one sentence with this notebook. An exact match shows what a
				source says. It does not establish the claim as fact.
			</p>
			{scope.editable && (
				<form
					onSubmit={(e) => {
						e.preventDefault();
						if (!busy) check();
					}}
				>
					<label className="block">
						Claim
						<textarea
							required
							minLength={3}
							maxLength={600}
							value={draft}
							disabled={busy}
							onChange={(e) => write(e.target.value)}
							className="my-2 block w-full rounded-xl border border-border bg-sidebar p-3 text-white"
							placeholder="Paste a sentence or check a figure"
						/>
					</label>
					<div className="flex flex-wrap items-center gap-3">
						<Button disabled={busy || draft.trim().length < 3}>
							Check claim
						</Button>
						<span role="status">{busy ? "Comparing…" : message}</span>
					</div>
				</form>
			)}
			{list.isError ? (
				<Button onClick={() => list.refetch()}>Reload claims</Button>
			) : (
				list.data?.map(({ id, statement, assessment: a }) => (
					<article
						key={id}
						className="rounded-xl border border-border bg-sidebar p-4"
					>
						<div className="flex flex-wrap items-center gap-2">
							<strong className="text-white">{statement}</strong>
							<span
								className={
									a.review
										? "rounded-md bg-amber-300/10 px-2 py-1 text-xs text-amber-200"
										: "rounded-md bg-emerald-300/10 px-2 py-1 text-xs text-emerald-200"
								}
							>
								{a.status}
							</span>
						</div>
						{a.review && (
							<p className="mt-2 text-amber-200">
								{a.unsupported_number
									? "Unsupported number. "
									: !a.evidence.length
										? "No matching citation. "
										: "Evidence disagrees or is ambiguous. "}
								Needs review.
							</p>
						)}
						{a.evidence.map((e) => (
							<div
								key={`${e.index}-${e.start}`}
								className="mt-3 border-l-2 border-violet-400 pl-3"
							>
								<a
									href={`#passage-${book.id}-${e.index}`}
									className="text-cyan-200 underline"
								>
									[{e.index + 1}] {book.articles[e.index].title} · {e.stance}
								</a>
								<blockquote className="mt-1">{e.quote}</blockquote>
							</div>
						))}
					</article>
				))
			)}
		</section>
	);
}
