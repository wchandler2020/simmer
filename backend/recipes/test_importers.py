import pytest

from recipes.importers import (
    extract_recipe,
    parse_duration,
    parse_ingredient,
    parse_instructions,
    parse_servings,
    step_timer_seconds,
    to_draft,
)


@pytest.mark.parametrize(
    "line, expected",
    [
        ("2 cups all-purpose flour", (2, "cup", "all-purpose flour", "")),
        ("1 1/2 tsp salt", (1.5, "tsp", "salt", "")),
        ("1½ cups sugar", (1.5, "cup", "sugar", "")),
        ("½ cup milk", (0.5, "cup", "milk", "")),
        ("3 tablespoons butter, melted", (3, "tbsp", "butter", "melted")),
        ("1 (14.5 oz) can diced tomatoes", (1, "can", "diced tomatoes", "14.5 oz")),
        ("2-3 cloves garlic, minced", (2, "clove", "garlic", "minced")),
        ("4 large eggs", (4, "", "large eggs", "")),
        ("1 cup of chicken stock", (1, "cup", "chicken stock", "")),
        ("Salt and pepper, to taste", (None, "", "salt and pepper", "to taste")),
        ("Fresh parsley to taste", (None, "", "fresh parsley", "to taste")),
        ("1 T olive oil", (1, "tbsp", "olive oil", "")),
        ("8 oz cream cheese (softened)", (8, "oz", "cream cheese", "softened")),
    ],
)
def test_parse_ingredient(line, expected):
    quantity, unit, name, note = expected
    assert parse_ingredient(line) == {"quantity": quantity, "unit": unit, "ingredient": name, "note": note}


@pytest.mark.parametrize(
    "value, minutes",
    [("PT1H30M", 90), ("PT45M", 45), ("P0DT0H20M", 20), (None, 0), ("about an hour", 0)],
)
def test_parse_duration(value, minutes):
    assert parse_duration(value) == minutes


@pytest.mark.parametrize(
    "value, servings",
    [("4 servings", 4), (["6", "6 servings"], 6), (12, 12), ("Makes about 24 cookies", 24), (None, 4)],
)
def test_parse_servings(value, servings):
    assert parse_servings(value) == servings


@pytest.mark.parametrize(
    "text, seconds",
    [
        ("Bake for 25 minutes.", 1500),
        ("Simmer 10-12 minutes, stirring.", 720),
        ("Roast for 1 hour.", 3600),
        ("Preheat the oven to 350°F.", None),
    ],
)
def test_step_timer_seconds(text, seconds):
    assert step_timer_seconds(text) == seconds


def test_instructions_as_one_string():
    assert parse_instructions("Mix it.\nBake it.") == ["Mix it.", "Bake it."]


def test_instructions_as_howto_steps():
    steps = [{"@type": "HowToStep", "text": "<p>Mix it.</p>"}, {"@type": "HowToStep", "text": "Bake it."}]
    assert parse_instructions(steps) == ["Mix it.", "Bake it."]


def test_instructions_in_sections_are_flattened():
    sections = [
        {"@type": "HowToSection", "name": "Sauce", "itemListElement": [{"text": "Make sauce."}]},
        {"@type": "HowToSection", "name": "Pasta", "itemListElement": [{"text": "Boil pasta."}]},
    ]
    assert parse_instructions(sections) == ["Make sauce.", "Boil pasta."]


# A realistic page: WordPress recipe plugins put the Recipe inside an "@graph" with other objects
SAMPLE_PAGE = """
<html><head>
<script type="application/ld+json">{"@context": "https://schema.org", "@type": "WebSite", "name": "Some Blog"}</script>
<script type="application/ld+json">
{"@context": "https://schema.org", "@graph": [
  {"@type": "Organization", "name": "Some Blog"},
  {"@type": ["Recipe"],
   "name": "Weeknight Chili &amp; Cornbread",
   "description": "<p>Cozy and quick.</p>",
   "image": [{"@type": "ImageObject", "url": "https://example.com/chili.jpg"}],
   "recipeYield": ["6", "6 servings"],
   "prepTime": "PT15M",
   "cookTime": "PT1H",
   "recipeCategory": "Dinner",
   "recipeCuisine": ["American"],
   "recipeIngredient": ["1 lb ground beef", "1 (15 oz) can kidney beans, drained", "Salt, to taste"],
   "recipeInstructions": [
     {"@type": "HowToSection", "name": "Chili", "itemListElement": [
       {"@type": "HowToStep", "text": "Brown the beef."},
       {"@type": "HowToStep", "text": "Add the beans and simmer for 30 minutes."}
     ]}
   ]}
]}
</script>
</head><body>...</body></html>
"""


def test_full_page_becomes_a_draft():
    draft = to_draft(extract_recipe(SAMPLE_PAGE), source_url="https://example.com/chili")
    assert draft["title"] == "Weeknight Chili & Cornbread"
    assert draft["description"] == "Cozy and quick."
    assert draft["course"] == "main"
    assert draft["cuisine"] == "American"
    assert (draft["prep_minutes"], draft["cook_minutes"], draft["servings"]) == (15, 60, 6)
    assert draft["image_url"] == "https://example.com/chili.jpg"
    assert draft["source_url"] == "https://example.com/chili"
    assert draft["ingredients"][1] == {
        "quantity": 1, "unit": "can", "ingredient": "kidney beans", "note": "15 oz, drained",
    }
    assert [s["text"] for s in draft["steps"]] == ["Brown the beef.", "Add the beans and simmer for 30 minutes."]
    assert draft["steps"][1]["timer_seconds"] == 1800  # cook mode gets a timer for free


def test_broken_jsonld_blocks_are_skipped():
    page = '<script type="application/ld+json">{broken</script>' + SAMPLE_PAGE
    assert extract_recipe(page)["name"] == "Weeknight Chili &amp; Cornbread"


def test_page_without_a_recipe():
    assert extract_recipe("<html><body>Just a blog post.</body></html>") is None


def test_total_time_used_when_prep_and_cook_are_missing():
    draft = to_draft({"@type": "Recipe", "name": "Quick", "totalTime": "PT20M"})
    assert (draft["prep_minutes"], draft["cook_minutes"]) == (0, 20)
    
def test_paragraphs_inside_a_step_become_separate_steps():
    # Seen on a real site: one HowToStep holding two <p> paragraphs
    steps = [{"@type": "HowToStep", "text": "<p>Marinate the chicken.</p><p>Heat the oil to 350°F.</p>"}]
    assert parse_instructions(steps) == ["Marinate the chicken.", "Heat the oil to 350°F."]