"""Turn recipe pages from other sites into Simmer drafts.

Most recipe sites embed a schema.org Recipe as JSON-LD (it's how Google shows recipe cards).
Everything here is pure: text in, data out. Fetching the page is the view's job (step 7.2).
"""
import html
import json
import re
from fractions import Fraction
from html.parser import HTMLParser

# ---------- Text cleanup ----------

TAG_RE = re.compile(r"<[^>]+>")
# Paragraphs and line breaks inside a step's HTML should become separate steps
BLOCK_BREAK_RE = re.compile(r"<\s*(?:br\s*/?|/p|/li|/div)\s*>", re.IGNORECASE)


def clean_text(value):
    """'<p>Cozy &amp; quick.</p>' -> 'Cozy & quick.'"""
    if not value:
        return ""
    text = html.unescape(TAG_RE.sub(" ", str(value)))
    return " ".join(text.split())


def _first(value):
    """Many schema.org fields may be a single value or a list; take the first either way."""
    if isinstance(value, list):
        return value[0] if value else ""
    return value or ""


def _first_image(value):
    if isinstance(value, list):
        return _first_image(value[0]) if value else ""
    if isinstance(value, dict):
        return value.get("url", "")
    return value or ""


# ---------- Ingredients ----------

UNICODE_FRACTIONS = {
    "½": " 1/2", "⅓": " 1/3", "⅔": " 2/3", "¼": " 1/4", "¾": " 3/4",
    "⅛": " 1/8", "⅜": " 3/8", "⅝": " 5/8", "⅞": " 7/8",
}

# Every spelling we accept -> Simmer's unit (must match RecipeIngredient.Unit)
UNIT_ALIASES = {
    "teaspoon": "tsp", "teaspoons": "tsp", "tsp": "tsp", "tsps": "tsp",
    "tablespoon": "tbsp", "tablespoons": "tbsp", "tbsp": "tbsp", "tbsps": "tbsp", "tbs": "tbsp",
    "cup": "cup", "cups": "cup", "c": "cup",
    "fluid ounce": "fl oz", "fluid ounces": "fl oz", "fl oz": "fl oz", "fl. oz": "fl oz",
    "ounce": "oz", "ounces": "oz", "oz": "oz",
    "pound": "lb", "pounds": "lb", "lb": "lb", "lbs": "lb",
    "gram": "g", "grams": "g", "g": "g",
    "kilogram": "kg", "kilograms": "kg", "kg": "kg",
    "milliliter": "ml", "milliliters": "ml", "millilitre": "ml", "millilitres": "ml", "ml": "ml",
    "liter": "l", "liters": "l", "litre": "l", "litres": "l", "l": "l",
    "clove": "clove", "cloves": "clove",
    "can": "can", "cans": "can",
    "pinch": "pinch", "pinches": "pinch",
}
# Old cookbook shorthand where capitalization is the whole meaning: T = tablespoon, t = teaspoon
CASE_SENSITIVE_UNITS = {"T": "tbsp", "t": "tsp"}

NUMBER = r"\d+\s+\d+/\d+|\d+/\d+|\d+(?:\.\d+)?"  # "1 1/2" | "1/2" | "2" | "0.5"
QUANTITY_RE = re.compile(rf"^(?P<qty>{NUMBER})(?:\s*(?:-|–|to)\s*(?:{NUMBER}))?\s*")


def _to_number(text):
    """'1 1/2' -> 1.5"""
    return round(float(sum(Fraction(part) for part in text.split())), 3)


def _take_unit(text):
    words = text.split()
    for size in (2, 1):  # try two-word units ("fl oz") before one-word ones ("oz")
        if len(words) < size:
            continue
        candidate = " ".join(words[:size]).rstrip(".")
        unit = CASE_SENSITIVE_UNITS.get(candidate) or UNIT_ALIASES.get(candidate.lower())
        if unit:
            return unit, " ".join(words[size:])
    return "", text


def parse_ingredient(line):
    """'2-3 cloves garlic, minced' -> {quantity: 2, unit: 'clove', ingredient: 'garlic', note: 'minced'}"""
    text = clean_text(line)
    for symbol, replacement in UNICODE_FRACTIONS.items():
        text = text.replace(symbol, replacement)
    text = " ".join(text.split())

    quantity, notes = None, []
    match = QUANTITY_RE.match(text)
    if match:
        quantity = _to_number(match.group("qty"))  # for a range like 2-3, keep the low end
        text = text[match.end():]

    # A leading size: "1 (14.5 oz) can tomatoes"
    if text.startswith("("):
        close = text.find(")")
        if close != -1:
            notes.append(text[1:close].strip())
            text = text[close + 1:].strip()

    unit = ""
    if quantity is not None:
        unit, text = _take_unit(text)
    text = re.sub(r"^of\s+", "", text, flags=re.IGNORECASE)  # "1 cup of stock"

    # Asides in parentheses become notes: "butter (softened)"
    notes.extend(aside.strip() for aside in re.findall(r"\(([^)]*)\)", text))
    text = re.sub(r"\s*\([^)]*\)", "", text)

    name, _, after_comma = text.partition(",")
    if after_comma.strip():
        notes.append(after_comma.strip())
    name = name.strip()
    if name.lower().endswith(" to taste"):
        name = name[: -len(" to taste")].strip()
        notes.append("to taste")
    if not name:
        name = clean_text(line)  # couldn't make sense of it: keep the original words

    return {
        "quantity": quantity,
        "unit": unit,
        "ingredient": name.lower()[:100],
        "note": ", ".join(n for n in notes if n)[:100],
    }


# ---------- Times, servings, course ----------

