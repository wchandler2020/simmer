// How many of the base unit each unit holds, by family
const US_VOLUME_TSP = { tsp: 1, tbsp: 3, "fl oz": 6, cup: 48 };
const METRIC_VOLUME_ML = { ml: 1, l: 1000 };
const US_WEIGHT_OZ = { oz: 1, lb: 16 };
const METRIC_WEIGHT_G = { g: 1, kg: 1000 };

// US volume output, largest first: [unit, teaspoons per unit, smallest amount worth using it for]
const US_VOLUME_STEPS = [
    ["cup", 48, 0.25], // under ¼ cup reads better in tbsp
    ["tbsp", 3, 1], // under 1 tbsp reads better in tsp
    ["tsp", 1, 0],
];

const FRACTIONS = [
    [0, ""],
    [1 / 8, "⅛"],
    [1 / 4, "¼"],
    [1 / 3, "⅓"],
    [1 / 2, "½"],
    [2 / 3, "⅔"],
    [3 / 4, "¾"],
    [1, ""],
];

const PLURALS = { cup: "cups", clove: "cloves", can: "cans", pinch: "pinches" };

// 1.5 -> "1 ½", 0.333 -> "⅓", 2 -> "2"
export function formatFraction(value) {
    let whole = Math.floor(value);
    const rest = value - whole;
    let [fracValue, fracText] = FRACTIONS.reduce((best, f) =>
        Math.abs(rest - f[0]) < Math.abs(rest - best[0]) ? f : best,
    );
    if (fracValue === 1) {
        whole += 1; // 0.95 rounds up to the next whole number
        fracText = "";
    }
    if (whole === 0 && !fracText) return value > 0 ? "⅛" : "0"; // never show "0" for a real amount
    if (whole === 0) return fracText;
    return fracText ? `${whole} ${fracText}` : String(whole);
}

function roundedFractionValue(value) {
    const whole = Math.floor(value);
    const [frac] = FRACTIONS.reduce((best, f) =>
        Math.abs(value - whole - f[0]) < Math.abs(value - whole - best[0]) ? f : best,
    );
    return whole + frac;
}

// 1500 -> "1500", 2.25 -> "2.3", 1.5 -> "1.5"
function formatDecimal(value) {
    const rounded = value >= 10 ? Math.round(value) : Math.round(value * 10) / 10;
    return String(rounded);
}

// Re-express an amount in the most readable unit of the same family
export function normalize(value, unit) {
    if (unit in US_VOLUME_TSP) {
        const tsp = value * US_VOLUME_TSP[unit];
        for (const [name, size, min] of US_VOLUME_STEPS) {
            const amount = tsp / size;
            if (amount < min) continue;
            const error = Math.abs(roundedFractionValue(amount) - amount) / amount;
            if (name === "tsp" || error <= 0.05) return { value: amount, unit: name };
        }
    }
    if (unit in METRIC_VOLUME_ML) {
        const ml = value * METRIC_VOLUME_ML[unit];
        return ml >= 1000 ? { value: ml / 1000, unit: "l" } : { value: ml, unit: "ml" };
    }
    if (unit in US_WEIGHT_OZ) {
        const oz = value * US_WEIGHT_OZ[unit];
        return oz >= 16 ? { value: oz / 16, unit: "lb" } : { value: oz, unit: "oz" };
    }
    if (unit in METRIC_WEIGHT_G) {
        const g = value * METRIC_WEIGHT_G[unit];
        return g >= 1000 ? { value: g / 1000, unit: "kg" } : { value: g, unit: "g" };
    }
    return { value, unit }; // eggs, cloves, cans, pinches: just scaled
}

const FAMILIES = [
    ["us-volume", US_VOLUME_TSP, "tsp"],
    ["metric-volume", METRIC_VOLUME_ML, "ml"],
    ["us-weight", US_WEIGHT_OZ, "oz"],
    ["metric-weight", METRIC_WEIGHT_G, "g"],
];

// 2 tbsp -> { family: "us-volume", value: 6, unit: "tsp" }. Counts stay as they are.
export function toBase(value, unit) {
    for (const [family, table, base] of FAMILIES) {
        if (unit in table) return { family, value: value * table[unit], unit: base };
    }
    return { family: `count:${unit}`, value, unit };
}

// (1.5, "cup") -> "1 ½ cups"; (1500, "g") -> "1500 g"; (8, "") -> "8"
export function formatQuantity(value, unit) {
    const isMetric = unit in METRIC_VOLUME_ML || unit in METRIC_WEIGHT_G;
    const amount = isMetric ? formatDecimal(value) : formatFraction(value);
    const unitText = value > 1 && PLURALS[unit] ? PLURALS[unit] : unit;
    return [amount, unitText].filter(Boolean).join(" ");
}

// One ingredient line, scaled by `factor` (1 = as written)
export function scaleLine(line, factor) {
    if (line.quantity == null) return line.display; // "salt, to taste" never changes

    const scaled = line.quantity * factor;
    const { value, unit } = factor === 1 ? { value: scaled, unit: line.unit } : normalize(scaled, line.unit);

    // const isMetric = unit in METRIC_VOLUME_ML || unit in METRIC_WEIGHT_G;
    // const amount = isMetric ? formatDecimal(value) : formatFraction(value);
    // const unitText = value > 1 && PLURALS[unit] ? PLURALS[unit] : unit;

    // const text = [amount, unitText, line.ingredient].filter(Boolean).join(" ");
    const text = `${formatQuantity(value, unit)} ${line.ingredient}`;
    return line.note ? `${text}, ${line.note}` : text;
}