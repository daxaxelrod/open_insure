import { ALICE, TOKEN_KEY, expect, login, storedTokens, test } from "./fixtures";

test("home page renders without console errors", async ({ page, consoleErrors }) => {
    await page.goto("/");
    await expect(page.getByRole("link", { name: "Register" }).first()).toBeVisible();
    await expect(page.getByRole("link", { name: "Login" }).first()).toBeVisible();
    await page.waitForLoadState("networkidle");
    expect(consoleErrors).toEqual([]);
});

test("register a new user, then log out", async ({ page, consoleErrors }) => {
    const email = `e2e-${Date.now()}@example.com`;
    await page.goto("/join");
    await page.getByPlaceholder("First name").fill("Eve");
    await page.getByPlaceholder("Last name").fill("Tester");
    await page.getByPlaceholder("Email").fill(email);
    await page.getByPlaceholder("Password").fill("correct-horse-battery");
    await page.locator("#onboarding-email-form").getByRole("button", { name: "Register" }).click();

    await expect(page).toHaveURL(/\/home$/);
    await expect(page.getByText("Hi Eve")).toBeVisible();
    expect(await storedTokens(page)).toContain("refreshToken");

    await page.goto("/me");
    await expect(page.getByText(email)).toBeVisible();
    await page.getByRole("button", { name: "Logout" }).click();
    await expect(page).toHaveURL(/\/login$/);
    expect(await storedTokens(page)).toBeNull();
    expect(consoleErrors).toEqual([]);
});

test.describe("seeded demo user", () => {
    test.beforeEach(async ({ page }) => {
        await login(page, ALICE.email);
    });

    test("dashboard, policy detail, claims, premiums, profile", async ({ page, consoleErrors }) => {
        // Dashboard: public policy search
        await expect(page.getByText(`Hi ${ALICE.first}`)).toBeVisible();
        await expect(page.getByText("Demo Phone Pod").first()).toBeVisible();
        await expect(page.getByText("Demo Audio Pod").first()).toBeVisible();

        // My policies
        await page.goto("/policies");
        await expect(page.getByRole("heading", { name: "My Policies" })).toBeVisible();
        await expect(page.getByText("Demo Phone Pod").first()).toBeVisible();
        await page.getByRole("tab", { name: "My Premiums" }).click();
        await page.getByRole("tab", { name: /Claims/ }).click();
        await expect(page.getByText("Cracked screen at the park").first()).toBeVisible();

        // Policy detail
        await page.getByRole("tab", { name: "Policies" }).click();
        await page.getByText("Demo Phone Pod").first().click();
        await expect(page).toHaveURL(/\/policy\/\d+$/);
        await expect(page.getByRole("heading", { name: "Demo Phone Pod" })).toBeVisible();

        await page.getByRole("tab", { name: "Members" }).click();
        await expect(page.locator(".ant-tabs-tabpane-active").getByText("Bob Baker")).toBeVisible();

        await page.getByRole("tab", { name: "Premiums" }).click();
        await expect(page.locator(".ant-tabs-tabpane-active")).not.toBeEmpty();

        await page.getByRole("tab", { name: "Claims" }).click();
        await page.getByText("Cracked screen at the park").first().click();
        await expect(page).toHaveURL(/\/policy\/\d+\/claims\/\d+$/);
        await expect(page.getByText("Cracked screen at the park").first()).toBeVisible();

        // Policy settings
        const policyUrl = page.url().replace(/\/claims\/\d+$/, "");
        await page.goto(`${policyUrl}/settings`);
        await expect(page.getByText(/settings/i).first()).toBeVisible();

        // Profile
        await page.goto("/me");
        await expect(page.getByText(ALICE.email)).toBeVisible();
        await expect(page.getByRole("heading", { name: /Alice Anders/ })).toBeVisible();

        expect(consoleErrors).toEqual([]);
    });

    test("session survives a reload, refreshing an expired access token", async ({ page, consoleErrors }) => {
        // Swap in an access token that expired an hour ago; axios-jwt must
        // use the (valid) refresh token to get a new one on the next request.
        const tokens = JSON.parse((await storedTokens(page))!);
        const b64 = (o: object) => Buffer.from(JSON.stringify(o)).toString("base64url");
        const expired = `${b64({ alg: "HS256", typ: "JWT" })}.${b64({
            token_type: "access",
            exp: Math.floor(Date.now() / 1000) - 3600,
            user_id: "1",
        })}.sig`;
        await page.evaluate(
            ([key, value]) => window.localStorage.setItem(key, value),
            [TOKEN_KEY, JSON.stringify({ ...tokens, accessToken: expired })] as const
        );

        const refreshed = page.waitForResponse(
            (r) => r.url().endsWith("/api/token/refresh/") && r.status() === 200
        );
        await page.goto("/policies");
        await refreshed;
        await expect(page.getByText("Demo Phone Pod").first()).toBeVisible();
        const after = JSON.parse((await storedTokens(page))!);
        expect(after.accessToken).not.toBe(expired);

        await page.reload();
        await expect(page).toHaveURL(/\/policies$/);
        await expect(page.getByText(`Hi ${ALICE.first}`)).toBeVisible();
        await expect(page.getByText("Demo Phone Pod").first()).toBeVisible();
        expect(consoleErrors).toEqual([]);
    });

    test("logout clears the session", async ({ page }) => {
        await page.goto("/me");
        await page.getByRole("button", { name: "Logout" }).click();
        await expect(page).toHaveURL(/\/login$/);
        expect(await storedTokens(page)).toBeNull();
        // Nothing from alice's session is left in persisted redux state
        // (shared-device leak; next user would briefly see it too).
        const persisted = () =>
            page.evaluate(() =>
                Object.keys(window.localStorage)
                    .filter((k) => k.startsWith("persist:"))
                    .map((k) => window.localStorage.getItem(k))
                    .join("\n")
            );
        await expect.poll(persisted).not.toContain(ALICE.email);
        await expect.poll(persisted).not.toContain("Demo Phone Pod");

        // logged-in routes bounce back to the public home page
        await page.goto("/policies");
        await expect(page).toHaveURL(/\/$/);
        await expect(page.getByRole("link", { name: "Login" }).first()).toBeVisible();
    });
});
