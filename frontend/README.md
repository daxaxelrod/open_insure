
# Open insure frontend

 theme color for illustrations #39A4FB



# Getting Started

Built with [Vite](https://vite.dev/) + React 18 + TypeScript, using [Redux Toolkit](https://redux-toolkit.js.org/).
(Migrated from Create React App in Dec 2026.) Requires Node >= 20.19.

Environment variables keep their CRA-era `REACT_APP_` prefix (see `.env.example`) and are read in code via
`import.meta.env.REACT_APP_*`. They are baked in at build time, from `.env` files or the process environment.

## Available Scripts

- `npm start` - dev server on [http://localhost:3000](http://localhost:3000) with hot reload.
- `npm test` - runs the [Vitest](https://vitest.dev/) suite once (`npx vitest` for watch mode).
- `npm run build` - type-checks, then builds the production bundle into `build/` (serve with `npx serve -s build`).
- `npm run preview` - serves the production build locally.
- `npm run typecheck` / `npm run lint` - TypeScript and ESLint checks.
