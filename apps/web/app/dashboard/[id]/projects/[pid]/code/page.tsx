import { Studio } from "../../../../studio";
export const metadata = { title: "Code Studio · Nexus AI" };
export default async function Page({
	params,
}: {
	params: Promise<{ id: string; pid: string }>;
}) {
	const { id, pid } = await params;
	return <Studio key={id + pid} id={id} pid={pid} />;
}
