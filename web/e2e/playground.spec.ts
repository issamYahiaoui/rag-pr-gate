import { expect, test } from "@playwright/test";

test("opens with the default example answered, with a citation that opens its source", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByText("How do I enable HTTP/2?", { exact: true }).first()).toBeVisible();
  await expect(page.locator(".answer code").first()).toHaveText("client = httpx.AsyncClient(http2=True)");
  const citation = page.getByRole("button", { name: /^Open source 1/ }).first();
  await expect(citation).toBeVisible();
  await citation.click();
  await expect(page.getByLabel("Source passage")).toContainText("Characters");
});

test("answers an edited question typed with the keyboard", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("button", { name: /^Open source 1/ }).first()).toBeVisible();
  const input = page.getByLabel("Question");
  await input.fill("How do I upload files with a multipart request?");
  await input.press("Enter");
  await expect(page.getByText("How do I upload files with a multipart request?")).toBeVisible();
  await expect(page.getByRole("button", { name: /^Open source 1/ })).toHaveCount(2);
});

test("shows the recorded gate failing, then passing, and asks a lost question live", async ({ page }) => {
  await page.goto("/gate");
  await expect(page.getByText("Recorded, not live.")).toBeVisible();
  await expect(page.getByRole("heading", { name: /gate failed/ })).toBeVisible();
  await expect(page.getByRole("heading", { name: /gate passed/ })).toBeVisible();
  await page.getByRole("link", { name: "Ask it live" }).first().click();
  await expect(page).toHaveURL(/#q=/);
  await expect(page.getByText("Are response header lookups case-insensitive in httpx?")).toBeVisible();
  await expect(page.getByRole("button", { name: /^Open source \d+:/ }).first()).toBeVisible();
});

test("fits the screen without sideways scrolling", async ({ page }) => {
  for (const path of ["/", "/gate", "/no-such-page"]) {
    await page.goto(path);
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(overflow, path).toBeLessThanOrEqual(0);
  }
  await page.goto("/gate");
  for (const table of await page.locator(".scroll").all()) {
    const hidden = await table.evaluate((el) => el.scrollWidth - el.clientWidth);
    expect(hidden, "gate table").toBeLessThanOrEqual(0);
  }
});

test("is dark by default, and the theme button switches to light and remembers it", async ({ page }) => {
  await page.goto("/gate");
  const html = page.locator("html");
  await expect(html).not.toHaveAttribute("data-theme", "light");
  const toggle = page.getByRole("button", { name: "Light theme" });
  await expect(toggle).toHaveAttribute("aria-pressed", "false");
  await toggle.click();
  await expect(html).toHaveAttribute("data-theme", "light");
  await page.goto("/");
  await expect(html).toHaveAttribute("data-theme", "light");
  await expect(page.getByRole("button", { name: "Light theme" })).toHaveAttribute("aria-pressed", "true");
});

test("every page has the same header, and unknown paths get a styled 404", async ({ page }) => {
  for (const path of ["/", "/gate", "/no-such-page"]) {
    await page.goto(path);
    const header = page.getByRole("banner");
    await expect(header.getByRole("link", { name: "Gatekeeper" })).toBeVisible();
    await expect(header.getByRole("link", { name: "GitHub" })).toBeVisible();
    await expect(header.getByRole("link", { name: "All projects" })).toBeVisible();
    await expect(header.getByRole("button", { name: "Light theme" })).toBeVisible();
  }
  await expect(page.getByRole("heading", { name: "Nothing here." })).toBeVisible();
});
