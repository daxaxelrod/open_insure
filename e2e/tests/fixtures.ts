import { test as base, expect, Page } from "@playwright/test";

export const DEMO_PASSWORD = "openinsure-demo"; // see policies/management/commands/seed_dev.py
export const ALICE = { email: "alice@example.com", first: "Alice" };
// axios-jwt's localStorage key for a production build (NODE_ENV=production)
export const TOKEN_KEY = "auth-tokens-production";

// Console noise that isn't an app bug (third-party / headless GPU quirks).
const IGNORED_CONSOLE = [
    /GPU stall due to ReadPixels/i,
    /WebGL/i,
    /Download the React DevTools/i,
];

type Fixtures = { consoleErrors: string[] };

/** `consoleErrors` collects console.error + uncaught page errors for the test. */
export const test = base.extend<Fixtures>({
    consoleErrors: async ({ page }, use) => {
        const errors: string[] = [];
        page.on("console", (msg) => {
            if (msg.type() !== "error") return;
            const text = msg.text();
            if (IGNORED_CONSOLE.some((re) => re.test(text))) return;
            errors.push(text);
        });
        page.on("pageerror", (err) => errors.push(`pageerror: ${err.message}`));
        await use(errors);
    },
});
export { expect };

export async function login(page: Page, email: string, password = DEMO_PASSWORD) {
    await page.goto("/login");
    await page.getByPlaceholder("Edward@lloyds.com").fill(email);
    await page.getByPlaceholder("******").fill(password);
    await page.locator("#onboarding-email-form").getByRole("button", { name: "Login" }).click();
    await expect(page).toHaveURL(/\/home$/);
}

export async function storedTokens(page: Page) {
    return page.evaluate((key) => window.localStorage.getItem(key), TOKEN_KEY);
}
