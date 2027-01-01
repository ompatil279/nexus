import { Finance } from "../../../../finance";
export const metadata = { title: "Financial model · Nexus AI" };
export default async function Page({
	params,
}: {
	params: Promise<{ id: string; pid: string }>;
}) {
	const { id, pid } = await params;
	return <Finance key={id + pid} id={id} pid={pid} />;
}
