import { describe, expect, it } from "vitest";

import { formatDuration } from "./timers.js";

describe("formatDuration", () => {
    it("shows minutes and seconds", () => {
        expect(formatDuration(59_000)).toBe("0:59");
        expect(formatDuration(600_000)).toBe("10:00");
    });

    it("adds hours when needed", () => {
        expect(formatDuration(3_723_000)).toBe("1:02:03");
    });

    it("never shows 0:00 while time is left", () => {
        expect(formatDuration(400)).toBe("0:01");
    });

    it("shows 0:00 when finished", () => {
        expect(formatDuration(0)).toBe("0:00");
    });
});