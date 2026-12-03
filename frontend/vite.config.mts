/// <reference types="vitest/config" />
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import svgr from "vite-plugin-svgr";

// Migrated from Create React App (react-scripts 5).
// - Env vars keep their CRA-era `REACT_APP_` prefix (read via import.meta.env),
//   so `.env` files and Docker build args keep working unchanged.
// - Output goes to `build/` (what the Dockerfile serves), dev server on :3000.
export default defineConfig({
    plugins: [react(), svgr({ include: "**/*.svg?react" })],
    envPrefix: "REACT_APP_",
    server: {
        port: 3000,
    },
    preview: {
        port: 3000,
    },
    build: {
        outDir: "build",
    },
    test: {
        environment: "jsdom",
        globals: true,
        setupFiles: "./src/setupTests.ts",
        passWithNoTests: true,
    },
});
