import Dashboard from "./dashboard";
export const metadata = { title: "Command centre · Nexus AI" };
export default async function Page({
	params,
}: {
	params: Promise<{ id: string }>;
}) {
	const { id } = await params;
	return <Dashboard key={id} id={id} />;
}
