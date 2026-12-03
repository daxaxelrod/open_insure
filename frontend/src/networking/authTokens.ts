// Synchronous token helpers.
//
// axios-jwt >= 2 (required for axios 1.x) made isLoggedIn/getAccessToken
// async so it could support React Native storage. This app renders routes and
// runs effects based on login state synchronously, so we read the same
// localStorage entry axios-jwt writes (via its default browser localStorage
// adapter) directly. Key format mirrors axios-jwt's STORAGE_KEY:
// `auth-tokens-${process.env.NODE_ENV}`. Vite's MODE only equals NODE_ENV for
// the default modes (`vite build --mode staging` still bundles deps with
// NODE_ENV=production), so derive the NODE_ENV value instead of using MODE.
import type { IAuthTokens } from "axios-jwt";

type ViteEnvFlags = { PROD: boolean; MODE: string };

/** The process.env.NODE_ENV value Vite/Vitest give axios-jwt for this env. */
export const nodeEnvFor = ({ PROD, MODE }: ViteEnvFlags): string =>
    PROD ? "production" : MODE === "test" ? "test" : "development";

export const STORAGE_KEY = `auth-tokens-${nodeEnvFor(import.meta.env)}`;

const readTokens = (): Partial<IAuthTokens> | undefined => {
    try {
        const raw = window.localStorage.getItem(STORAGE_KEY);
        return raw ? JSON.parse(raw) : undefined;
    } catch {
        return undefined;
    }
};

/** True if a refresh token is stored (same check as axios-jwt's isLoggedIn). */
export const isLoggedIn = (): boolean => !!readTokens()?.refreshToken;

/** The stored access token, if any. */
export const getAccessToken = (): string | undefined =>
    readTokens()?.accessToken;
