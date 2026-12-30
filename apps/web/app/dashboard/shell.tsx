"use client";
import { Palette } from "./palette";
import { useState } from "react";
import {
	Bot,
	PanelLeft,
	Menu,
	LayoutDashboard,
	Users,
	UserCircle,
	Activity,
	Layers,
	Building2,
	X,
} from "lucide-react";
import * as D from "@radix-ui/react-dialog";
import { Button } from "@/components/ui/button";
export function Shell({
	children,
	id,
	role,
	project,
	studio = false,
}: {
	children: React.ReactNode;
	id: string;
	role: string;
	project?: string;
	studio?: boolean;
}) {
	const [collapsed, setCollapsed] = useState(false);
	const links = [
		{
			label: "Command centre",
			href: `/dashboard/${id}`,
			Icon: LayoutDashboard,
		},
		{ label: "Agent Studio", href: `/dashboard/${id}/studio`, Icon: Bot },
		{ label: "Workspaces", href: "/workspaces", Icon: Building2 },
		...(role === "member"
			? []
			: [
					{
						label: "Manage team",
						href: `/workspaces?active=${id}#members`,
						Icon: Users,
					},
				]),
		{ label: "My profile", href: "/account", Icon: UserCircle },
		{ label: "System status", href: "/status", Icon: Activity },
	];
	function nav(compact: boolean) {
		return (
			<nav aria-label="Workspace navigation" className="space-y-2">
				{links.map(({ label, href, Icon }, i) => (
					<a
						key={label}
						href={href}
						aria-current={
							i === (studio ? 1 : 0) && !project ? "page" : undefined
						}
						aria-label={label}
						title={label}
						className="flex min-h-11 items-center gap-3 rounded-xl px-3 text-sm text-slate-300 hover:bg-card aria-[current=page]:bg-violet-500/20 aria-[current=page]:text-violet-200"
					>
						<Icon size={18} />
						{!compact && label}
					</a>
				))}
			</nav>
		);
	}
	return (
		<div className="flex min-h-dvh">
			<aside
				className={`hidden border-r border-border bg-sidebar p-4 lg:block ${collapsed ? "w-20" : "w-60"}`}
			>
				<div className="mb-8 flex items-center justify-between">
					{!collapsed && (
						<a
							href="/"
							className="flex items-center gap-2 font-bold tracking-widest"
						>
							<Layers className="text-violet-400" />
							NEXUS
						</a>
					)}
					<Button
						variant="outline"
						className="px-3"
						aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
						aria-expanded={!collapsed}
						onClick={() => setCollapsed(!collapsed)}
					>
						<PanelLeft size={17} />
					</Button>
				</div>
				{nav(collapsed)}
			</aside>
			<main className="mx-auto min-w-0 max-w-6xl flex-1 px-5 py-7 lg:px-10">
				<div className="mb-6 flex flex-wrap items-center gap-3">
					<D.Root>
						<D.Trigger
							className="rounded-xl border border-border p-3 lg:hidden"
							aria-label="Open navigation"
						>
							<Menu size={18} />
						</D.Trigger>
						<D.Portal>
							<D.Overlay className="fixed inset-0 z-10 bg-black/60" />
							<D.Content className="fixed inset-y-0 left-0 z-20 w-[min(85vw,280px)] bg-sidebar p-5">
								<div className="mb-6 flex items-center justify-between">
									<D.Title className="font-semibold">Navigation</D.Title>
									<D.Close aria-label="Close navigation" className="p-3">
										<X />
									</D.Close>
								</div>
								<D.Description className="mb-4 text-sm text-muted-foreground">
									Workspace and account links
								</D.Description>
								{nav(false)}
							</D.Content>
						</D.Portal>
					</D.Root>
					<nav
						aria-label="Breadcrumb"
						className="flex min-w-0 flex-wrap items-center gap-2 text-sm text-slate-300"
					>
						<a href="/workspaces">Workspaces</a> /{" "}
						<a href={`/dashboard/${id}`}>Overview</a>
						{studio && <span>/ Agent Studio</span>}
						{project && <span className="break-all">/ {project}</span>}
					</nav>
					<Palette id={id} />
				</div>
				{children}
			</main>
		</div>
	);
}
