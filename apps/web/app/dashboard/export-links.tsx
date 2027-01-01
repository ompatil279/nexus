"use client";
import { useState } from "react";
import { post, type Props } from "./project-request";
type Grant = { filename: string; expires_at: string; token: string };
export function ExportLinks({
	scope,
	action,
	formats,
	data,
}: {
	scope: Props;
	action: string;
	formats: string[];
	data: object;
}) {
	const [grant, link] = useState<Grant>();
	const [message, report] = useState("");
	const [busy, wait] = useState(false);
	async function create(format: string) {
		wait(true);
		link(undefined);
		report("Preparing…");
		try {
			link(await post<Grant>(scope, action, { ...data, format }));
			report("");
		} catch {
			report("Export unavailable. Check the saved revision and retry.");
		} finally {
			wait(false);
		}
	}
	return (
		<section
			className="space-y-3 rounded-xl border border-slate-700 bg-slate-900 p-4 text-sm text-slate-100"
			aria-label="Private exports"
		>
			<h2 className="font-semibold">Export saved version</h2>
			<div className="flex flex-wrap gap-2">
				{formats.map((format) => (
					<button
						key={format}
						disabled={busy}
						type="button"
						className="min-h-10 rounded-lg border border-slate-600 px-3 hover:bg-violet-900"
						onClick={() => create(format)}
					>
						{format.toUpperCase()}
					</button>
				))}
			</div>
			{message && <p role="status">{message}</p>}
			{grant && (
				<div className="space-y-2">
					<a
						className="block text-cyan-200 underline"
						href={`/download#${grant.token}`}
						target="_blank"
						rel="noreferrer"
					>
						{grant.filename}
					</a>
					<p className="text-xs text-slate-400">
						Only you can open this link. Expires at{" "}
						{new Date(grant.expires_at).toLocaleTimeString()}.
					</p>
				</div>
			)}
		</section>
	);
}
