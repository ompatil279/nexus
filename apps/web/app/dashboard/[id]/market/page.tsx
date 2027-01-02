import Market from "./market";
export const metadata = { title: "Agent Market · Nexus AI" };
export default async function Page({
	params,
}: {
	params: Promise<{ id: string }>;
}) {
	const { id } = await params;
	return <Market key={id} id={id} />;
}
