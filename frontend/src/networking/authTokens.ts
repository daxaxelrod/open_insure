// Synchronous token helpers.
//
// axios-jwt >= 2 (required for axios 1.x) made isLoggedIn/getAccessToken
// async so it could support React Native storage. This app renders routes and
// runs effects based on login state synchronously, so we read the same
// localStorage entry axios-jwt writes (via its default browser localStorage
// adapter) directly. Key format mirrors axios-jwt's STORAGE_KEY:
// `auth-tokens-${process.env.NODE_ENV}` (Vite's MODE matches NODE_ENV for the
// default development/production modes).
import type { IAuthTokens } from "axios-jwt";

const STORAGE_KEY = `auth-tokens-${import.meta.env.MODE}`;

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
