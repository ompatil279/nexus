import Studio from "./studio";
export const metadata = { title: "Agent Studio · Nexus AI" };
export default async function Page({
	params,
}: {
	params: Promise<{ id: string }>;
}) {
	const { id } = await params;
	return <Studio key={id} id={id} />;
}
