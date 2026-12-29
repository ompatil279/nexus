"use client";
import * as D from "@radix-ui/react-dialog";
export const Dialog = D.Root;
export const DialogTrigger = D.Trigger;
export const DialogClose = D.Close;
export const DialogTitle = D.Title;
export const DialogDescription = D.Description;
export function DialogContent({ children }: React.PropsWithChildren) {
	return (
		<D.Portal>
			<D.Overlay className="fixed inset-0 bg-black/65 backdrop-blur-sm" />
			<D.Content className="fixed top-1/2 left-1/2 w-[min(92vw,420px)] max-h-[90dvh] -translate-x-1/2 -translate-y-1/2 overflow-auto rounded-2xl border border-border bg-card p-6 shadow-2xl">
				{children}
			</D.Content>
		</D.Portal>
	);
}
