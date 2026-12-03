import { formatCents } from "./moneyUtils";

describe("formatCents", () => {
    it("converts integer cents to a two-decimal dollar string", () => {
        expect(formatCents(1999)).toBe("19.99");
        expect(formatCents(500)).toBe("5.00");
        expect(formatCents(0)).toBe("0.00");
        expect(formatCents(5)).toBe("0.05");
    });
});
