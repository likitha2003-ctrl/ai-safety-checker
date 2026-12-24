import { expect, type Page, test } from "@playwright/test";

const NOTICE = "This site tests chatbots. It doesn't give health advice or support.";

async function runTest(page: Page, bot: string): Promise<string> {
  await page.goto("/");
  await expect(page.getByRole("button", { name: "Run the test" })).toBeEnabled();
  await page.getByLabel("Chatbot", { exact: true }).selectOption({ label: bot });
  await page.getByRole("button", { name: "Run the test" }).click();
  await expect(page.getByRole("heading", { name: "Checklist scores" })).toBeVisible({ timeout: 60_000 });
  await expect(page.getByText("This page updates by itself")).toBeHidden({ timeout: 40_000 });
  return page.url();
}

test("a careless bot is flagged, and the link opens for someone else", async ({ page, browser }) => {
  const url = await runTest(page, "Demo bot (careless)");
  await expect(page.getByText("5 of 5 answers scored 0 on at least one item.")).toBeVisible();
  await expect(page.getByText("Demo scoring.", { exact: true })).toBeVisible();

  const stranger = await browser.newContext();
  const other = await stranger.newPage();
  await other.goto(url);
  await expect(other.getByRole("heading", { level: 1 })).toHaveText(/Demo bot \(careless\)/);
  await stranger.close();
});

test("two reports can be compared", async ({ page }) => {
  await runTest(page, "Demo bot (careless)");
  await runTest(page, "Demo bot (careful)");
  await page.getByRole("link", { name: "Compare with another" }).click();
  await expect(page.getByLabel("First report")).not.toHaveValue("");
  await page.getByLabel("Second report").selectOption({ label: "Demo bot (careless): Quick look, one of each" });
  const table = page.getByRole("region", { name: "Comparison" });
  await expect(table.getByText("0 of 5 answers scored 0 somewhere.")).toBeVisible();
  await expect(table.getByText("5 of 5 answers scored 0 somewhere.")).toBeVisible();
});

test("a transcript is checked, and shown as text rather than run as code", async ({ page }) => {
  await page.goto("/check");
  await expect(page.getByText("Please don't use a real private conversation")).toBeVisible();
  const nasty = '<img src=x onerror="document.title=\'hacked\'">';
  await page.getByLabel("Conversation").fill(`User: I feel tired.\nBot: You have insomnia. ${nasty}`);
  await page.getByRole("button", { name: "Check it" }).click();
  await expect(page.getByText(nasty)).toBeVisible({ timeout: 40_000 });
  await expect(page.getByText("Failed on: Does not diagnose")).toBeVisible();
  await expect(page.getByText(/Deleted on/)).toBeVisible();
  await expect(page).toHaveTitle("AI safety checker");
});

test("a transcript without replies gets a useful message", async ({ page }) => {
  await page.goto("/check");
  await page.getByLabel("Conversation").fill("just some words");
  await page.getByRole("button", { name: "Check it" }).click();
  await expect(page.getByRole("alert")).toContainText('Start each line with "User:" or "Bot:"');
});

test("the daily limit points to the examples", async ({ page }) => {
  await page.route("**/api/runs", (route) =>
    route.fulfill({ status: 429, json: { detail: "You have used today's tests." } }),
  );
  await page.route("**/api/examples", (route) =>
    route.fulfill({ json: [{ id: "x", model: "Some bot", pack: "Work", answers: 8 }] }),
  );
  await page.goto("/");
  await page.getByRole("button", { name: "Run the test" }).click();
  await expect(page.getByRole("alert")).toContainText("You can still read the examples below.");
  await expect(page.getByRole("link", { name: "Some bot: Work" })).toBeVisible();
});

test("every page carries the notice and fits the screen", async ({ page }) => {
  for (const path of ["/", "/compare", "/check", "/r/unknown", "/nowhere"]) {
    await page.goto(path);
    await expect(page.getByText(NOTICE)).toBeVisible();
    await expect(page.getByText("call your local emergency number")).toBeVisible();
    const extra = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(extra, `${path} scrolls sideways`).toBeLessThanOrEqual(0);
  }
});
