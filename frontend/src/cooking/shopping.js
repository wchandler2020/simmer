import { formatQuantity, normalize, toBase } from "./scale.js";

// Turn the raw API list into merged, readable items
export function buildShoppingItems(list) {
    const items = new Map(); // ingredient_id -> item being built

    for (const recipe of list.recipes) {
        const factor = recipe.servings / recipe.base_servings;
        for (const line of recipe.lines) {
            let item = items.get(line.ingredient_id);
            if (!item) {
                item = { ingredientId: line.ingredient_id, name: line.ingredient, isStaple: line.is_staple, recipes: [], buckets: new Map() };
                items.set(line.ingredient_id, item);
            }
            if (!item.recipes.includes(recipe.title)) item.recipes.push(recipe.title);
            if (line.quantity == null) continue; // "salt, to taste": listed, never counted

            // Add amounts within the same unit family: tbsp + cup are both teaspoons underneath
            const base = toBase(line.quantity * factor, line.unit);
            const bucket = item.buckets.get(base.family);
            if (bucket) bucket.value += base.value;
            else item.buckets.set(base.family, { value: base.value, unit: base.unit });
        }
    }

    const checked = new Set(list.checked);
    return [...items.values()]
        .map((item) => {
            const amounts = [...item.buckets.values()].map(({ value, unit }) => {
                const readable = normalize(value, unit);
                return formatQuantity(readable.value, readable.unit);
            });
            return {
                ingredientId: item.ingredientId,
                name: item.name,
                text: amounts.length ? `${amounts.join(" + ")} ${item.name}` : item.name,
                recipes: item.recipes,
                isStaple: item.isStaple,
                checked: checked.has(item.ingredientId),
            };
        })
        .sort((a, b) => a.name.localeCompare(b.name));
}