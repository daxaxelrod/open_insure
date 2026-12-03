import { defineConfig, devices } from "@playwright/test";

const BACKEND_PORT = Number(process.env.E2E_BACKEND_PORT ?? 8001);
const FRONTEND_PORT = Number(process.env.E2E_FRONTEND_PORT ?? 3001);

// Ports differ from `make dev` (8000/3000) so both can run at once.
// The backend always starts fresh (new SQLite file + seed), so servers are
// never reused: a stale backend would carry users registered by a prior run.
export default defineConfig({
    testDir: "./tests",
    fullyParallel: false,
    workers: 1, // tests share one seeded backend; keep them ordered/predictable
    forbidOnly: !!process.env.CI,
    retries: process.env.CI ? 1 : 0,
    reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
    timeout: 60_000,
    expect: { timeout: 15_000 },
    use: {
        baseURL: `http://localhost:${FRONTEND_PORT}`,
        trace: "retain-on-failure",
        screenshot: "only-on-failure",
        viewport: { width: 1440, height: 900 }, // desktop layout (sider + navbar)
    },
    projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"], viewport: { width: 1440, height: 900 } } }],
    webServer: [
        {
            command: "./start-backend.sh",
            url: `http://127.0.0.1:${BACKEND_PORT}/admin/login/`,
            env: { E2E_BACKEND_PORT: String(BACKEND_PORT), E2E_FRONTEND_PORT: String(FRONTEND_PORT) },
            reuseExistingServer: false,
            timeout: 180_000,
            stdout: "pipe",
            stderr: "pipe",
        },
        {
            command: "./start-frontend.sh",
            url: `http://localhost:${FRONTEND_PORT}`,
            env: { E2E_BACKEND_PORT: String(BACKEND_PORT), E2E_FRONTEND_PORT: String(FRONTEND_PORT) },
            reuseExistingServer: false,
            timeout: 180_000,
        },
    ],
});