DURATION_RE = re.compile(r"^P(?:(?P<d>\d+)D)?(?:T(?:(?P<h>\d+)H)?(?:(?P<m>\d+)M)?(?:[\d.]+S)?)?$")


def parse_duration(value):
    """ISO 8601: 'PT1H30M' -> 90 minutes. Anything unreadable -> 0."""
    match = DURATION_RE.match(str(value or "").strip().upper())
    if not match:
        return 0
    days, hours, minutes = (int(match.group(k) or 0) for k in ("d", "h", "m"))
    return days * 1440 + hours * 60 + minutes


def parse_servings(value):
    """'4 servings' -> 4; ['6', '6 servings'] -> 6; 'Makes about 24 cookies' -> 24. Default 4."""
    for item in value if isinstance(value, list) else [value]:
        found = re.search(r"\d+", str(item or ""))
        if found:
            return max(1, min(int(found.group()), 999))
    return 4


STEP_TIMER_RE = re.compile(
    r"(\d+)(?:\s*(?:-|–|to)\s*(\d+))?\s*(hours?|hrs?|minutes?|mins?)\b", re.IGNORECASE
)


def step_timer_seconds(text):
    """'Simmer for 10-12 minutes' -> 720 (the longer end, so it's done). No time mentioned -> None."""
    match = STEP_TIMER_RE.search(text)
    if not match:
        return None
    amount = int(match.group(2) or match.group(1))
    return amount * (3600 if match.group(3).lower().startswith(("hour", "hr")) else 60)


COURSE_KEYWORDS = [
    ("breakfast", ("breakfast", "brunch")),
    ("dessert", ("dessert", "cookie", "cake", "pie", "baking", "sweet")),
    ("appetizer", ("appetizer", "starter", "snack", "dip")),
    ("side", ("side dish", "side")),
    ("drink", ("drink", "beverage", "cocktail", "smoothie")),
]


def guess_course(category):
    text = " ".join(category) if isinstance(category, list) else str(category or "")
    text = text.lower()
    for course, words in COURSE_KEYWORDS:
        if any(word in text for word in words):
            return course
    return "main"  # "Dinner", "Entree", "Main Course" and anything unknown


# ---------- Instructions ----------

def parse_instructions(value):
    """Flatten every shape sites use: a string, a list, HowToStep objects, HowToSection groups."""
    steps = []

    def walk(node):
        # if isinstance(node, str):
        #     steps.extend(clean_text(part) for part in node.split("\n") if clean_text(part))
            
        if isinstance(node, str):
            node = BLOCK_BREAK_RE.sub("\n", node)
            steps.extend(clean_text(part) for part in node.split("\n") if clean_text(part))
        elif isinstance(node, list):
            for item in node:
                walk(item)
        elif isinstance(node, dict):
            if "itemListElement" in node:  # a HowToSection: "For the sauce" + its steps
                walk(node["itemListElement"])
            elif node.get("text"):
                walk(node["text"])
            elif node.get("name"):
                walk(node["name"])
                
        

    walk(value)
    return steps


# ---------- Finding the recipe in a page ----------

class _JsonLdCollector(HTMLParser):
    """Collects the contents of every <script type="application/ld+json"> in a page."""

    def __init__(self):
        super().__init__()
        self.blocks = []
        self._inside = False

    def handle_starttag(self, tag, attrs):
        if tag == "script" and (dict(attrs).get("type") or "").lower() == "application/ld+json":
            self._inside = True
            self.blocks.append("")

    def handle_endtag(self, tag):
        if tag == "script":
            self._inside = False

    def handle_data(self, data):
        if self._inside:
            self.blocks[-1] += data


def _find_recipe(node):
    """Recipes hide in lists, '@graph' arrays and wrappers; search them all."""
    if isinstance(node, list):
        for item in node:
            found = _find_recipe(item)
            if found:
                return found
    elif isinstance(node, dict):
        types = node.get("@type", [])
        if "Recipe" in (types if isinstance(types, list) else [types]):
            return node
        for value in node.values():
            if isinstance(value, (dict, list)):
                found = _find_recipe(value)
                if found:
                    return found
    return None


def extract_recipe(page_html):
    """The schema.org Recipe object in a page, or None."""
    collector = _JsonLdCollector()
    collector.feed(page_html)
    for block in collector.blocks:
        try:
            data = json.loads(block)
        except json.JSONDecodeError:
            continue  # some sites ship broken JSON-LD; skip that block, keep looking
        recipe = _find_recipe(data)
        if recipe:
            return recipe
    return None


def to_draft(node, source_url=""):
    """A schema.org Recipe -> the shape RecipeWriteSerializer accepts (plus image and source)."""
    prep = parse_duration(node.get("prepTime"))
    cook = parse_duration(node.get("cookTime"))
    if not prep and not cook:
        cook = parse_duration(node.get("totalTime"))  # some sites only give a total

    steps = parse_instructions(node.get("recipeInstructions"))
    return {
        "title": clean_text(node.get("name"))[:200] or "Imported recipe",
        "description": clean_text(node.get("description")),
        "course": guess_course(node.get("recipeCategory")),
        "cuisine": clean_text(_first(node.get("recipeCuisine")))[:50],
        "prep_minutes": prep,
        "cook_minutes": cook,
        "servings": parse_servings(node.get("recipeYield")),
        "tags": [],
        "ingredients": [
            parse_ingredient(line) for line in node.get("recipeIngredient") or [] if clean_text(line)
        ],
        "steps": [{"text": text, "timer_seconds": step_timer_seconds(text)} for text in steps],
        "image_url": _first_image(node.get("image")),
        "source_url": source_url,
    }