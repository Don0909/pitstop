import axe from "axe-core";

// jsdom does no layout and the tests load no CSS, so axe cannot work out real colours.
// Contrast needs a real browser (for example Playwright with @axe-core/playwright).
const RULES_THAT_NEED_A_BROWSER = ["color-contrast", "color-contrast-enhanced"];

/** Runs axe on a rendered tree and returns one readable line per violation. */
export async function axeViolations(
  root: Element = document.body,
): Promise<string[]> {
  const results = await axe.run(root, {
    rules: Object.fromEntries(
      RULES_THAT_NEED_A_BROWSER.map((id) => [id, { enabled: false }]),
    ),
    resultTypes: ["violations"],
  });
  return results.violations.map(
    (v) =>
      `${v.id} (${v.impact}): ${v.help} → ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`,
  );
}
