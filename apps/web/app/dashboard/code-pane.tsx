"use client";
import { editor } from "monaco-editor/esm/vs/editor/editor.api";
import "monaco-editor/esm/vs/editor/contrib/find/browser/findController.js";
import "monaco-editor/esm/vs/basic-languages/python/python.contribution.js";
import "monaco-editor/esm/vs/basic-languages/typescript/typescript.contribution.js";
import "monaco-editor/esm/vs/basic-languages/javascript/javascript.contribution.js";
import "monaco-editor/esm/vs/basic-languages/markdown/markdown.contribution.js";
import { useRef, useEffect } from "react";
window.MonacoEnvironment = {
	getWorker: () =>
		new Worker(
			new URL("monaco-editor/esm/vs/editor/editor.worker.js", import.meta.url),
		),
};
const languages: Record<string, string> = {
	py: "python",
	ts: "typescript",
	js: "javascript",
	md: "markdown",
};
export default function Pane({
	path,
	initial,
	baseline,
	change,
	locked,
}: {
	path: string;
	initial: string;
	baseline?: string;
	change: (text: string) => void;
	locked: boolean;
}) {
	const box = useRef<HTMLDivElement>(null);
	const callback = useRef(change);
	callback.current = change;
	const start = useRef(initial);
	useEffect(() => {
		const host = box.current;
		if (!host) return;
		const language = languages[path.split(".").pop() ?? ""] ?? "plaintext";
		const options = {
			automaticLayout: true,
			theme: "vs-dark",
			minimap: { enabled: false },
			fontSize: 14,
			lineHeight: 24,
			scrollBeyondLastLine: false,
			padding: { top: 16 },
			ariaLabel: "Source editor",
			links: false,
			wordWrap: "on" as const,
			lineNumbersMinChars: 3,
		};
		const model = editor.createModel(start.current, language);
		if (baseline !== undefined) {
			const original = editor.createModel(baseline, language);
			const diff = editor.createDiffEditor(host, {
				...options,
				readOnly: true,
				renderSideBySide: host.clientWidth > 740,
				ignoreTrimWhitespace: false,
			});
			diff.setModel({ original, modified: model });
			return () => {
				diff.dispose();
				original.dispose();
				model.dispose();
			};
		}
		const pane = editor.create(host, { ...options, model, readOnly: locked });
		pane.onDidChangeModelContent(() => callback.current(model.getValue()));
		return () => {
			pane.dispose();
			model.dispose();
		};
	}, [path, baseline, locked]);
	return <div className="h-[52vh] min-h-80 overflow-hidden" ref={box} />;
}
