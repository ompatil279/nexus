import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
const css = readFileSync("app/theme.css", "utf8");
function luminance(token) {
	const hex = css.match(new RegExp(`--${token}:\\s*#([0-9a-f]{6})`, "i"))[1];
	return hex
		.match(/../g)
		.map((x) => Number.parseInt(x, 16) / 255)
		.reduce(
			(sum, c, i) =>
				sum +
				[0.2126, 0.7152, 0.0722][i] *
					(c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4),
			0.05,
		);
}
for (const surface of ["card", "background", "sidebar", "primary"]) {
	test(`contrast on ${surface}`, () => {
		for (const token of surface === "primary"
			? ["foreground"]
			: ["muted", "foreground", "cyan"]) {
			assert.ok(luminance(token) / luminance(surface) >= 4.5, token);
		}
	});
}
