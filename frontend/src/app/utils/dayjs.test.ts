import dayjs from "./dayjs";

// Formats previously produced by moment-timezone across the app.
describe("dayjs (moment replacement)", () => {
    const d = dayjs("2024-01-03T15:04:00");

    it("supports the format tokens the app uses", () => {
        expect(d.format("MMM Do, YYYY")).toBe("Jan 3rd, 2024");
        expect(d.format("MMMM Do YYYY")).toBe("January 3rd 2024");
        expect(d.format("LL")).toBe("January 3, 2024");
        expect(d.format("h:mm a")).toBe("3:04 pm");
        expect(d.format("MMM 'YY")).toBe("Jan '24");
    });

    it("parses custom formats and computes durations / relative time", () => {
        expect(dayjs("Jan 03, 2024", "MMM DD, YYYY").isSame(d, "day")).toBe(
            true
        );
        const diff = dayjs.duration(d.add(1, "day").add(2, "hour").diff(d));
        expect([diff.days(), diff.hours()]).toEqual([1, 2]);
        expect(dayjs().subtract(3, "day").fromNow()).toBe("3 days ago");
    });
});
