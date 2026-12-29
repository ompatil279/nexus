"use client";
import { useState } from "react";
import { Layers3, SlidersHorizontal, Check, Orbit } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, Skeleton } from "@/components/ui/card";
import {
	Dialog,
	DialogContent,
	DialogClose,
	DialogTrigger,
	DialogTitle,
	DialogDescription,
} from "@/components/ui/dialog";
import { Legend } from "@/components/ui/legend";

const items = [
	{ name: "Research", color: "var(--purple)", value: 12 },
	{ name: "Analysis", color: "var(--blue)", value: 8 },
	{ name: "Review", color: "var(--cyan)", value: 4 },
];
const palette = ["purple", "blue", "cyan", "success", "warning", "error"];
export default function Gallery() {
	const [loading, setLoading] = useState(false);
	const [compact, setCompact] = useState(false);
	return (
		<main className="mx-auto max-w-5xl px-5 py-10 md:py-16">
			<div className="flex items-center gap-3 text-sm font-bold tracking-widest">
				<Layers3 aria-hidden className="text-violet-400" /> NEXUS AI{" "}
				<span className="text-muted-foreground">/ DESIGN SYSTEM</span>
			</div>
			<h1 className="mt-8 text-4xl font-semibold tracking-tight md:text-5xl">
				Component gallery
			</h1>
			<p className="mt-3 mb-9 text-muted-foreground">
				Explore the workspace controls with sample data.
			</p>
			<div className="grid gap-5 md:grid-cols-[1.3fr_1fr]">
				<Card>
					<div className="flex items-center justify-between">
						<h2 className="text-xl font-semibold">Task distribution</h2>
						<Orbit aria-hidden className="text-ring" />
					</div>
					<div className="my-7" aria-live="polite">
						{loading ? (
							<div>
								<p className="text-muted-foreground">Loading tasks…</p>
								<Skeleton className="my-5 h-5" />
								<Skeleton className="h-4 w-2/3" />
							</div>
						) : (
							<>
								<div className="text-4xl font-semibold">
									24{" "}
									<span className="text-base font-normal text-muted-foreground">
										sample tasks
									</span>
								</div>
								<div
									aria-hidden="true"
									className={
										compact ? "my-5 flex h-2 gap-1" : "my-5 flex h-5 gap-1"
									}
								>
									{items.map((x) => (
										<div
											key={x.name}
											className="rounded-md"
											style={{ flex: x.value, backgroundColor: x.color }}
										/>
									))}
								</div>
								<Legend items={items} />
							</>
						)}
					</div>
					<Button
						type="button"
						variant="outline"
						aria-pressed={loading}
						onClick={() => setLoading(!loading)}
					>
						{loading ? "Show data" : "Preview loading"}
					</Button>
				</Card>
				<Card className="flex flex-col items-start gap-5">
					<h2 className="text-xl font-semibold">Display settings</h2>
					<p className="leading-relaxed text-muted-foreground">
						Change the height of the sample chart. Your choice lasts until you
						reload.
					</p>
					<div className="flex items-center gap-2 text-sm">
						<Check aria-hidden className="text-emerald-400" size={17} />
						{compact ? "Compact" : "Comfortable"} view
					</div>
					<Dialog>
						<DialogTrigger asChild>
							<Button className="mt-auto">
								<SlidersHorizontal size={17} />
								Adjust view
							</Button>
						</DialogTrigger>
						<DialogContent>
							<DialogTitle className="text-xl font-semibold">
								Chart density
							</DialogTitle>
							<DialogDescription className="mt-2 mb-6 text-muted-foreground">
								Choose a height for the sample chart.
							</DialogDescription>
							<div className="flex flex-wrap gap-3">
								{[false, true].map((value) => (
									<DialogClose key={String(value)} asChild>
										<Button
											variant={compact === value ? "default" : "outline"}
											aria-pressed={compact === value}
											onClick={() => setCompact(value)}
										>
											{value ? "Compact" : "Comfortable"}
										</Button>
									</DialogClose>
								))}
							</div>
							<DialogClose asChild>
								<Button variant="outline" className="mt-5">
									Cancel
								</Button>
							</DialogClose>
						</DialogContent>
					</Dialog>
				</Card>
				<Card className="md:col-span-2">
					<h2 className="mb-5 text-xl font-semibold">Colour palette</h2>
					<ul className="grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-6">
						{palette.map((t) => (
							<li className="text-sm capitalize" key={t}>
								<div
									className="mb-2 h-14 rounded-xl"
									style={{ backgroundColor: `var(--${t})` }}
								/>
								{t}
							</li>
						))}
					</ul>
				</Card>
			</div>
		</main>
	);
}
