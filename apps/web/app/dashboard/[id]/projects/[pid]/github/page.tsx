import { Publish } from "../../../../publish";
export const metadata = { title: "GitHub review · Nexus AI" };
export default async function Page({
	params,
}: {
	params: Promise<{ id: string; pid: string }>;
}) {
	const { id, pid } = await params;
	return <Publish key={id + pid} id={id} pid={pid} />;
}
