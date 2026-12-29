export function Legend({
	items,
}: {
	items: ReadonlyArray<{ name: string; color: string; value: number }>;
}) {
	return (
		<ul className="flex flex-wrap gap-4 text-sm">
			{items.map((item) => (
				<li className="flex items-center gap-2" key={item.name}>
					<span
						className="size-2.5 rounded-full"
						style={{ backgroundColor: item.color }}
					/>
					{item.name} <b>{item.value}</b>
				</li>
			))}
		</ul>
	);
}
