import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";
const variants = cva(
	"inline-flex min-h-11 items-center justify-center gap-2 rounded-xl px-4 text-sm font-semibold transition-colors disabled:opacity-60 disabled:cursor-not-allowed",
	{
		variants: {
			variant: {
				default: "bg-primary text-white hover:bg-[#763fe4]",
				outline: "border border-border bg-sidebar hover:bg-card",
			},
		},
		defaultVariants: { variant: "default" },
	},
);
export function Button({
	asChild = false,
	className,
	variant,
	...props
}: React.ComponentProps<"button"> &
	VariantProps<typeof variants> & { asChild?: boolean }) {
	const Comp = asChild ? Slot : "button";
	return <Comp className={cn(variants({ variant }), className)} {...props} />;
}
