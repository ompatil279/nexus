import { Hub } from "../../../../hub";
export const metadata = { title: "Integration Hub · Nexus AI" };
export default async function Page({
	params,
}: {
	params: Promise<{ id: string; pid: string }>;
}) {
	const { id, pid } = await params;
	return <Hub key={id + pid} id={id} pid={pid} />;
}
