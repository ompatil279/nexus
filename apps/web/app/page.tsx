import {
	ArrowUpRight,
	ArrowRight,
	ScanSearch,
	ChartNoAxesCombined,
	FileCheck2,
	Layers,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import "./landing.css";

export const metadata = { title: "Nexus AI · Autonomous AI workforce" };
const roles = [
	{ Icon: ScanSearch, name: "ORION", label: "Research", x: "4%", y: "25%" },
	{
		Icon: ChartNoAxesCombined,
		name: "NOVA",
		label: "Analysis",
		x: "68%",
		y: "8%",
	},
	{ Icon: FileCheck2, name: "ARGUS", label: "Review", x: "65%", y: "73%" },
];
function Network() {
	return (
		<figure
			className="network"
			aria-label="Sample handoff from Orion to Nova to Argus"
		>
			<svg viewBox="0 0 500 500" aria-hidden="true">
				<defs>
					<linearGradient id="thread" x2="1" y2="1">
						<stop stopColor="#cfacff" />
						<stop offset=".35" stopColor="#9463ff" />
						<stop offset=".65" stopColor="#457aff" />
						<stop offset="1" stopColor="#64f7ff" />
					</linearGradient>
					<radialGradient id="glow">
						<stop stopColor="#491caa" stopOpacity=".6" />
						<stop offset="1" stopColor="#3911b9" stopOpacity="0" />
					</radialGradient>
				</defs>
				<circle cx="250" cy="250" r="249" fill="url(#glow)" />
				<g fill="none" stroke="#8175ef" strokeOpacity=".3">
					<circle cx="250" cy="250" r="190" strokeDasharray="2 5" />
					<circle cx="250" cy="250" r="216" />
				</g>
				<path
					d="M92 154 Q244 244 396 79 L250 250 L396 396"
					stroke="#7767dc"
					strokeDasharray="4 8"
					strokeWidth="2"
					fill="none"
					className="relay"
				/>
				<g className="core">
					{Array.from({ length: 66 }, (_, i) => {
						const a = (180 * i) / 66;
						return (
							<ellipse
								key={a}
								cx="250"
								cy="250"
								rx={115 + 21 * Math.cos((a * Math.PI) / 30)}
								ry={42 + 10 * Math.sin((a * Math.PI) / 45)}
								transform={`rotate(${a} 250 250)`}
								fill="none"
								stroke="url(#thread)"
								opacity=".83"
								strokeWidth="1.15"
							/>
						);
					})}
				</g>
				<path
					transform="translate(232 232)"
					fill="white"
					d="M2 31V5h7l18 26h-9L9 18v13zM34 5v26h-5L12 5h9l6 9V5z"
				/>
			</svg>
			{roles.map(({ Icon, name, label, x, y }) => (
				<div key={name} style={{ left: x, top: y }} className="agent">
					<Icon size={18} aria-hidden />
					<div>
						<b>{name}</b>
						<div>{label}</div>
					</div>
				</div>
			))}
			<figcaption>Sample task handoff</figcaption>
		</figure>
	);
}
export default function Home() {
	return (
		<div className="landing">
			<header className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-5 py-6 md:px-12">
				<div className="flex items-center gap-2 text-xl font-bold tracking-wider">
					<Layers className="text-violet-400" /> NEXUS{" "}
					<span className="text-violet-400">AI</span>
				</div>
				<a
					href="/status"
					className="inline-flex items-center gap-1 text-sm text-slate-300 hover:text-white"
				>
					System status <ArrowUpRight size={16} />
				</a>
			</header>
			<main className="mx-auto max-w-7xl px-5 md:px-12">
				<div className="grid items-center gap-4 py-12 lg:grid-cols-2 lg:py-16">
					<div>
						<p className="mb-6 text-xs font-semibold tracking-[.18em] text-violet-300">
							AUTONOMOUS AI WORKFORCE
						</p>
						<h1 className="text-[clamp(2.4rem,5.3vw,5rem)] leading-[1.04] font-semibold tracking-[-.055em]">
							One command.
							<br />
							<span className="bg-linear-to-r from-violet-400 via-indigo-400 to-cyan-300 bg-clip-text text-transparent">
								Multiple minds.
							</span>
						</h1>
						<p className="mt-7 max-w-md text-lg leading-relaxed text-slate-300">
							Follow a project from its first research question to a reviewed
							brief. See what each specialist contributes along the way.
						</p>
						<Button asChild className="mt-8 px-6 py-4">
							<a href="#preview">
								Explore the demo <ArrowRight size={18} />
							</a>
						</Button>
					</div>
					<Network />
				</div>
				<section id="preview" className="border-t border-border py-10">
					<h2 className="text-3xl font-semibold tracking-tight">
						Sample workflow
					</h2>
					<ol className="mt-6 grid gap-5 md:grid-cols-3">
						{roles.map(({ name, label }, i) => (
							<li
								className="rounded-xl border border-border bg-card p-5"
								key={name}
							>
								0{i + 1} · {label} · {name}
							</li>
						))}
					</ol>
				</section>
			</main>
		</div>
	);
}
