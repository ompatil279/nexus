"use client";
import { Memory } from "./memory";
import { useState, useRef } from "react";
import { useQuery } from "@tanstack/react-query";
import Markdown from "react-markdown";
import { ArrowUp, Square, RotateCcw, Orbit } from "lucide-react";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

type Turn = {
	id: string;
	prompt: string;
	reply: string;
	state: "streaming" | "failed" | "complete" | "stopped";
};
type History = { models: string[]; turns: Turn[] };
async function post(action: string, body: object) {
	const result = await fetch(`/api/auth/${action}`, {
		method: "POST",
		headers: { "Content-Type": "application/json", "X-Nexus-Request": "1" },
		body: JSON.stringify(body),
		cache: "no-store",
	});
	if (!result.ok) throw Error("Request failed");
	return result;
}
export function Chat({ id, pid }: { id: string; pid: string }) {
	const [model, setModel] = useState("");
	const [chosen, choose] = useState<Record<string, number>>({});
	const [text, setText] = useState("");
	const [draft, setDraft] = useState<Turn>();
	const [error, setError] = useState("");
	const running = useRef(false);
	const scope = { workspace_id: id, project_id: pid };
	const history = useQuery<History>({
		queryKey: ["history", id, pid],
		queryFn: async () => (await post("history", scope)).json(),
		refetchInterval: (q) =>
			!draft && q.state.data?.turns.at(-1)?.state === "streaming"
				? 1500
				: false,
	});
	const turns = history.isError ? [] : (history.data?.turns ?? []);
	const view = draft
		? [...turns.filter((t) => t.id !== draft.id), draft]
		: turns;
	const last = view.at(-1);
	async function send(previous?: Turn) {
		if (running.current) return;
		const prompt = previous?.prompt ?? text.trim();
		if (!prompt) return;
		running.current = true;
		const key = previous?.id ?? crypto.randomUUID();
		setError("");
		setDraft({ id: key, prompt, reply: "", state: "streaming" });
		try {
			const response = await post("send", {
				...scope,
				prompt,
				memories: chosen,
				id: key,
				model: model || history.data?.models[0],
				retry: !!previous,
			});
			choose({});
			if (!previous) setText("");
			if (!response.body) throw Error();
			const reader = response.body
				.pipeThrough(new TextDecoderStream())
				.getReader();
			let buffer = "";
			while (true) {
				const { value, done } = await reader.read();
				if (done) break;
				const lines = (buffer + value).split("\n");
				buffer = lines.pop() ?? "";
				for (const line of lines) {
					if (!line) continue;
					const event = JSON.parse(line);
					if (event.type === "delta")
						setDraft((old) => old && { ...old, reply: old.reply + event.text });
					if (event.type === "error")
						setError("The model could not finish. Check Ollama and retry.");
				}
			}
		} catch {
			choose({});
			setError(
				"Connection interrupted. Check the saved reply before retrying.",
			);
		} finally {
			await history.refetch();
			setDraft(undefined);
			running.current = false;
		}
	}
	return (
		<Card className="mb-6">
			<div className="flex flex-wrap items-center justify-between gap-3">
				<h2 className="flex items-center gap-2 text-xl font-semibold">
					<Orbit className="text-violet-300" /> Project chat
				</h2>
				<label className="rounded-full bg-sidebar px-3 py-2 text-xs text-slate-300">
					Local ·{" "}
					<select
						aria-label="Local model"
						className="bg-sidebar"
						disabled={last?.state === "streaming"}
						value={model || history.data?.models[0] || ""}
						onChange={(e) => setModel(e.target.value)}
					>
						{history.data?.models.map((name) => (
							<option key={name}>{name}</option>
						))}
					</select>
				</label>
			</div>
			<p className="mt-2 text-sm text-muted-foreground">
				Private to your account in this project
			</p>
			{history.isError ? (
				<Button onClick={() => history.refetch()}>Reload conversation</Button>
			) : (
				<>
					<section
						className="my-6 max-h-[50vh] space-y-5 overflow-auto pr-2 text-sm leading-relaxed wrap-anywhere"
						aria-label="Conversation"
					>
						{!view.length && !history.isPending && (
							<p className="py-6 text-center text-slate-300">
								Ask your first question about this project.
							</p>
						)}
						{view.map((t) => (
							<article key={t.id}>
								<p className="ml-auto mb-3 w-fit max-w-[90%] rounded-2xl bg-violet-900/60 px-4 py-3 whitespace-pre-wrap">
									{t.prompt}
								</p>
								<div className="space-y-3 [&_pre]:overflow-x-auto [&_pre]:rounded-lg [&_pre]:bg-sidebar [&_pre]:p-4 [&_a]:underline [&_ul]:list-inside [&_ul]:list-disc">
									<Markdown skipHtml disallowedElements={["img"]}>
										{t.reply}
									</Markdown>
								</div>
								{t.state !== "complete" && (
									<small className="text-slate-300">{t.state}</small>
								)}
							</article>
						))}
					</section>
					{error && (
						<p role="alert" className="my-2 text-rose-300">
							{error}
						</p>
					)}
					{(last?.state === "stopped" || last?.state === "failed") && (
						<Button variant="outline" onClick={() => send(last)}>
							<RotateCcw size={16} />
							Retry reply
						</Button>
					)}
					<Memory id={id} pid={pid} chosen={chosen} choose={choose} />
					<form
						onSubmit={(e) => {
							e.preventDefault();
							void send();
						}}
						className="mt-3 flex items-end gap-2 rounded-xl border border-slate-500 bg-sidebar p-3"
					>
						<textarea
							className="min-w-0 flex-1 resize-y p-2"
							name="message"
							aria-label="Message"
							placeholder="Ask a question…"
							maxLength={16000}
							rows={2}
							value={text}
							onChange={(e) => setText(e.target.value)}
						/>
						{last?.state === "streaming" ? (
							<Button
								type="button"
								onClick={async () => {
									try {
										await post("stop", { ...scope, id: last.id });
										await history.refetch();
									} catch {
										setError("Unable to stop the reply. Try again.");
									}
								}}
							>
								<Square size={14} />
								Stop
							</Button>
						) : (
							<Button
								type="submit"
								disabled={!text.trim() || history.isPending}
								aria-label="Send message"
							>
								<ArrowUp size={18} />
							</Button>
						)}
					</form>
				</>
			)}
		</Card>
	);
}
