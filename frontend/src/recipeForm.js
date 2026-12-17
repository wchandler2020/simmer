export const COURSES = [
    ["breakfast", "Breakfast"],
    ["appetizer", "Appetizer"],
    ["main", "Main"],
    ["side", "Side"],
    ["dessert", "Dessert"],
    ["drink", "Drink"],
];

// Must match RecipeIngredient.Unit in backend/recipes/models.py
export const UNITS = ["", "tsp", "tbsp", "cup", "fl oz", "ml", "l", "g", "kg", "oz", "lb", "pinch", "clove", "can"];

export const MAX_PHOTO_MB = 10;
export const PHOTO_TYPES = ["image/jpeg", "image/png", "image/webp"];

const newKey = () => crypto.randomUUID();

export const blankIngredient = () => ({ key: newKey(), ingredient: "", quantity: "", unit: "", note: "" });
export const blankStep = () => ({ key: newKey(), text: "", timer_minutes: "" });

export const emptyForm = () => ({
    title: "",
    description: "",
    course: "main",
    cuisine: "",
    prep_minutes: "",
    cook_minutes: "",
    servings: "4",
    tags: "",
    source_url: "",
    ingredients: [blankIngredient()],
    steps: [blankStep()],
});

// API recipe -> form state (edit mode)
export function fromRecipe(recipe) {
    return {
        title: recipe.title,
        description: recipe.description,
        course: recipe.course,
        cuisine: recipe.cuisine,
        prep_minutes: String(recipe.prep_minutes),
        cook_minutes: String(recipe.cook_minutes),
        servings: String(recipe.servings),
        tags: recipe.tags.join(", "),
        source_url: recipe.source_url ?? "",
        ingredients: recipe.ingredients.map((line) => ({
            key: newKey(),
            ingredient: line.ingredient,
            quantity: line.quantity ?? "",
            unit: line.unit,
            note: line.note,
        })),
        steps: recipe.steps.map((step) => ({
            key: newKey(),
            text: step.text,
            timer_minutes: step.timer_seconds ? String(step.timer_seconds / 60) : "",
        })),
    };
}

// Form state -> what RecipeWriteSerializer expects
export function toPayload(form) {
    return {
        title: form.title.trim(),
        description: form.description,
        course: form.course,
        cuisine: form.cuisine.trim(),
        prep_minutes: Number(form.prep_minutes) || 0,
        cook_minutes: Number(form.cook_minutes) || 0,
        servings: Number(form.servings) || 1,
        tags: form.tags.split(",").map((t) => t.trim()).filter(Boolean),
        source_url: form.source_url,
        ingredients: form.ingredients
            .filter((line) => line.ingredient.trim()) // skip blank rows
            .map((line) => ({
                ingredient: line.ingredient.trim(),
                quantity: line.quantity === "" ? null : Number(line.quantity),
                unit: line.unit,
                note: line.note.trim(),
            })),
        steps: form.steps
            .filter((step) => step.text.trim())
            .map((step) => ({
                text: step.text.trim(),
                timer_seconds: Number(step.timer_minutes) > 0 ? Math.round(Number(step.timer_minutes) * 60) : null,
            })),
    };
}

// DRF list errors come in two shapes; flatten both into readable lines
export function listErrors(value) {
    if (!value) return [];
    if (Array.isArray(value)) {
        return value.flatMap((item, i) =>
            typeof item === "string"
                ? [item]
                : Object.entries(item || {}).map(([field, msgs]) => `Row ${i + 1} ${field}: ${msgs[0]}`),
        );
    }
    return Object.values(value).flat();
}