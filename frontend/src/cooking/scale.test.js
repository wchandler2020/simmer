import { describe, expect, it } from "vitest";

import { formatFraction, scaleLine } from "./scale.js";

const line = (quantity, unit, ingredient, note = "") => ({
    quantity,
    unit,
    ingredient,
    note,
    display: `${ingredient}, ${note}`,
});

describe("formatFraction", () => {
    it("shows kitchen fractions", () => {
        expect(formatFraction(1.5)).toBe("1 ½");
        expect(formatFraction(0.75)).toBe("¾");
        expect(formatFraction(0.333)).toBe("⅓");
        expect(formatFraction(2)).toBe("2");
    });

    it("never shows zero for a real amount", () => {
        expect(formatFraction(0.03)).toBe("⅛");
    });

    it("rounds up when the fraction is nearly whole", () => {
        expect(formatFraction(1.96)).toBe("2");
    });
});

describe("scaleLine", () => {
    it("leaves units alone at the original size, but tidies fractions", () => {
        expect(scaleLine(line(0.333, "cup", "sugar"), 1)).toBe("⅓ cup sugar");
        expect(scaleLine(line(12, "tbsp", "butter"), 1)).toBe("12 tbsp butter"); // the author's choice stands
    });

    it("steps up to a bigger unit when it lands on a clean fraction", () => {
        expect(scaleLine(line(6, "tbsp", "butter"), 2)).toBe("¾ cup butter");
        expect(scaleLine(line(1, "tsp", "salt"), 3)).toBe("1 tbsp salt");
    });

    it("keeps the smaller unit when a bigger one would be inaccurate", () => {
        expect(scaleLine(line(3, "tbsp", "butter"), 2)).toBe("6 tbsp butter"); // not "⅓ cup" (11% off)
    });

    it("steps down when amounts shrink", () => {
        expect(scaleLine(line(1, "cup", "milk"), 0.25)).toBe("¼ cup milk");
        expect(scaleLine(line(1, "tbsp", "honey"), 0.5)).toBe("1 ½ tsp honey");
    });

    it("uses decimals for metric", () => {
        expect(scaleLine(line(500, "g", "flour"), 3)).toBe("1.5 kg flour");
        expect(scaleLine(line(250, "ml", "stock"), 2)).toBe("500 ml stock");
    });

    it("steps up weight", () => {
        expect(scaleLine(line(10, "oz", "pasta"), 2)).toBe("1 ¼ lb pasta");
    });

    it("scales counts and pluralizes units", () => {
        expect(scaleLine(line(6, "", "eggs"), 0.5)).toBe("3 eggs");
        expect(scaleLine(line(2, "clove", "garlic", "minced"), 2)).toBe("4 cloves garlic, minced");
    });

    it("never changes lines without a quantity", () => {
        const toTaste = { quantity: null, unit: "", ingredient: "salt", note: "to taste", display: "salt, to taste" };
        expect(scaleLine(toTaste, 3)).toBe("salt, to taste");
    });
});