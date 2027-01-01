"use client";
import { useState } from "react";
export default function Download() {
	const [message, report] = useState("");
	async function save() {
		report("Fetching file…");
		try {
			const r = await fetch("/api/auth/download", {
				method: "POST",
				body: JSON.stringify({ token: window.location.hash.slice(1) }),
				headers: { "Content-Type": "application/json", "X-Nexus-Request": "1" },
				cache: "no-store",
			});
			if (!r.ok) throw Error();
			const url = URL.createObjectURL(await r.blob());
			const link = document.createElement("a");
			link.download =
				r.headers.get("content-disposition")?.split('"')[1] || "export";
			link.href = url;
			link.click();
			setTimeout(() => URL.revokeObjectURL(url), 30000);
			report("Download started.");
		} catch {
			report("Unavailable. Check your sign-in or create a fresh link.");
		}
	}
	return (
		<main className="mx-auto mt-24 max-w-md space-y-5 rounded-2xl border border-border bg-card p-8">
			<h1 className="text-2xl font-semibold">Private export</h1>
			<p>
				Sign in with the account that created this link. The link expires after
				five minutes.
			</p>
			<button
				type="button"
				onClick={save}
				className="rounded-xl bg-violet-600 px-4 py-3 font-medium text-white"
			>
				Download file
			</button>
			<p role="status">{message}</p>
		</main>
	);
}
