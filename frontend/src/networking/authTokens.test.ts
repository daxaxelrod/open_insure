import { clearAuthTokens, setAuthTokens } from "axios-jwt";
import "./api"; // registers axios-jwt's interceptor + browser localStorage adapter
import { STORAGE_KEY as AXIOS_JWT_STORAGE_KEY } from "axios-jwt/dist/src/StorageKey";
import { STORAGE_KEY, getAccessToken, isLoggedIn, nodeEnvFor } from "./authTokens";

// Guards the coupling between our sync helpers and axios-jwt's storage key.
describe("authTokens sync helpers", () => {
    afterEach(async () => {
        await clearAuthTokens();
    });

    it("reflects tokens written by axios-jwt", async () => {
        expect(isLoggedIn()).toBe(false);
        await setAuthTokens({ accessToken: "a.b.c", refreshToken: "r.e.f" });
        expect(isLoggedIn()).toBe(true);
        expect(getAccessToken()).toBe("a.b.c");
        await clearAuthTokens();
        expect(isLoggedIn()).toBe(false);
        expect(getAccessToken()).toBeUndefined();
    });
});

describe("nodeEnvFor", () => {
    it("matches axios-jwt's storage key in this environment", () => {
        expect(STORAGE_KEY).toBe(AXIOS_JWT_STORAGE_KEY);
    });

    it("maps any production build mode to 'production'", () => {
        expect(nodeEnvFor({ PROD: true, MODE: "production" })).toBe("production");
        expect(nodeEnvFor({ PROD: true, MODE: "staging" })).toBe("production");
    });

    it("maps dev-server modes to 'development' and vitest to 'test'", () => {
        expect(nodeEnvFor({ PROD: false, MODE: "development" })).toBe("development");
        expect(nodeEnvFor({ PROD: false, MODE: "staging" })).toBe("development");
        expect(nodeEnvFor({ PROD: false, MODE: "test" })).toBe("test");
    });
});
