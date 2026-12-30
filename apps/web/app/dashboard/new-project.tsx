"use client";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import {
	Dialog,
	DialogContent,
	DialogDescription,
	DialogTitle,
	DialogTrigger,
	DialogClose,
} from "@/components/ui/dialog";
export function NewProject({ id }: { id: string }) {
	const [error, setError] = useState(false);
	const [busy, setBusy] = useState(false);
	return (
		<Dialog>
			<DialogTrigger asChild>
				<Button>New project</Button>
			</DialogTrigger>
			<DialogContent>
				<DialogTitle className="text-xl font-semibold">
					Start a project
				</DialogTitle>
				<DialogDescription className="my-4 text-slate-300">
					The project is visible to your workspace. Your conversation stays
					private.
				</DialogDescription>
				<form
					onSubmit={async (e) => {
						e.preventDefault();
						const name = new FormData(e.currentTarget).get("name");
						setBusy(true);
						setError(false);
						try {
							const r = await fetch("/api/auth/new-project", {
								method: "POST",
								headers: {
									"Content-Type": "application/json",
									"X-Nexus-Request": "1",
								},
								body: JSON.stringify({ workspace_id: id, name }),
							});
							if (!r.ok) throw Error();
							location.assign(
								`/dashboard/${id}/projects/${(await r.json()).id}`,
							);
						} catch {
							setError(true);
							setBusy(false);
						}
					}}
				>
					<input
						required
						name="name"
						className="mb-5 w-full rounded-xl border border-slate-500 bg-sidebar p-3"
						aria-label="Project name"
						maxLength={80}
						placeholder="Project name"
					/>
					{error && (
						<p role="alert">
							Could not create the project. Check your access and name.
						</p>
					)}
					<Button disabled={busy}>Create project</Button>{" "}
					<DialogClose asChild>
						<Button type="button" variant="outline">
							Cancel
						</Button>
					</DialogClose>
				</form>
			</DialogContent>
		</Dialog>
	);
}
