import { expect, test } from "@playwright/test";

test("opens with the default example answered, with a citation that opens its source", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByText("How do I enable HTTP/2?", { exact: true }).first()).toBeVisible();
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
  await expect(page.getByRole("button", { name: /^Open source 1/ }).first()).toBeVisible();
});

test("fits the screen without sideways scrolling", async ({ page }) => {
  for (const path of ["/", "/gate"]) {
    await page.goto(path);
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(overflow, path).toBeLessThanOrEqual(0);
  }
});
