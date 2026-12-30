"use client";
import { useEffect, useRef } from "react";
import { init, use } from "echarts/core";
import { PieChart } from "echarts/charts";
import { SVGRenderer } from "echarts/renderers";
use([PieChart, SVGRenderer]);
export default function Chart({
	data,
}: {
	data: { status: string; total: number }[];
}) {
	const ref = useRef<HTMLDivElement>(null);
	useEffect(() => {
		if (!ref.current) return;
		const plot = init(ref.current, undefined, { renderer: "svg" });
		plot.setOption({
			animation: false,
			color: ["#9674ff", "#22d3ee", "#10b981", "#f59e0b", "#f43f5e", "#94a3b8"],
			series: [
				{
					type: "pie",
					radius: ["69%", "92%"],
					label: { show: false },
					data: data.map((x) => ({ name: x.status, value: x.total })),
					itemStyle: {
						borderRadius: 5,
						borderWidth: 2,
						borderColor: "#141827",
					},
				},
			],
		});
		const observer = new ResizeObserver(() => plot.resize());
		observer.observe(ref.current);
		return () => {
			observer.disconnect();
			plot.dispose();
		};
	}, [data]);
	return (
		<div className="relative size-40">
			<div aria-hidden ref={ref} className="size-full" />
			<div className="pointer-events-none absolute inset-0 grid place-content-center text-center">
				<b className="text-3xl">{data.reduce((a, b) => a + b.total, 0)}</b>
				<span className="text-xs text-slate-300">Total runs</span>
			</div>
		</div>
	);
}
