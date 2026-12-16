import pytest
from django.core.management import call_command
from rest_framework.test import APIClient

from recipes.models import Ingredient
from shopping.models import CheckedItem, ShoppingListEntry

URL = "/api/shopping-list/"


@pytest.fixture
def seeded(db):
    call_command("seed_recipes", verbosity=0)


@pytest.fixture
def cook(db, django_user_model):
    return django_user_model.objects.create_user("cook", password="unused")


@pytest.fixture
def other_cook(db, django_user_model):
    return django_user_model.objects.create_user("other", password="unused")


def as_user(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def add(client, slug, servings=None):
    body = {"slug": slug} if servings is None else {"slug": slug, "servings": servings}
    return client.post(f"{URL}recipes/", body, format="json")


def check(client, ingredient_id, checked=True):
    return client.post(f"{URL}check/", {"ingredient_id": ingredient_id, "checked": checked}, format="json")


def ingredient_id(name):
    return Ingredient.objects.get(name=name).id


def test_list_requires_login(db):
    assert APIClient().get(URL).status_code == 401


def test_add_recipe_uses_its_own_servings_by_default(seeded, cook):
    res = add(as_user(cook), "shakshuka")
    assert res.status_code == 201
    entry = res.json()["recipes"][0]
    assert entry["servings"] == 4
    assert entry["base_servings"] == 4
    assert len(entry["lines"]) == 10
    assert {line["ingredient"] for line in entry["lines"] if line["is_staple"]} == {"olive oil", "salt"}


def test_adding_again_updates_servings_instead_of_duplicating(seeded, cook):
    client = as_user(cook)
    add(client, "shakshuka", 8)
    res = add(client, "shakshuka", 2)
    assert [r["servings"] for r in res.json()["recipes"]] == [2]


def test_add_validates_servings_and_recipe(seeded, cook):
    client = as_user(cook)
    assert add(client, "shakshuka", 0).status_code == 400
    assert add(client, "no-such-recipe").status_code == 404


def test_check_and_uncheck_items(seeded, cook):
    client = as_user(cook)
    add(client, "shakshuka")
    eggs = ingredient_id("eggs")
    check(client, eggs)
    assert client.get(URL).json()["checked"] == [eggs]
    check(client, eggs, checked=False)
    assert client.get(URL).json()["checked"] == []


def test_check_rejects_unknown_ingredient(seeded, cook):
    assert check(as_user(cook), 999_999).status_code == 400


def test_removing_a_recipe_drops_checks_only_it_needed(seeded, cook):
    client = as_user(cook)
    add(client, "shakshuka")
    add(client, "chocolate-chip-cookies")
    eggs, cumin = ingredient_id("eggs"), ingredient_id("ground cumin")
    check(client, eggs)
    check(client, cumin)
    res = client.delete(f"{URL}recipes/shakshuka/")
    assert res.json()["checked"] == [eggs]  # the cookies still need eggs; nothing needs cumin now


def test_adding_a_recipe_unchecks_its_ingredients(seeded, cook):
    client = as_user(cook)
    add(client, "shakshuka")
    eggs = ingredient_id("eggs")
    check(client, eggs)
    res = add(client, "chocolate-chip-cookies")
    assert eggs not in res.json()["checked"]  # more eggs needed now, so the old check doesn't hold


def test_lists_are_private(seeded, cook, other_cook):
    add(as_user(cook), "shakshuka")
    assert as_user(other_cook).get(URL).json() == {"recipes": [], "checked": []}


def test_clear_list(seeded, cook):
    client = as_user(cook)
    add(client, "shakshuka")
    check(client, ingredient_id("eggs"))
    assert client.delete(URL).status_code == 204
    assert client.get(URL).json() == {"recipes": [], "checked": []}
    assert not ShoppingListEntry.objects.exists()
    assert not CheckedItem.objects.exists()


def test_list_query_count(seeded, cook, django_assert_max_num_queries):
    client = as_user(cook)
    add(client, "shakshuka")
    add(client, "chocolate-chip-cookies")
    # entries + their ingredient lines + checked = 3, however many recipes are on the list
    with django_assert_max_num_queries(3):
        client.get(URL)
