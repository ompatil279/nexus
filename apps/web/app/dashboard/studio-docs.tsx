"use client";
import { ExportLinks } from "./export-links";
import { useEffect, useState } from "react";
import { Node, type JSONContent } from "@tiptap/core";
import { useEditor, EditorContent } from "@tiptap/react";
import { Document } from "@tiptap/extension-document";
import { Paragraph } from "@tiptap/extension-paragraph";
import { Text } from "@tiptap/extension-text";
import { Bold } from "@tiptap/extension-bold";
import { Italic } from "@tiptap/extension-italic";
import { Heading } from "@tiptap/extension-heading";
import { TableKit } from "@tiptap/extension-table";
import { UndoRedo } from "@tiptap/extensions";
import { ArrowLeft, FileText } from "lucide-react";
import { post, type Props } from "./project-request";
type Source = {
	title: string;
	excerpt: string;
	url: string;
	sample: boolean;
	checked: string;
};
type Index = {
	items: { document_id: string; title: string }[];
	sources: Record<string, Source>;
	editable: boolean;
};
type Version = {
	revision: number;
	content: JSONContent;
	title: string;
	saved_at: string;
	author: string | null;
};
const control =
	"rounded-lg border border-slate-700 bg-[#141b29] px-3 py-2 text-sm text-slate-100 hover:border-violet-400 disabled:opacity-50 min-h-10 max-w-full";
