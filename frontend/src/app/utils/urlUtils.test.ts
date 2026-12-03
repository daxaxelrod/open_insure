import { safeExternalUrl } from "./urlUtils";

describe("safeExternalUrl", () => {
    it("passes through http(s) URLs", () => {
        expect(safeExternalUrl("https://www.linkedin.com/in/someone")).toBe(
            "https://www.linkedin.com/in/someone"
        );
        expect(safeExternalUrl("  http://twitter.com/x ")).toBe(
            "http://twitter.com/x"
        );
    });

    it("rejects script and other non-http schemes", () => {
        expect(safeExternalUrl("javascript:alert(1)")).toBeUndefined();
        expect(safeExternalUrl(" JavaScript:alert(1)")).toBeUndefined();
        expect(
            safeExternalUrl("data:text/html,<script>alert(1)</script>")
        ).toBeUndefined();
        expect(safeExternalUrl("vbscript:msgbox(1)")).toBeUndefined();
    });

    it("rejects empty values", () => {
        expect(safeExternalUrl(undefined)).toBeUndefined();
        expect(safeExternalUrl(null)).toBeUndefined();
        expect(safeExternalUrl("")).toBeUndefined();
    });

    it("assumes https for bare domains", () => {
        expect(safeExternalUrl("linkedin.com/in/someone")).toBe(
            "https://linkedin.com/in/someone"
        );
    });
});
