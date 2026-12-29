import { cn } from "@/lib/utils";
export function Card({ className, ...props }: React.ComponentProps<"section">) {
	return (
		<section
			className={cn(
				"rounded-2xl border border-border bg-card p-5 md:p-7",
				className,
			)}
			{...props}
		/>
	);
}
export function Skeleton({ className, ...props }: React.ComponentProps<"div">) {
	return (
		<div
			aria-hidden="true"
			className={cn("animate-pulse rounded-lg bg-border", className)}
			{...props}
		/>
	);
}
