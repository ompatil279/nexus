const cases = [
	{
		title: "Recruitment",
		goal: "Plan a hiring pilot",
		work: [
			"Compare manual screening and structured interviews.",
			"Define time to shortlist and candidate drop-off as pilot metrics.",
			"Remove automated rejection and require recruiter review.",
		],
		output:
			"Run a two-week pilot on one open role. Compare shortlist time with the previous hiring round and review every decision with a recruiter.",
	},
	{
		title: "Market research",
		goal: "Assess an EV charging site",
		work: [
			"List potential sites near offices, apartments and transit stops.",
			"Compare expected dwell time with the charging window.",
			"Flag missing footfall counts and installation quotes.",
		],
		output:
			"Shortlist the office site for a demand survey. Collect parking occupancy and installation estimates before making an investment decision.",
	},
	{
		title: "Product quality",
		goal: "Review a sensor validation plan",
		work: [
			"Collect the specification and current work instruction.",
			"Map temperature cycles and inspection gates to each sample.",
			"Flag the missing acceptance threshold for leakage.",
		],
		output:
			"Hold the leak test until the acceptance threshold is approved. Record the signed work instruction revision against the test request.",
	},
];
export function Preview() {
	return (
		<section id="preview" className="border-t border-border py-10">
			<p className="mb-3 text-xs tracking-widest font-semibold text-violet-300">
				INTERACTIVE DEMO
			</p>
			<h2 className="text-3xl font-semibold tracking-tight">Follow a task</h2>
			<p className="mt-2 mb-6 text-slate-300">
				Choose a sample project and open each handoff. These examples use
				prewritten outputs. No AI model runs here.
			</p>
			<div className="scenarios">
				{cases.map(({ title, goal, work, output }, index) => (
					<div key={title}>
						<input
							type="radio"
							name="scenario"
							className="sr-only"
							defaultChecked={index === 0}
							id={`case-${index}`}
						/>
						<label htmlFor={`case-${index}`}>{title}</label>
						<article className="mt-5 rounded-2xl border border-border bg-card p-5 md:p-8">
							<h3 className="text-xl font-semibold">{goal}</h3>
							{work.map((text, i) => (
								<details key={text} className="border-b border-border py-5">
									<summary className="cursor-pointer text-sm font-semibold text-violet-200">
										0{i + 1} ·{" "}
										{
											["ORION · Research", "NOVA · Analysis", "ARGUS · Review"][
												i
											]
										}
									</summary>
									<p className="mt-3 leading-relaxed text-slate-300">{text}</p>
								</details>
							))}
							<div className="mt-6 border-l-2 border-ring pl-4">
								<h4 className="text-sm font-semibold text-cyan-300">
									Sample brief
								</h4>
								<p className="mt-2 max-w-3xl leading-relaxed">{output}</p>
							</div>
						</article>
					</div>
				))}
			</div>
		</section>
	);
}
