import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from recipes.fetching import ImportFailed, check_public_url
from recipes.models import Recipe
from recipes.test_importers import SAMPLE_PAGE

URL = "/api/recipes/import/"


@pytest.fixture(autouse=True)
def fresh_throttle():
    cache.clear()  # the import rate limit is counted in the cache; start every test at zero


@pytest.fixture
def cook(db, django_user_model):
    return django_user_model.objects.create_user("cook", password="unused")


def as_user(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


@pytest.fixture
def fake_fetch(monkeypatch):
    """Serve SAMPLE_PAGE instead of touching the internet."""
    monkeypatch.setattr(
        "recipes.views.fetch_page", lambda url: (SAMPLE_PAGE, "https://example.com/chili")
    )


def test_import_requires_login(db):
    assert APIClient().post(URL, {"url": "https://example.com"}, format="json").status_code == 401


def test_import_returns_a_draft_without_saving(cook, fake_fetch):
    res = as_user(cook).post(URL, {"url": "https://example.com/chili"}, format="json")
    assert res.status_code == 200
    assert res.json()["title"] == "Weeknight Chili & Cornbread"
    assert res.json()["source_url"] == "https://example.com/chili"
    assert not Recipe.objects.exists()  # nothing saved until the user reviews it


def test_page_without_recipe_is_422(cook, monkeypatch):
    monkeypatch.setattr("recipes.views.fetch_page", lambda url: ("<html>no recipe</html>", url))
    assert as_user(cook).post(URL, {"url": "https://example.com"}, format="json").status_code == 422


def test_fetch_problems_become_friendly_400s(cook, monkeypatch):
    def blocked(url):
        raise ImportFailed("That website blocks automatic imports.")

    monkeypatch.setattr("recipes.views.fetch_page", blocked)
    res = as_user(cook).post(URL, {"url": "https://example.com"}, format="json")
    assert res.status_code == 400
    assert res.json()["detail"] == "That website blocks automatic imports."


def test_empty_url_is_400(cook):
    assert as_user(cook).post(URL, {"url": ""}, format="json").status_code == 400


@pytest.mark.parametrize(
    "url",
    [
        "ftp://example.com/recipe",  # not http(s)
        "http://localhost:8000/admin/",  # this server
        "http://127.0.0.1/",  # loopback
        "http://db:5432/",  # your Postgres container, by its Docker name
        "http://10.0.0.5/",  # private network
        "http://169.254.169.254/latest/meta-data/",  # cloud metadata service
    ],
)
def test_ssrf_targets_are_refused(url):
    with pytest.raises(ImportFailed):
        check_public_url(url)


def test_public_addresses_are_allowed():
    check_public_url("http://93.184.215.14/")  # a public IP: no error


def test_imports_are_rate_limited(cook, fake_fetch):
    client = as_user(cook)
    statuses = [client.post(URL, {"url": "https://example.com/chili"}, format="json").status_code for _ in range(21)]
    assert statuses[:20] == [200] * 20
    assert statuses[20] == 429  # Too Many Requests


def test_saved_import_keeps_its_source(cook):
    draft = {
        "title": "Imported Toast",
        "servings": 1,
        "source_url": "https://example.com/toast",
        "ingredients": [{"ingredient": "bread", "quantity": 1}],
        "steps": [{"text": "Toast it."}],
    }
    slug = as_user(cook).post("/api/recipes/", draft, format="json").json()["slug"]
    assert as_user(cook).get(f"/api/recipes/{slug}/").json()["source_url"] == "https://example.com/toast"


def test_reserved_slugs_are_skipped(db):
    assert Recipe.objects.create(title="New").slug == "new-2"
    assert Recipe.objects.create(title="Import").slug == "import-2"