import pytest
from django.core.management import call_command
from rest_framework.test import APIClient

from recipes.models import Recipe

NEW_RECIPE = {
    "title": "Weeknight Fried Rice",
    "servings": 2,
    "ingredients": [{"ingredient": "eggs", "quantity": 2}, {"ingredient": "cooked rice", "quantity": 3, "unit": "cup"}],
    "steps": [{"text": "Fry it."}],
}


@pytest.fixture
def seeded(db):
    call_command("seed_recipes", verbosity=0)


@pytest.fixture
def cook(db, django_user_model):
    return django_user_model.objects.create_user("cook", password="unused")


def as_user(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def slugs(cards):
    return [c["slug"] for c in cards]


def test_similar_ranks_by_shared_ingredients_and_tags(client, seeded):
    cards = client.get("/api/recipes/shakshuka/similar/").json()
    # Cookies (shared eggs + Vegetarian) and chicken (shared garlic + Gluten-Free) score 3 each;
    # guacamole only shares the Gluten-Free tag (1)
    assert set(slugs(cards)[:2]) == {"chocolate-chip-cookies", "lemon-garlic-roast-chicken"}
    assert slugs(cards)[2] == "classic-guacamole"
    assert "shakshuka" not in slugs(cards)  # never recommends itself


def test_similar_explains_itself_without_staples(client, seeded):
    cards = {c["slug"]: c for c in client.get("/api/recipes/shakshuka/similar/").json()}
    assert cards["chocolate-chip-cookies"]["reason"] == "Also uses eggs"
    assert all("salt" not in c["reason"] for c in cards.values())  # everything has salt; it proves nothing


def test_logged_out_for_you_shows_popular(client, seeded):
    cards = client.get("/api/recipes/for-you/").json()
    assert len(cards) == 4
    assert all(c["reason"] in {"Popular on Simmer", "New on Simmer"} for c in cards)


def test_for_you_uses_what_you_saved(seeded, cook):
    client = as_user(cook)
    client.post("/api/recipes/shakshuka/save/")
    cards = client.get("/api/recipes/for-you/").json()
    assert "shakshuka" not in slugs(cards)  # already in your box
    assert cards[0]["reason"] == "Because you liked Shakshuka"


def test_for_you_skips_low_rated_and_your_own(seeded, cook):
    client = as_user(cook)
    client.post("/api/recipes/shakshuka/save/")
    client.put("/api/recipes/classic-guacamole/reviews/", {"rating": 2}, format="json")
    client.post("/api/recipes/", NEW_RECIPE, format="json")
    found = slugs(client.get("/api/recipes/for-you/").json())
    assert "classic-guacamole" not in found  # you didn't like it
    assert "weeknight-fried-rice" not in found  # you wrote it


def test_new_user_gets_popular_picks(seeded, cook):
    cards = as_user(cook).get("/api/recipes/for-you/").json()
    assert len(cards) == 4
    assert all(c["reason"] in {"Popular on Simmer", "New on Simmer"} for c in cards)


def test_shelf_is_topped_up_when_matches_run_out(seeded, cook):
    client = as_user(cook)
    client.post("/api/recipes/classic-guacamole/save/")
    cards = client.get("/api/recipes/for-you/").json()
    assert len(cards) == 3  # every other recipe still appears: matches first, popular after


def test_for_you_is_a_reserved_slug(db):
    assert Recipe.objects.create(title="For You").slug == "for-you-2"


def test_for_you_query_count_is_constant(seeded, cook, django_assert_max_num_queries):
    client = as_user(cook)
    client.post("/api/recipes/shakshuka/save/")
    with django_assert_max_num_queries(15):  # a fixed set of queries, never one per recipe
        client.get("/api/recipes/for-you/")