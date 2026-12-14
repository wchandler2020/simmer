import pytest
from django.core.management import call_command
from rest_framework.test import APIClient

from recipes.models import Ingredient

from io import BytesIO

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from recipes.images import validate_image_upload
from recipes.models import Recipe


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


def test_anonymous_users_cannot_write(client, seeded):
    res = client.post("/api/recipes/", {"title": "Hack"}, format="json")
    assert res.status_code == 401  # log in first


def test_api_is_still_read_only_when_logged_in(client, seeded, django_user_model):
    user = django_user_model.objects.create_user("cook", password="unused")
    client.force_authenticate(user=user)
    res = client.post("/api/recipes/", {"title": "Hack"}, format="json")
    assert res.status_code == 405  # logged in, but no create endpoint yet (that's step 4.3)


def test_list_avoids_n_plus_one(client, seeded, django_assert_max_num_queries):
    # count + recipes + tags prefetch = 3, no matter how many recipes exist
    with django_assert_max_num_queries(3):
        client.get("/api/recipes/")


def test_ingredients_are_shared(seeded):
    salt = Ingredient.objects.filter(name="salt")
    assert salt.count() == 1
    assert salt.first().used_in.count() == 4
    

# ---------- Image pipeline ----------

def make_image(size=(3000, 2000), fmt="JPEG", mode="RGB", exif=None):
    """Build an in-memory image upload, like a browser would send."""
    buf = BytesIO()
    img = Image.new(mode, size, "orange")
    kwargs = {"exif": exif} if exif is not None else {}
    img.save(buf, format=fmt, **kwargs)
    return SimpleUploadedFile(f"photo.{fmt.lower()}", buf.getvalue())


def phone_exif(orientation=1):
    exif = Image.Exif()
    exif[0x0110] = "Test Phone"   # Model, standing in for all metadata, GPS included
    exif[0x0112] = orientation    # Orientation
    return exif


def test_upload_is_resized_and_thumbnailed(db):
    r = Recipe.objects.create(title="Big Photo", hero_image=make_image((3000, 2000)))
    assert max(Image.open(r.hero_image.path).size) == 2048
    assert max(Image.open(r.hero_thumbnail.path).size) == 600


def test_all_metadata_is_removed(db):
    upload = make_image(exif=phone_exif())
    assert Image.open(upload).getexif()[0x0110] == "Test Phone"  # sanity: input HAS metadata
    upload.seek(0)

    r = Recipe.objects.create(title="Phone Photo", hero_image=upload)
    assert dict(Image.open(r.hero_image.path).getexif()) == {}
    assert dict(Image.open(r.hero_thumbnail.path).getexif()) == {}


def test_phone_rotation_is_applied(db):
    # Stored landscape, with EXIF saying "rotate 90° when displaying" -> must come out portrait
    upload = make_image((300, 200), exif=phone_exif(orientation=6))
    r = Recipe.objects.create(title="Sideways", hero_image=upload)
    assert Image.open(r.hero_image.path).size == (200, 300)


def test_transparent_png_becomes_jpeg(db):
    r = Recipe.objects.create(title="Clear", hero_image=make_image((400, 400), "PNG", "RGBA"))
    assert r.hero_image.name.endswith(".jpg")
    assert Image.open(r.hero_image.path).mode == "RGB"


def test_validator_accepts_jpeg():
    validate_image_upload(make_image((400, 300)))  # no error


def test_validator_rejects_oversized_file():
    huge = SimpleUploadedFile("huge.jpg", b"x" * (10 * 1024 * 1024 + 1))
    with pytest.raises(ValidationError, match="10 MB"):
        validate_image_upload(huge)


def test_validator_rejects_non_image():
    fake = SimpleUploadedFile("recipe.jpg", b"definitely not a photo")
    with pytest.raises(ValidationError, match="valid image"):
        validate_image_upload(fake)


def test_validator_rejects_gif_even_if_named_jpg():
    gif = make_image((100, 100), "GIF")
    gif.name = "sneaky.jpg"
    with pytest.raises(ValidationError, match="JPEG, PNG, or WebP"):
        validate_image_upload(gif)


def test_model_runs_validator_on_full_clean(db):
    r = Recipe(title="Bad Upload", hero_image=SimpleUploadedFile("x.jpg", b"nope"))
    with pytest.raises(ValidationError):
        r.full_clean()  # what admin and forms call before saving


def test_replacing_photo_deletes_old_files(db):
    r = Recipe.objects.create(title="Swap", hero_image=make_image((800, 600)))
    old_main, old_thumb = r.hero_image.name, r.hero_thumbnail.name
    storage = r.hero_image.storage

    r.hero_image = make_image((600, 800))
    r.save()

    assert not storage.exists(old_main)
    assert not storage.exists(old_thumb)
    assert storage.exists(r.hero_image.name)


def test_deleting_recipe_deletes_files(db):
    r = Recipe.objects.create(title="Gone", hero_image=make_image((800, 600)))
    names, storage = (r.hero_image.name, r.hero_thumbnail.name), r.hero_image.storage

    r.delete()

    assert not any(storage.exists(n) for n in names)