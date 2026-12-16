import { describe, expect, it } from "vitest";

import { buildShoppingItems } from "./shopping.js";

const recipe = (title, servings, base, lines) => ({ title, slug: title, servings, base_servings: base, lines });
const line = (id, ingredient, quantity, unit = "", isStaple = false) => ({
    ingredient_id: id,
    ingredient,
    quantity,
    unit,
    is_staple: isStaple,
});
const build = (recipes, checked = []) => buildShoppingItems({ recipes, checked });

describe("buildShoppingItems", () => {
    it("merges the same ingredient across recipes", () => {
        const items = build([
            recipe("Shakshuka", 4, 4, [line(1, "eggs", 6)]),
            recipe("Cookies", 24, 24, [line(1, "eggs", 2)]),
        ]);
        expect(items).toHaveLength(1);
        expect(items[0].text).toBe("8 eggs");
        expect(items[0].recipes).toEqual(["Shakshuka", "Cookies"]);
    });

    it("scales each recipe by its chosen servings", () => {
        const items = build([recipe("Shakshuka", 8, 4, [line(1, "eggs", 6)])]);
        expect(items[0].text).toBe("12 eggs");
    });

    it("adds amounts in the same unit family", () => {
        const items = build([
            recipe("A", 1, 1, [line(2, "butter", 4, "tbsp")]),
            recipe("B", 1, 1, [line(2, "butter", 0.5, "cup")]),
        ]);
        expect(items[0].text).toBe("¾ cup butter");
    });

    it("keeps volume and weight separate", () => {
        const items = build([
            recipe("A", 1, 1, [line(3, "flour", 1, "cup")]),
            recipe("B", 1, 1, [line(3, "flour", 100, "g")]),
        ]);
        expect(items[0].text).toBe("1 cup + 100 g flour");
    });

    it("lists unmeasured ingredients by name", () => {
        const items = build([recipe("A", 1, 1, [line(4, "salt", null)])]);
        expect(items[0].text).toBe("salt");
    });

    it("marks checked and staple items", () => {
        const items = build([recipe("A", 1, 1, [line(4, "salt", 1, "tsp", true), line(5, "lemon", 1)])], [5]);
        const byName = Object.fromEntries(items.map((i) => [i.name, i]));
        expect(byName.salt.isStaple).toBe(true);
        expect(byName.lemon.checked).toBe(true);
    });

    it("sorts alphabetically", () => {
        const items = build([recipe("A", 1, 1, [line(6, "zucchini", 1), line(7, "apples", 2)])]);
        expect(items.map((i) => i.name)).toEqual(["apples", "zucchini"]);
    });
});