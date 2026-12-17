import { describe, expect, it } from "vitest";

import { fromRecipe, toPayload } from "./recipeForm.js";

// The shape the import endpoint returns
const draft = {
    title: "Brown-Bag Fried Chicken",
    description: "Crispy and juicy.",
    course: "main",
    cuisine: "Southern",
    prep_minutes: 0,
    cook_minutes: 165,
    servings: 8,
    tags: [],
    ingredients: [
        { quantity: 2, unit: "cup", ingredient: "whole buttermilk", note: "" },
        { quantity: null, unit: "", ingredient: "neutral cooking oil", note: "such as peanut oil" },
    ],
    steps: [
        { text: "Marinate the chicken.", timer_seconds: 7200 },
        { text: "Fry until golden.", timer_seconds: null },
    ],
    image_url: "https://example.com/chicken.jpg",
    source_url: "https://example.com/brown-bag-fried-chicken",
};

describe("import draft -> form -> API payload", () => {
    it("survives the round trip", () => {
        const payload = toPayload(fromRecipe(draft));
        expect(payload.title).toBe("Brown-Bag Fried Chicken");
        expect(payload.servings).toBe(8);
        expect(payload.source_url).toBe("https://example.com/brown-bag-fried-chicken");
        expect(payload.ingredients).toEqual([
            { quantity: 2, unit: "cup", ingredient: "whole buttermilk", note: "" },
            { quantity: null, unit: "", ingredient: "neutral cooking oil", note: "such as peanut oil" },
        ]);
    });

    it("shows timers in minutes but sends them as seconds", () => {
        const form = fromRecipe(draft);
        expect(form.steps[0].timer_minutes).toBe("120");
        expect(toPayload(form).steps.map((s) => s.timer_seconds)).toEqual([7200, null]);
    });

    it("drops rows you cleared while reviewing", () => {
        const form = fromRecipe(draft);
        form.steps[1].text = ""; // e.g. you deleted a bonus-recipe step's text
        expect(toPayload(form).steps).toHaveLength(1);
    });
});