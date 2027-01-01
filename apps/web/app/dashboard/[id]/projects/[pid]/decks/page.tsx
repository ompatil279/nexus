import { Decks } from "../../../../decks";
export const metadata = { title: "Presentation Studio · Nexus AI" };
export default async function Page({
	params,
}: {
	params: Promise<{ id: string; pid: string }>;
}) {
	const { id, pid } = await params;
	return <Decks key={id + pid} id={id} pid={pid} />;
}
