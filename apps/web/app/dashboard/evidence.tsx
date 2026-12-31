"use client";
import { useState } from "react";
import { BookOpen, Search } from "lucide-react";
import { Button } from "@/components/ui/button";
import { post, type Props } from "./project-request";

type Citation = {
	name: string;
	version: number;
	source: string;
	location: string;
	offset: number;
	excerpt: string;
};
type Result = {
	mode: "selected" | "passage" | "fallback";
	answer: string | null;
	passages: number;
	citations: Citation[];
};

export function Evidence({ scope }: { scope: Props }) {
	const [compose, toggle] = useState(false);
	const [question, write] = useState("");
	const [result, set] = useState<Result>();
	const [busy, wait] = useState(false);
	const [error, report] = useState("");
	async function ask() {
		if (busy || question.trim().length < 3) return;
		wait(true);
		set(undefined);
		report("");
		try {
			set(
				await post<Result>(scope, "ask-vault", {
					question: question.trim(),
					compose,
				}),
			);
		} catch (e) {
			report(e instanceof Error ? e.message : "Search failed. Try again.");
		} finally {
			wait(false);
		}
	}
	return (
		<div className="my-5 rounded-2xl border border-border bg-sidebar p-4">
			<form
				onSubmit={(e) => {
					e.preventDefault();
					void ask();
				}}
			>
				<label className="font-semibold text-white" htmlFor="vault-question">
					Ask your sources
				</label>
				<div className="my-3 flex flex-wrap gap-2">
					<input
						id="vault-question"
						className="min-h-11 w-full min-w-0 flex-1 basis-64 rounded-xl border border-border bg-card px-3 text-white"
						required
						minLength={3}
						maxLength={400}
						placeholder="What evidence do you need?"
						disabled={busy}
						value={question}
						onChange={(e) => {
							write(e.target.value);
							set(undefined);
							report("");
						}}
					/>
					<Button disabled={busy || question.trim().length < 3}>
						<Search size={16} />
						{busy ? "Searching…" : "Find evidence"}
					</Button>
				</div>
				<label className="mb-3 flex items-center gap-2">
					<input
						type="checkbox"
						disabled={busy}
						checked={compose}
						onChange={(e) => {
							toggle(e.target.checked);
							set(undefined);
						}}
					/>{" "}
					Select a short quote with local Ollama
				</label>
				<p className="text-xs">
					Latest ready version of each file · Local search
				</p>
			</form>
			{error && (
				<p role="alert" className="mt-3 text-rose-300">
					{error}
				</p>
			)}
			{result && (
				<div aria-live="polite" className="mt-4 border-t border-border pt-4">
					<p className="flex items-center gap-2 text-xs text-cyan-300">
						<BookOpen size={16} />
						{result.passages} passages searched
					</p>
					{result.answer ? (
						<>
							<h3 className="my-3 font-semibold text-white">
								{result.mode === "selected"
									? "Local model selection [1]"
									: result.mode === "fallback"
										? "No verified selection · Showing source [1]"
										: "Best matching passage [1]"}
							</h3>
							<blockquote className="whitespace-pre-wrap wrap-anywhere border-l-2 border-primary pl-4 leading-6">
								{result.answer}
							</blockquote>
							<ol className="mt-4 space-y-2">
								{result.citations.map((c, i) => (
									<li key={c.source + c.location}>
										<details className="rounded-xl border border-border bg-card p-3">
											<summary className="cursor-pointer wrap-anywhere text-violet-200">
												[{i + 1}] {c.name} · v{c.version} · {c.location}
											</summary>
											<p className="my-2 text-xs">
												Source {c.source.slice(0, 8)} · Character {c.offset + 1}
											</p>
											<p className="whitespace-pre-wrap wrap-anywhere">
												{c.excerpt}
											</p>
										</details>
									</li>
								))}
							</ol>
						</>
					) : (
						<p className="mt-3 text-amber-200">
							No supporting passage found. Try a different question or add a
							source.
						</p>
					)}
				</div>
			)}
		</div>
	);
}