const pageBreak = Node.create({
	name: "pageBreak",
	group: "block",
	atom: true,
	renderHTML() {
		return [
			"div",
			{
				class:
					"my-6 border-y border-dashed border-slate-300 p-2 text-center text-xs text-slate-500",
			},
			"Page break",
		];
	},
});
function extensions(sources: Index["sources"]) {
	const citation = Node.create({
		name: "citation",
		group: "block",
		atom: true,
		addAttributes() {
			return { id: { default: "" } };
		},
		renderHTML({ node }) {
			const s = sources[node.attrs.id];
			return [
				"blockquote",
				{
					class:
						"my-5 border-l-4 border-violet-500 bg-violet-50 p-4 text-sm text-slate-800",
				},
				s
					? `“${s.excerpt}” — ${s.title}${s.sample ? " · Sample" : ""}`
					: "Source unavailable",
			];
		},
	});
	return [
		Document,
		Paragraph,
		Text,
		Bold,
		Italic,
		Heading.configure({ levels: [1, 2] }),
		TableKit,
		UndoRedo,
		citation,
		pageBreak,
	];
}
export function Studio({ id, pid }: { id: string; pid: string }) {
	const [index, setIndex] = useState<Index>();
	const [error, report] = useState("");
	useEffect(() => {
		post<Index>({ id, pid, editable: false }, "documents")
			.then(setIndex)
			.catch(() => report("Cannot open this project."));
	}, [id, pid]);
	if (!index)
		return <main className="p-8">{error || "Opening Document Studio…"}</main>;
	return <Editor scope={{ id, pid, editable: index.editable }} index={index} />;
}
function Editor({ scope, index }: { scope: Props; index: Index }) {
	const [items, list] = useState(index.items);
	const [doc, identify] = useState(() => crypto.randomUUID() as string);
	const [title, rename] = useState("Untitled report");
	const [versions, track] = useState<Version[]>([]);
	const revision = versions[0]?.revision ?? 0;
	const [dirty, mark] = useState(false);
	const [message, report] = useState("");
	const [busy, wait] = useState(false);
	const editor = useEditor(
		{
			immediatelyRender: false,
			content: versions[0]?.content,
			extensions: extensions(index.sources),
			editable: scope.editable,
			onUpdate: () => {
				report("");
				mark(true);
			},
			editorProps: {
				attributes: {
					role: "textbox",
					"aria-label": "Document body",
					class:
						"min-h-[620px] p-6 md:p-14 outline-none leading-relaxed wrap-anywhere [&_h1]:my-5 [&_h1]:text-3xl [&_h1]:font-bold [&_h2]:my-4 [&_h2]:text-xl [&_h2]:font-semibold [&_p]:min-h-6 [&_table]:w-full [&_table]:my-4 [&_table]:table-fixed [&_td]:border [&_td]:border-slate-300 [&_td]:p-2 [&_th]:border [&_th]:border-slate-300 [&_th]:bg-slate-100 [&_th]:p-2 [&_.selectedCell]:bg-violet-100",
				},
			},
		},
		[doc],
	);
	useEffect(() => {
		if (!dirty) return;
		function warn(e: BeforeUnloadEvent) {
			e.preventDefault();
			e.returnValue = true;
		}
		window.addEventListener("beforeunload", warn);
		return () => window.removeEventListener("beforeunload", warn);
	}, [dirty]);
	if (!editor) return <p>Preparing editor…</p>;
	const ed = editor;
	async function open(id: string) {
		if (dirty && !window.confirm("Discard unsaved changes?")) return;
		wait(true);
		report("");
		try {
			const rows = id
				? await post<Version[]>(scope, "document", { document_id: id })
				: [];
			if (id && !rows.length) throw Error();
			track(rows);
			rename(rows[0]?.title ?? "Untitled report");
			identify(id || crypto.randomUUID());
			mark(false);
		} catch {
			report("Could not open the document.");
		} finally {
			wait(false);
		}
	}
	async function save() {
		wait(true);
		report("");
		ed.setEditable(false, false);
		try {
			const body = { document_id: doc, title, revision, content: ed.getJSON() };
			await post(scope, "save-document", body);
			const rows = await post<Version[]>(scope, "document", {
				document_id: doc,
			});
			track(rows);
			list([
				{ document_id: doc, title },
				...items.filter((i) => i.document_id !== doc),
			]);
			mark(false);
			report(`Saved v${rows[0].revision}`);
		} catch (e) {
			report(
				e instanceof Error
					? e.message
					: "Save failed. Your edits are still here.",
			);
		} finally {
			wait(false);
			ed.setEditable(scope.editable, false);
		}
	}
	return (
		<main className="min-h-screen bg-[#0a0f19] p-4 text-slate-200 md:p-8">
			<div className="mx-auto max-w-6xl">
				<header className="mb-6 flex flex-wrap items-center gap-3">
					<a
						aria-label="Back to project"
						href={`/dashboard/${scope.id}/projects/${scope.pid}`}
					>
						<ArrowLeft size={20} />
					</a>
					<FileText className="text-violet-300" />
					<h1 className="text-lg font-semibold">Document Studio</h1>
					<select
						className={`${control} ml-auto w-52`}
						value={revision ? doc : ""}
						disabled={busy}
						aria-label="Open document"
						onChange={(e) => open(e.target.value)}
					>
						<option value="" disabled>
							Open document
						</option>
						{items.map((d) => (
							<option key={d.document_id} value={d.document_id}>
								{d.title}
							</option>
						))}
					</select>
					{scope.editable && (
						<>
							<button
								type="button"
								className={control}
								disabled={busy}
								onClick={() => open("")}
							>
								New
							</button>
							<button
								type="button"
								disabled={!dirty || busy || !title.trim()}
								className="min-h-10 rounded-lg bg-violet-600 px-4 text-sm font-semibold disabled:opacity-50"
								onClick={save}
							>
								Save revision
							</button>
						</>
					)}
				</header>
				<div className="grid grid-cols-1 gap-5 lg:grid-cols-[minmax(0,1fr)_260px]">
					<section className="min-w-0">
						<input
							className="mb-4 w-full bg-transparent py-2 text-2xl font-semibold"
							aria-label="Document title"
							value={title}
							maxLength={100}
							disabled={busy || !scope.editable}
							onChange={(e) => {
								rename(e.target.value);
								report("");
								mark(true);
							}}
						/>
						{scope.editable && (
							<fieldset className="mb-4 flex flex-wrap gap-1" disabled={busy}>
								{Object.entries({
									Section: () =>
										ed.chain().focus().toggleHeading({ level: 2 }).run(),
									Bold: () => ed.chain().focus().toggleBold().run(),
									Italic: () => ed.chain().focus().toggleItalic().run(),
									Table: () =>
										ed
											.chain()
											.focus()
											.insertTable({ rows: 3, cols: 3, withHeaderRow: true })
											.run(),
									"+ Row": () => ed.chain().focus().addRowAfter().run(),
									"+ Column": () => ed.chain().focus().addColumnAfter().run(),
									"Page break": () =>
										ed
											.chain()
											.focus()
											.insertContent({ type: "pageBreak" })
											.run(),
									Undo: () => ed.chain().focus().undo().run(),
									Redo: () => ed.chain().focus().redo().run(),
								}).map(([name, fn]) => (
									<button
										type="button"
										key={name}
										onMouseDown={(e) => e.preventDefault()}
										className={control}
										onClick={fn}
									>
										{name}
									</button>
								))}
							</fieldset>
						)}
						<div className="overflow-x-auto rounded-xl bg-[#fcfcff] text-slate-900">
							<EditorContent editor={ed} />
						</div>
					</section>
					<aside className="min-w-0 space-y-5 text-sm wrap-anywhere">
						{revision > 0 && !dirty && (
							<ExportLinks
								scope={scope}
								key={doc + revision}
								data={{ document_id: doc, revision }}
								action="export-document"
								formats={["docx", "pdf", "md"]}
							/>
						)}
						<p role="status" className="text-cyan-200">
							{busy
								? "Working…"
								: message || (dirty ? "Unsaved edits" : "Ready")}
						</p>
						<section className="rounded-xl border border-slate-700 bg-slate-900 p-4">
							<h2 className="mb-3 font-semibold">Notebook citations</h2>
							{!Object.keys(index.sources).length && (
								<p className="text-slate-400">
									Collect a research excerpt in this project first.
								</p>
							)}
							{Object.entries(index.sources).map(([id, s]) => (
								<button
									key={id}
									title={s.excerpt}
									onMouseDown={(e) => e.preventDefault()}
									type="button"
									disabled={busy || !scope.editable}
									className="mb-2 block w-full rounded-lg border border-slate-700 p-3 text-left text-cyan-200"
									onClick={() =>
										ed
											.chain()
											.focus()
											.insertContent({ type: "citation", attrs: { id } })
											.run()
									}
								>
									Cite {s.title}
									{s.sample ? " · Sample" : ""}
								</button>
							))}
						</section>
						<section className="rounded-xl border border-slate-700 p-4">
							<h2 className="font-semibold">Revision history</h2>
							<p className="my-3 text-xs text-slate-400">
								Restore a draft, then save it as a new version.
							</p>
							{versions.map((v) => (
								<button
									type="button"
									className="mb-3 block w-full rounded-lg bg-slate-800 p-3 text-left"
									disabled={busy}
									key={v.revision}
									onClick={() => {
										if (dirty && !window.confirm("Replace unsaved edits?"))
											return;
										ed.commands.setContent(v.content, { emitUpdate: false });
										rename(v.title);
										mark(v.revision !== revision);
										report(`Viewing v${v.revision}`);
									}}
								>
									v{v.revision} · {v.title}
									<span className="mt-1 block text-xs text-slate-400">
										{new Date(v.saved_at).toLocaleString()} ·{" "}
										{v.author?.slice(0, 6)}
									</span>
								</button>
							))}
						</section>
					</aside>
				</div>
			</div>
		</main>
	);
}
