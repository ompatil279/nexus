import { DataLab } from "../../../../data-lab";
export const metadata = { title: "AI Data Scientist · Nexus AI" };
export default async function Page({
	params,
}: {
	params: Promise<{ id: string; pid: string }>;
}) {
	const { id, pid } = await params;
	return <DataLab key={id + pid} id={id} pid={pid} />;
}
