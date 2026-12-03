import { clearAuthTokens, setAuthTokens } from "axios-jwt";
import "./api"; // registers axios-jwt's interceptor + browser localStorage adapter
import { getAccessToken, isLoggedIn } from "./authTokens";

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
