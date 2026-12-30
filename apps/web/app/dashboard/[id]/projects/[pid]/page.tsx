import Detail from "./detail";
export const metadata = { title: "Project · Nexus AI" };
export default async function Page({
	params,
}: {
	params: Promise<{ id: string; pid: string }>;
}) {
	const { id, pid } = await params;
	return <Detail id={id} pid={pid} key={id + pid} />;
}
