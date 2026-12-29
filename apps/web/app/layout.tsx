import "@fontsource-variable/inter";
import "./theme.css";
import "./style.css";
export const metadata = { title: "System status · Nexus AI" };
export default function Layout({ children }: { children: React.ReactNode }) {
	return (
		<html lang="en">
			<body>{children}</body>
		</html>
	);
}
