"use client";
import { Evidence } from "./evidence";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Archive, FileText, Trash2, UploadCloud } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { post, type Props } from "./project-request";

type Source = {
	id: string;
	name: string;
	version: number;
	state: string;
	bytes: number;
	created_at: string;
	digest: string;
	origin: string;
	failure: string | null;
};
const colors: Record<string, string> = {
	ready: "text-emerald-300",
	failed: "text-rose-300",
	queued: "text-amber-300",
	deleting: "text-amber-300",
};
export function Vault(scope: Props) {
	const [busy, wait] = useState(false);
	const [message, report] = useState("");
	const [confirm, ask] = useState("");
	const q = useQuery({
		queryKey: ["sources", scope.id, scope.pid],
		queryFn: () => post<Source[]>(scope, "sources"),
		refetchInterval: (q) =>
			q.state.data?.some((s) => !["ready", "failed"].includes(s.state))
				? 1500
				: false,
	});
	const feeds = useQuery({
		queryKey: ["feeds", scope.id, scope.pid],
		enabled: scope.editable,
		queryFn: () =>
			post<{ label: string; kind: string }[]>(scope, "source-catalog"),
	});
	async function loadFeed(label: string) {
		wait(true);
		report("Reading approved source…");
		try {
			const r = await post<{ duplicate: boolean }>(scope, "import-source", {
				label,
			});
			report(r.duplicate ? "This version already exists." : "Import queued.");
			await q.refetch();
		} catch {
			report("Source unavailable. Confirm the connection and try again.");
		} finally {
			wait(false);
		}
	}
	async function send(files: File[]) {
		if (!files.length) return;
		if (files.length > 10) {
			report("Choose up to ten files per batch.");
			return;
		}
		wait(true);
		let added = 0,
			duplicates = 0;
		const rejected: string[] = [];
		for (const file of files) {
			report(`Sending ${file.name}…`);
			try {
				if (!file.size || file.size > 5242880)
					throw Error("Size must be between one byte and 5 MiB.");
				const params = new URLSearchParams({
					workspace_id: scope.id,
					project_id: scope.pid,
				});
				const r = await fetch(`/api/auth/upload-source?${params}`, {
					method: "POST",
					headers: {
						"X-Nexus-Request": "1",
						"X-Source-Name": encodeURIComponent(file.name),
					},
					body: file,
				});
				const result = await r.json();
				if (!r.ok) throw Error(result.detail || "Upload failed.");
				if (result.duplicate) duplicates++;
				else added++;
			} catch (e) {
				rejected.push(
					`${file.name} — ${e instanceof Error ? e.message : "Upload failed."}`,
				);
			}
		}
		report(
			`${added} queued · ${duplicates} duplicate · ${rejected.length} rejected. ${rejected.join(" ")}`,
		);
		await q.refetch();
		wait(false);
	}
	async function remove(id: string) {
		wait(true);
		try {
			await post(scope, "delete-source", { source_id: id });
			report("Deletion queued.");
			ask("");
			await q.refetch();
		} catch {
			report("Unable to delete this version. Refresh and try again.");
		} finally {
			wait(false);
		}
	}
	return (
		<Card className="mb-6 min-w-0 text-sm text-slate-300">
			<section aria-label="Knowledge Vault">
				<h2 className="flex items-center gap-2 text-xl font-semibold text-white">
					<Archive className="text-cyan-300" />
					Knowledge Vault
				</h2>
				<p className="mt-2">Private to this project · Latest 100 versions</p>
				{scope.editable && (
					<label className="my-5 flex cursor-pointer flex-col items-center gap-2 rounded-xl border border-dashed border-violet-400/60 bg-violet-500/5 p-5 text-center focus-within:ring-2 focus-within:ring-cyan-300">
						<UploadCloud className="text-violet-300" />
						<span className="font-semibold text-white">Choose documents</span>
						<span className="text-xs">
							PDF, DOCX, PPTX, XLSX, CSV, TXT or MD · Up to 10 files, 5 MiB each
						</span>
						<input
							className="sr-only"
							aria-label="Choose documents"
							disabled={busy}
							type="file"
							multiple
							accept=".pdf,.docx,.pptx,.xlsx,.csv,.txt,.md"
							onChange={(e) => {
								const files = Array.from(e.target.files ?? []);
								e.target.value = "";
								void send(files);
							}}
						/>
					</label>
				)}
				{scope.editable &&
					feeds.data?.map((f) => (
						<Button
							variant="outline"
							className="mr-2 mb-3 max-w-full wrap-anywhere"
							key={f.label}
							disabled={busy}
							onClick={() => loadFeed(f.label)}
						>
							Import {f.label} · {f.kind}
						</Button>
					))}
				{q.data?.some((s) => s.state === "ready") && (
					<Evidence
						key={q.data.map((s) => s.id + s.state).join(":")}
						scope={scope}
					/>
				)}
				<p role="status" className="wrap-anywhere">
					{message}
				</p>
				{q.isError ? (
					<Button onClick={() => q.refetch()}>Reload sources</Button>
				) : !q.data ? (
					<p>Loading sources…</p>
				) : !q.data.length ? (
					<p className="mt-3">No sources yet.</p>
				) : (
					<ul>
						{q.data.map((s) => (
							<li
								className="mt-3 flex flex-wrap items-center gap-3 rounded-xl border border-border bg-sidebar p-4"
								key={s.id}
								id={`source-${s.id}`}
							>
								<FileText className="text-violet-300" size={20} />
								<div className="min-w-0 flex-1 basis-44 wrap-anywhere">
									<strong className="text-white">{s.name}</strong> · v
									{s.version}
									<p className="mt-1 text-xs">
										{s.bytes.toLocaleString()} bytes ·{" "}
										{new Date(s.created_at).toLocaleDateString()} ·{" "}
										<code>{s.digest.slice(0, 10)}</code> · {s.origin}
									</p>
									{s.failure && (
										<p className="mt-2 text-rose-300">{s.failure}</p>
									)}
								</div>
								<span className={colors[s.state] ?? "text-slate-300"}>
									{s.state}
								</span>
								{scope.editable &&
									!["uploading", "deleting"].includes(s.state) &&
									(confirm === s.id ? (
										<>
											<Button disabled={busy} onClick={() => remove(s.id)}>
												Delete version
											</Button>
											<Button variant="outline" onClick={() => ask("")}>
												Keep
											</Button>
										</>
									) : (
										<Button
											disabled={busy}
											variant="outline"
											aria-label={`Delete ${s.name} v${s.version}`}
											onClick={() => ask(s.id)}
										>
											<Trash2 size={16} />
										</Button>
									))}
							</li>
						))}
					</ul>
				)}
			</section>
		</Card>
	);
}
