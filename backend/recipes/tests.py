import pytest
from django.core.management import call_command
from rest_framework.test import APIClient

from recipes.models import Ingredient


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def seeded(db):
    # Reuse the seed command: tests run against the same 4 realistic recipes
    call_command("seed_recipes", verbosity=0)


def test_health(client, db):
    res = client.get("/api/health/")
    assert res.status_code == 200
    assert res.json() == {"status": "ok", "database": "ok"}


def test_list_is_paginated_cards(client, seeded):
    res = client.get("/api/recipes/")
    assert res.status_code == 200
    body = res.json()
    assert body["count"] == 4
    card = body["results"][0]
    assert "ingredients" not in card  # list stays lightweight
    assert all(isinstance(t, str) for t in card["tags"])  # tag names, not IDs


def test_detail_by_slug_keeps_order_and_edge_cases(client, seeded):
    res = client.get("/api/recipes/shakshuka/")
    assert res.status_code == 200
    lines = res.json()["ingredients"]

    assert [line["order"] for line in lines] == list(range(1, 11))

    eggs = next(line for line in lines if line["ingredient"] == "eggs")
    assert eggs["unit"] == ""
    assert eggs["display"] == "6 eggs"

    salt = next(line for line in lines if line["ingredient"] == "salt")
    assert salt["quantity"] is None
    assert salt["display"] == "salt, to taste"


def test_quantity_is_a_number(client, seeded):
    res = client.get("/api/recipes/lemon-garlic-roast-chicken/")
    first = res.json()["ingredients"][0]
    assert first["quantity"] == 2.5  # a number React can multiply, not "2.500"


def test_unknown_slug_is_404(client, db):
    assert client.get("/api/recipes/does-not-exist/").status_code == 404


def test_api_is_read_only(client, seeded):
    res = client.post("/api/recipes/", {"title": "Hack"}, format="json")
    assert res.status_code == 405  # Method Not Allowed


def test_list_avoids_n_plus_one(client, seeded, django_assert_max_num_queries):
    # count + recipes + tags prefetch = 3, no matter how many recipes exist
    with django_assert_max_num_queries(3):
        client.get("/api/recipes/")


def test_ingredients_are_shared(seeded):
    salt = Ingredient.objects.filter(name="salt")
    assert salt.count() == 1
    assert salt.first().used_in.count() == 4