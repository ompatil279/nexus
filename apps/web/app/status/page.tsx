"use client";
import {
	Activity,
	Database,
	Layers3,
	RefreshCw,
	Server,
	CircleCheck,
	CircleAlert,
	Radio,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { type Health, readHealth } from "../../lib/health";

function Waves() {
	return (
		<svg
			aria-hidden="true"
			className="waves"
			viewBox="0 0 660 220"
			preserveAspectRatio="none"
		>
			<defs>
				<linearGradient id="wave">
					<stop stopColor="#8052ff" stopOpacity="0" />
					<stop offset=".38" stopColor="#9757ff" />
					<stop offset=".7" stopColor="#506bff" />
					<stop offset="1" stopColor="#22d3ee" />
				</linearGradient>
			</defs>
			{Array.from({ length: 46 }, (_, i) => {
				const path = `M0 ${140 + i} C180 ${200 - i * 4},210 ${-100 + i * 7},355 ${94 + i * 1.5} S530 ${238 - i * 6},680 ${20 + i * 3}`;
				return (
					<path
						key={path}
						d={path}
						fill="none"
						stroke="url(#wave)"
						opacity=".6"
						strokeWidth=".95"
					/>
				);
			})}
		</svg>
	);
}
const services = [
	{ key: "api", name: "API gateway", description: "FastAPI", icon: Server },
	{
		key: "postgres",
		name: "Database",
		description: "PostgreSQL",
		icon: Database,
	},
	{ key: "redis", name: "Cache & queue", description: "Redis", icon: Layers3 },
] as const;
export default function Status() {
	const [data, setData] = useState<Health | null>();
	const [time, setTime] = useState("");
	const [busy, setBusy] = useState(false);
	const pending = useRef(false);
	const refresh = useCallback(async () => {
		if (pending.current) return;
		pending.current = true;
		setBusy(true);
		setData(await readHealth("/api/health"));
		setTime(
			`${new Date().toLocaleTimeString("en-GB", { timeZone: "UTC" })} UTC`,
		);
		pending.current = false;
		setBusy(false);
	}, []);
	useEffect(() => {
		void refresh();
		const id = setInterval(refresh, 15000);
		return () => clearInterval(id);
	}, [refresh]);
	const ok = data?.status === "ready";
	const title =
		data === undefined
			? "Checking services…"
			: !data
				? "API unreachable"
				: ok
					? "All systems operational"
					: data.status === "degraded"
						? "Service degraded"
						: "Database unavailable";
	return (
		<div className="monitor">
			<header>
				<div>
					<strong>
						<svg viewBox="0 0 36 36" width="36" height="36" aria-hidden="true">
							<path fill="#996aff" d="M2 31V5h7l18 26h-9L9 18v13z" />
							<path fill="#669aff" d="M34 5v26h-5L12 5h9l6 9V5z" />
						</svg>
						NEXUS <span>AI</span>
					</strong>
					<small>
						<Radio size={16} /> System monitor
					</small>
				</div>
			</header>
			<main>
				<section>
					<div>
						<p className="label">
							<Activity size={16} /> SYSTEM STATUS
						</p>
						<h1 aria-live="polite">{title}</h1>
						<p>
							{data === undefined
								? "Connecting to the API…"
								: !data
									? "Check the API connection and try again."
									: ok
										? "All three core services are responding."
										: data.status === "degraded"
											? "Redis is offline. Check the cache service."
											: "Check PostgreSQL before starting new work."}
						</p>
					</div>
					<Waves />
				</section>
				<div className="bar">
					<h2>Core services</h2>
					<button type="button" aria-disabled={busy} onClick={refresh}>
						<RefreshCw size={15} />
						{busy ? "Checking…" : "Refresh"}
					</button>
				</div>
				<article>
					{services.map(({ key, name, description, icon: Service }) => {
						const probe = key === "api" ? null : data?.[key];
						const online =
							key === "api"
								? data === undefined
									? undefined
									: !!data
								: probe?.online;
						return (
							<div className="row" key={key}>
								<i>
									<Service size={21} />
								</i>
								<div>
									<b>{name}</b>
									<p>{description}</p>
								</div>
								<code>{probe?.online ? `${probe.ms} ms` : ""}</code>
								<span
									className={online === undefined ? "" : online ? "up" : "down"}
								>
									{online === undefined ? null : online ? (
										<CircleCheck size={15} />
									) : (
										<CircleAlert size={15} />
									)}
									{online === undefined
										? "Unknown"
										: online
											? "Operational"
											: "Offline"}
								</span>
							</div>
						);
					})}
				</article>
				<footer>
					<small>Last checked {time || "—"}</small>
					<small>Auto-refresh every 15s</small>
				</footer>
			</main>
		</div>
	);
}
