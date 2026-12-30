"use client";
import { useEffect, useState, type FormEvent } from "react";
import { Layers, ArrowRight } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, Skeleton } from "@/components/ui/card";

type Profile = {
	email: string;
	display_name: string | null;
	focus: string | null;
};
type Mode =
	"signup" | "login" | "preferences" | "account" | "checking" | "retry";
const headings = {
	signup: "Create an account",
	login: "Welcome back",
	preferences: "Set up your profile",
	account: "Your profile",
	checking: "Checking session…",
	retry: "Connection interrupted",
};
const field =
	"mt-2 block w-full rounded-xl border border-slate-500 bg-sidebar p-3 text-base";
async function request(action: string, data?: object) {
	return fetch(`/api/auth/${action}`, {
		method: data ? "POST" : "GET",
		cache: "no-store",
		headers: { "Content-Type": "application/json", "X-Nexus-Request": "1" },
		body: data ? JSON.stringify(data) : undefined,
	});
}
export default function Account() {
	const [mode, setMode] = useState<Mode>("checking");
	const [user, setUser] = useState<Profile>();
	const [error, setError] = useState("");
	const [busy, setBusy] = useState(false);
	useEffect(() => {
		document.title = `${headings[mode]} · Nexus AI`;
	}, [mode]);
	useEffect(() => {
		if (mode !== "checking") return;
		let current = true;
		async function load() {
			try {
				const response = await request("session");
				if (!current) return;
				if (response.status === 401) {
					setUser(undefined);
					setMode("signup");
					return;
				}
				if (!response.ok) throw Error();
				const profile = await response.json();
				if (current) {
					setUser(profile);
					setMode(profile.display_name ? "account" : "preferences");
				}
			} catch {
				if (current) setMode("retry");
			}
		}
		void load();
		return () => {
			current = false;
		};
	}, [mode]);
	async function submit(event: FormEvent<HTMLFormElement>) {
		event.preventDefault();
		if (busy) return;
		const logout =
			mode === "account" ||
			(event.nativeEvent as SubmitEvent).submitter?.id === "logout";
		const payload = logout
			? {}
			: Object.fromEntries(new FormData(event.currentTarget));
		setBusy(true);
		setError("");
		try {
			const response = await request(logout ? "logout" : mode, payload);
			if (response.ok) {
				setMode("checking");
				return;
			}
			if (response.status === 401 && mode === "preferences") {
				setMode("login");
				setUser(undefined);
				setError("Session expired. Sign in again.");
				return;
			}
			setError((await response.json()).detail || "Please try again.");
		} catch {
			setError("Could not reach Nexus. Check your connection and try again.");
		} finally {
			setBusy(false);
		}
	}
	const auth = mode === "signup" || mode === "login";
	return (
		<main className="mx-auto flex min-h-dvh max-w-lg flex-col justify-center gap-8 px-5 py-12">
			<a
				className="flex w-fit items-center gap-2 text-lg font-bold tracking-wider"
				href="/"
			>
				<Layers className="text-violet-400" />
				NEXUS AI
			</a>
			<Card className="shadow-2xl">
				<h1 className="mb-4 text-3xl font-semibold tracking-tight">
					{headings[mode]}
				</h1>
				{mode === "checking" ? (
					<Skeleton className="h-24" />
				) : mode === "retry" ? (
					<Button onClick={() => setMode("checking")}>Try again</Button>
				) : (
					<form key={mode} className="space-y-5" onSubmit={submit}>
						{auth ? (
							<>
								<label className="block">
									Email
									<input
										name="email"
										autoComplete="email"
										type="email"
										className={field}
										required
									/>
								</label>
								<label className="block">
									Password
									<input
										type="password"
										name="password"
										className={field}
										autoComplete={
											mode === "login" ? "current-password" : "new-password"
										}
										required
										minLength={12}
										maxLength={128}
										aria-describedby="rules"
									/>
								</label>
								<p id="rules" className="text-sm text-muted-foreground">
									Use 12 to 128 characters.
								</p>
							</>
						) : mode === "preferences" ? (
							<>
								<label className="block">
									Display name
									<input
										className={field}
										name="display_name"
										required
										maxLength={60}
										defaultValue={user?.display_name ?? ""}
									/>
								</label>
								<label className="block">
									Primary focus
									<select
										className={field}
										name="focus"
										defaultValue={user?.focus ?? "research"}
									>
										<option value="research">Research</option>
										<option value="engineering">Engineering</option>
										<option value="operations">Operations</option>
									</select>
								</label>
							</>
						) : (
							<div className="space-y-2 wrap-anywhere">
								<h2 className="text-xl">{user?.display_name}</h2>
								<p className="text-muted-foreground">{user?.email}</p>
								<p className="capitalize">{user?.focus}</p>
								<Button asChild className="mr-3">
									<a href="/workspaces">Workspaces</a>
								</Button>
								<Button
									type="button"
									disabled={busy}
									onClick={() => setMode("preferences")}
								>
									Edit profile
								</Button>
							</div>
						)}
						{error && (
							<p role="alert" className="text-rose-300">
								{error}
							</p>
						)}
						<Button
							disabled={busy}
							type="submit"
							className="w-full"
							variant={mode === "account" ? "outline" : "default"}
						>
							{busy
								? "Please wait…"
								: mode === "account"
									? "Sign out"
									: mode === "login"
										? "Sign in"
										: mode === "signup"
											? "Create account"
											: "Save profile"}
							<ArrowRight size={16} />
						</Button>
						{auth && (
							<button
								disabled={busy}
								className="mx-auto block text-sm text-violet-300"
								type="button"
								onClick={() => {
									setError("");
									setMode(mode === "login" ? "signup" : "login");
								}}
							>
								{mode === "login"
									? "Create a new account"
									: "Already registered? Sign in"}
							</button>
						)}
						{mode === "preferences" && (
							<Button
								type="submit"
								disabled={busy}
								variant="outline"
								id="logout"
								formNoValidate
								className="w-full"
							>
								Sign out
							</Button>
						)}
					</form>
				)}
			</Card>
		</main>
	);
}
