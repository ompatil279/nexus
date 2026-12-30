"use client";
import { useState, useCallback, useEffect, type FormEvent } from "react";
import { Layers, Users, Plus, Mail } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, Skeleton } from "@/components/ui/card";
type Workspace = {
	id: string;
	name: string;
	organization_id: string;
	organization: string;
	role: string;
};
type Member = { user_id: string; name: string; role: string };
const field =
	"w-full rounded-xl border border-slate-500 bg-sidebar p-3 text-base";
async function api(action: string, data?: object) {
	const response = await fetch(`/api/auth/${action}`, {
		method: data ? "POST" : "GET",
		cache: "no-store",
		headers: { "Content-Type": "application/json", "X-Nexus-Request": "1" },
		body: data ? JSON.stringify(data) : undefined,
	});
	if (response.status === 401) location.replace("/account");
	const result = await response.json();
	if (!response.ok) throw Error(result.detail ?? "Request failed");
	return result;
}
export default function Workspaces() {
	const [items, setItems] = useState<Workspace[]>([]);
	const [workspace, setWorkspace] = useState<Workspace>();
	const [members, setMembers] = useState<Member[]>([]);
	const [busy, setBusy] = useState(true);
	const [error, setError] = useState("");
	const [code, setCode] = useState("");
	const load = useCallback(async (id?: string) => {
		setWorkspace(undefined);
		setMembers([]);
		setCode("");
		setItems([]);
		const list: Workspace[] = await api("workspaces");
		const selected = list.find((w) => w.id === id) ?? list[0];
		if (selected) {
			const roster = await api("members", { workspace_id: selected.id });
			setMembers(roster);
			setWorkspace(selected);
		}
		setItems(list);
	}, []);
	const run = useCallback(async (task: () => Promise<void>) => {
		setBusy(true);
		setError("");
		setCode("");
		try {
			await task();
		} catch (e) {
			setError(e instanceof Error ? e.message : "Try again.");
		} finally {
			setBusy(false);
		}
	}, []);
	useEffect(() => {
		document.title = "Workspaces · Nexus AI";
		void run(() =>
			load(new URLSearchParams(location.search).get("active") ?? undefined),
		);
	}, [run, load]);
	function submit(action: string, extra: object = {}) {
		return (event: FormEvent<HTMLFormElement>) => {
			event.preventDefault();
			const form = event.currentTarget;
			const body = { ...Object.fromEntries(new FormData(form)), ...extra };
			void run(async () => {
				const result = await api(action, body);
				form.reset();
				if (result.code) setCode(result.code);
				else await load(result.id ?? workspace?.id);
			});
		};
	}
	const manage = workspace && workspace.role !== "member";
	return (
		<main className="mx-auto max-w-5xl px-5 py-10">
			<header className="flex items-center justify-between text-sm">
				<a
					href="/"
					className="flex items-center gap-2 font-bold tracking-wider"
				>
					<Layers className="text-violet-400" /> NEXUS AI
				</a>
				<a className="text-violet-300" href="/account">
					My profile
				</a>
			</header>
			<h1 className="mt-12 mb-6 text-4xl font-semibold tracking-tight">
				Workspaces
			</h1>
			{error && (
				<div role="alert" className="my-4 text-rose-300">
					{error}{" "}
					<button
						type="button"
						className="underline"
						onClick={() => run(() => load())}
					>
						Reload
					</button>
				</div>
			)}
			{busy && !items.length && <Skeleton className="mb-5 h-20" />}
			<fieldset
				disabled={busy}
				className="grid min-w-0 gap-5 md:grid-cols-[1.4fr_1fr]"
			>
				<div className="min-w-0 space-y-5">
					{workspace ? (
						<Card id="members" key={workspace.id}>
							<label className="block text-sm text-slate-300">
								Active workspace
								<select
									value={workspace.id}
									className={`${field} mt-2`}
									onChange={(e) => {
										const id = e.currentTarget.value;
										void run(() => load(id));
									}}
								>
									{items.map((w) => (
										<option key={w.id} value={w.id}>
											{w.organization} / {w.name}
										</option>
									))}
								</select>
							</label>
							<Button asChild className="mt-4">
								<a href={`/dashboard/${workspace.id}`}>Open dashboard</a>
							</Button>
							<h2 className="mt-7 flex items-center gap-2 text-xl font-semibold">
								<Users className="text-violet-300" /> Organization members
							</h2>
							<p className="my-3 text-sm text-muted-foreground">
								Roles apply to every workspace in this organization.
							</p>
							{members.map((m) => (
								<div key={m.user_id} className="border-t border-border py-4">
									<p className="mb-2 wrap-anywhere font-semibold">
										{m.name} · {m.role}
									</p>
									{workspace.role === "owner" && (
										<form
											className="flex flex-wrap gap-2"
											onSubmit={submit("change", {
												workspace_id: workspace.id,
												user_id: m.user_id,
											})}
										>
											<select
												aria-label={`Role for ${m.name}`}
												name="role"
												defaultValue={m.role}
												className="rounded-lg border border-slate-500 bg-sidebar px-3"
											>
												<option value="owner">Owner</option>
												<option value="admin">Admin</option>
												<option value="member">Member</option>
												<option value="remove">Remove</option>
											</select>
											<Button variant="outline">Apply</Button>
										</form>
									)}
								</div>
							))}
						</Card>
					) : (
						!busy &&
						!error && (
							<Card>
								<h2 className="text-xl font-semibold">
									Create your first workspace
								</h2>
								<p className="mt-3 text-slate-300">
									Start an organization with a General workspace or use a
									private invitation code.
								</p>
							</Card>
						)
					)}
					{manage && (
						<Card key={`invite-${workspace.id}`}>
							<h2 className="mb-4 flex items-center gap-2 text-xl font-semibold">
								<Mail className="text-ring" /> Invite a teammate
							</h2>
							<form
								onSubmit={submit("invite", { workspace_id: workspace.id })}
								className="space-y-3"
							>
								<input
									aria-label="Invite email"
									placeholder="Teammate email"
									type="email"
									name="email"
									required
									className={field}
								/>
								<select aria-label="Invite role" name="role" className={field}>
									<option value="member">Member</option>
									{workspace.role === "owner" && (
										<option value="admin">Admin</option>
									)}
								</select>
								<Button>Create invitation</Button>
							</form>
							{code && (
								<div role="status" className="mt-4 text-sm">
									<p>
										Share privately with the invited person. Expires in 24
										hours.
									</p>
									<code className="block mt-3 break-all text-cyan-300">
										{code}
									</code>
								</div>
							)}
						</Card>
					)}
				</div>
				<div className="min-w-0 space-y-5">
					<Card>
						<h2 className="mb-4 text-xl font-semibold">New organization</h2>
						<form className="space-y-3" onSubmit={submit("create")}>
							<input
								className={field}
								required
								maxLength={80}
								name="name"
								aria-label="Organization name"
								placeholder="Organization name"
							/>
							<Button>
								<Plus size={16} />
								Create organization
							</Button>
						</form>
					</Card>
					{manage && (
						<Card key={workspace.id}>
							<h2 className="mb-4 text-xl font-semibold">New workspace</h2>
							<form
								className="space-y-3"
								onSubmit={submit("create", {
									organization_id: workspace.organization_id,
								})}
							>
								<input
									className={field}
									required
									maxLength={80}
									name="name"
									aria-label="Workspace name"
									placeholder="Workspace name"
								/>
								<Button variant="outline">Create workspace</Button>
							</form>
						</Card>
					)}
					<Card>
						<h2 className="mb-4 text-xl font-semibold">Join a team</h2>
						<form onSubmit={submit("join")} className="space-y-3">
							<input
								className={field}
								name="code"
								required
								minLength={32}
								maxLength={100}
								placeholder="Invitation code"
								aria-label="Invitation code"
							/>
							<Button variant="outline">Join organization</Button>
						</form>
					</Card>
				</div>
			</fieldset>
		</main>
	);
}
