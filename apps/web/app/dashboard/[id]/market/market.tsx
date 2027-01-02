"use client";
import { useState, useEffect } from "react";
import { ArrowLeft, Boxes, ShieldCheck, Star, History } from "lucide-react";
type Manifest = {
	role: string;
	instructions: string;
	tools: string[];
	permissions: string[];
	output: string;
	memory: string;
};
type Item = {
	version: number;
	role: string;
	manifest: Manifest;
	votes: number;
	rating: number | null;
};
type Data = {
	editable: boolean;
	roles: Record<
		string,
		{ tools: string[]; instructions: string; group: string }
	>;
	packages: Item[];
	installs: { version: number; revision: number; role: string }[];
};
const field =
	"p-3 w-full rounded-lg border border-slate-700 bg-slate-950 block mt-2";
const primary =
	"bg-violet-600 hover:bg-violet-500 px-4 py-3 disabled:opacity-50 rounded-lg font-medium";
async function call(
	id: string,
	action: string,
	body: object = {},
): Promise<Data> {
	const r = await fetch("/api/auth/" + action, {
		method: "POST",
		headers: { "X-Nexus-Request": "1", "Content-Type": "application/json" },
		body: JSON.stringify({ ...body, workspace_id: id }),
	});
	const data = await r.json();
	if (!r.ok) throw Error(data.detail || "Request failed");
	return data;
}
export default function Market({ id }: { id: string }) {
	const [data, load] = useState<Data>();
	const [query, search] = useState("");
	const [role, pick] = useState("");
	const [version, view] = useState(0);
	const [approved, approve] = useState(false);
	const [creating, create] = useState(false);
	const [tools, grant] = useState<string[]>([]);
	const [memory, remember] = useState(false);
	const [output, format] = useState("markdown");
	const [message, say] = useState("");
	const [busy, wait] = useState(false);
	useEffect(() => {
		call(id, "market")
			.then((d) => {
				load(d);
				pick(d.packages[0]?.role ?? "Research Analyst");
				create(!d.packages.length && d.editable);
			})
			.catch((e) => say(e.message));
	}, [id]);
	const versions = data?.packages.filter((p) => p.role === role) ?? [];
	const item = versions.find((v) => v.version === version) ?? versions[0];
	const history = data?.installs.filter((i) => i.role === role) ?? [];
	const current = history[0];
	const installed = versions.find((v) => v.version === current?.version);
	const next = (versions[0]?.version ?? 0) + 1;
	function choose(name: string, writing = false) {
		pick(name);
		view(0);
		approve(false);
		create(writing);
		grant([]);
		remember(false);
		format("markdown");
		say("");
	}
	async function perform(action: string, body: object, notice: string) {
		wait(true);
		say("");
		try {
			await call(id, action, { role, ...body });
			load(await call(id, "market"));
			approve(false);
			create(false);
			if (action === "package-release") view(0);
			say(notice);
		} catch (e) {
			say(e instanceof Error ? e.message : "Reload and try again.");
		} finally {
			wait(false);
		}
	}
	const roles = Array.from(new Set(data?.packages.map((p) => p.role))).filter(
		(name) =>
			[name, data?.roles[name].group]
				.join(" ")
				.toLowerCase()
				.includes(query.toLowerCase()),
	);
	return (
		<main className="min-h-screen bg-[#090e19] p-4 md:p-9 text-sm text-slate-100">
			<div className="max-w-6xl mx-auto">
				<header className="flex flex-wrap items-center gap-3 mb-6">
					<a aria-label="Agent Studio" href={`/dashboard/${id}/studio`}>
						<ArrowLeft />
					</a>
					<Boxes className="text-violet-300" />
					<h1 className="font-semibold text-xl">Agent marketplace</h1>
					<span className="text-teal-300 ml-auto text-xs">
						Private workspace
					</span>
					{data?.editable && (
						<button
							type="button"
							disabled={busy}
							className={primary}
							onClick={() => choose(role, true)}
						>
							Publish package
						</button>
					)}
				</header>
				{message && (
					<p role="status" className="p-3 bg-slate-800 rounded-lg mb-4">
						{message}
					</p>
				)}
				{data && role && (
					<fieldset
						disabled={busy}
						className="grid min-w-0 lg:grid-cols-[320px_1fr] gap-5"
					>
						<aside className="min-w-0">
							<input
								className={field}
								placeholder="Search packages or categories"
								aria-label="Search packages"
								value={query}
								onChange={(e) => search(e.target.value)}
							/>
							<div className="max-h-56 lg:max-h-[68vh] overflow-y-auto space-y-2 mt-3">
								{roles.map((r) => (
									<button
										type="button"
										key={r}
										onClick={() => choose(r)}
										aria-pressed={r === role && !creating}
										className="block w-full text-left bg-slate-900 p-4 border border-slate-800 rounded-xl aria-pressed:bg-violet-950/50 aria-pressed:border-violet-400"
									>
										<strong>{r}</strong>
										<span className="block mt-2 text-xs text-slate-300">
											{data.roles[r].group} ·{" "}
											{data.packages.filter((p) => p.role === r).length}{" "}
											releases
										</span>
									</button>
								))}
								{!roles.length && (
									<p className="text-slate-300 p-3">No matching packages</p>
								)}
							</div>
						</aside>
						<section className="p-5 md:p-7 rounded-xl border border-slate-800 bg-slate-900 space-y-5 min-w-0">
							{creating ? (
								<>
									<h2 className="text-lg font-semibold">
										Build from a curated role
									</h2>
									<label className="block">
										Role template
										<select
											className={field}
											value={role}
											onChange={(e) => choose(e.target.value, true)}
										>
											{Object.keys(data.roles).map((r) => (
												<option key={r}>{r}</option>
											))}
										</select>
									</label>
									<p className="text-slate-300">
										{data.roles[role].instructions}
									</p>
									{data.roles[role].tools.map((t) => (
										<label key={t} className="block">
											<input
												className="mr-2"
												type="checkbox"
												checked={tools.includes(t)}
												onChange={(e) =>
													grant(
														e.target.checked
															? [...tools, t]
															: tools.filter((v) => v !== t),
													)
												}
											/>
											{t}
										</label>
									))}
									<label className="block">
										<input
											type="checkbox"
											checked={memory}
											className="mr-2"
											onChange={(e) => remember(e.target.checked)}
										/>
										Project memory
									</label>
									<label className="block">
										Output
										<select
											className={field}
											value={output}
											onChange={(e) => format(e.target.value)}
										>
											{["markdown", "json", "pdf"].map((o) => (
												<option key={o}>{o}</option>
											))}
										</select>
									</label>
									<button
										type="button"
										className={primary}
										onClick={() =>
											perform(
												"package-release",
												{
													version: next,
													tools,
													output,
													memory: memory ? "project" : "none",
												},
												"Published privately.",
											)
										}
									>
										Publish v{next}
									</button>
								</>
							) : item ? (
								<>
									<div className="flex gap-4 items-center flex-wrap">
										<div className="flex-1">
											<p className="text-xs text-violet-300">
												{data.roles[role].group}
											</p>
											<h2 className="font-semibold text-xl mt-2">{role}</h2>
										</div>
										<label>
											Review version
											<select
												className={field}
												value={item.version}
												onChange={(e) => {
													approve(false);
													view(Number(e.target.value));
													say("");
												}}
											>
												{versions.map((v) => (
													<option key={v.version} value={v.version}>
														v{v.version}
													</option>
												))}
											</select>
										</label>
									</div>
									<p className="text-slate-300">{item.manifest.instructions}</p>
									<div className="flex flex-wrap gap-3 text-sm">
										<span>Output · {item.manifest.output}</span>
										<span>Approval · always</span>
										<span className="inline-flex gap-1 text-amber-300">
											<Star size={16} />
											{item.rating ?? "Unrated"} ({item.votes})
										</span>
									</div>
									<div className="p-5 rounded-xl bg-slate-950 space-y-3">
										<h3 className="flex gap-2">
											<ShieldCheck size={18} />
											Permission review
										</h3>
										{item.manifest.permissions.map((t) => (
											<p className="text-violet-200 font-mono" key={t}>
												{t}{" "}
												{installed &&
													!installed.manifest.permissions.includes(t) && (
														<span className="text-amber-300">· Added</span>
													)}
											</p>
										))}
										{!item.manifest.permissions.length && <p>No permissions</p>}
										<p className="text-slate-400 text-xs">
											Installing this manifest does not authorize external
											actions.
										</p>
									</div>
									{current && (
										<p className="flex items-center gap-2 text-teal-300">
											<History size={16} />
											Installed v{current.version} · Agent revision{" "}
											{current.revision}
										</p>
									)}
									{data.editable && item.version !== current?.version && (
										<>
											<label className="block">
												<input
													type="checkbox"
													className="mr-2"
													checked={approved}
													onChange={(e) => approve(e.target.checked)}
												/>
												I approve these permissions for v{item.version}
											</label>
											<div className="flex gap-2">
												<button
													type="button"
													className={primary}
													disabled={!approved}
													onClick={() =>
														perform(
															"package-install",
															{
																version: item.version,
																permissions: item.manifest.permissions,
																approved,
																expected_revision: current?.revision ?? 0,
															},
															"Agent Studio updated.",
														)
													}
												>
													{current && item.version < current.version
														? "Restore"
														: "Install"}{" "}
													v{item.version}
												</button>
												<button
													type="button"
													className="px-4"
													onClick={() => {
														view(current?.version ?? 0);
														approve(false);
														say("Declined. No installation changed.");
													}}
												>
													Decline
												</button>
											</div>
										</>
									)}
									{history.some((h) => h.version === item.version) && (
										<div className="flex gap-2 items-center flex-wrap">
											Rate v{item.version}
											{[1, 2, 3, 4, 5].map((stars) => (
												<button
													type="button"
													key={stars}
													aria-label={`Rate ${stars} stars`}
													className="p-2 text-amber-300"
													onClick={() =>
														perform(
															"package-rate",
															{ version: item.version, stars },
															"Rating saved.",
														)
													}
												>
													<Star size={17} />
												</button>
											))}
										</div>
									)}
								</>
							) : (
								<p>No releases yet.</p>
							)}
						</section>
					</fieldset>
				)}
			</div>
		</main>
	);
}
