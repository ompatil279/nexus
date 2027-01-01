import { Board } from "../../../../board";
export const metadata = { title: "Workflow builder · Nexus AI" };
export default async function Page({
	params,
}: {
	params: Promise<{ id: string; pid: string }>;
}) {
	const { id, pid } = await params;
	return <Board key={id + pid} id={id} pid={pid} />;
}
