import { expect, test } from "@playwright/test";

/** The content edges of the page, from the header's padded wrapper. */
async function edges(page: import("@playwright/test").Page) {
  return page.locator(".top .wrap").evaluate((wrap) => {
    const box = wrap.getBoundingClientRect();
    const style = getComputedStyle(wrap);
    return {
      left: box.left + parseFloat(style.paddingLeft),
      right: box.right - parseFloat(style.paddingRight),
    };
  });
}

test("the header is name, All projects, GitHub, then an icon-only theme switch on the page edges", async ({
  page,
}) => {
  await page.goto("/gate");
  const header = page.getByRole("banner");
  const theme = header.getByRole("button", { name: "Light theme" });
  await expect(theme).toBeVisible();
  await expect(theme).toHaveText("");
  const order = await header.locator("a, button").allTextContents();
  expect(order).toEqual(["Gatekeeper", "All projects", "GitHub", ""]);

  const { left, right } = await edges(page);
  const brand = await header.getByRole("link", { name: "Gatekeeper" }).boundingBox();
  const button = await theme.boundingBox();
  expect(Math.abs(brand!.x - left)).toBeLessThanOrEqual(0.5);
  // The 20px icon, not its 44px hit area, sits on the right edge.
  expect(Math.abs(button!.x + button!.width / 2 + 10 - right)).toBeLessThanOrEqual(0.5);
});

test("the gate page keeps one rhythm: 88px between sections, 12px under headings, 24px to content", async ({
  page,
}) => {
  await page.goto("/gate");
  const gaps = await page.evaluate(() => {
    const rect = (el: Element) => el.getBoundingClientRect();
    const sections = [...document.querySelectorAll("main.page > section")];
    const heads = [...document.querySelectorAll(".section-head")];
    return {
      sections: sections.slice(1).map((s, i) => Math.round(rect(s).top - rect(sections[i]!).bottom)),
      heading: heads.map((h) => Math.round(rect(h.children[1]!).top - rect(h.children[0]!).bottom)),
      content: heads.map((h) => Math.round(rect(h.nextElementSibling!).top - rect(h).bottom)),
    };
  });
  expect(new Set(gaps.sections)).toEqual(new Set([88]));
  expect(new Set(gaps.heading)).toEqual(new Set([12]));
  expect(new Set(gaps.content)).toEqual(new Set([24]));

  const { left, right } = await edges(page);
  for (const block of await page.locator("main .block").all()) {
    const box = (await block.boundingBox())!;
    expect(Math.abs(box.x - left)).toBeLessThanOrEqual(0.5);
    expect(Math.abs(box.x + box.width - right)).toBeLessThanOrEqual(0.5);
  }
});

test("data tables sort by a header and code blocks can be copied", async ({ page }) => {
  await page.goto("/gate");
  const table = page.locator(".block").first();
  await table.getByRole("button", { name: "Δ" }).click();
  await expect(table.locator("th").nth(3)).toHaveAttribute("aria-sort", "ascending");
  await expect(table.locator("tbody tr").first()).toContainText("Recall@k");
  await expect(
    page.locator(".block", { hasText: "shell" }).getByRole("button", { name: "Copy" }),
  ).toBeVisible();
});
