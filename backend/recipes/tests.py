import pytest
from django.core.management import call_command
from rest_framework.test import APIClient
from recipes.models import Ingredient, SavedRecipe, Review
from io import BytesIO
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from recipes.images import validate_image_upload
from recipes.models import Recipe
from django.db import IntegrityError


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


# def test_api_is_still_read_only_when_logged_in(client, seeded, django_user_model):
#     user = django_user_model.objects.create_user("cook", password="unused")
#     client.force_authenticate(user=user)
#     res = client.post("/api/recipes/", {"title": "Hack"}, format="json")
#     assert res.status_code == 405  # logged in, but no create endpoint yet (that's step 4.3)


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
    
# ---------- Writing recipes ----------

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


NEW_RECIPE = {
    "title": "Weeknight Fried Rice",
    "course": "main",
    "cuisine": "Chinese",
    "prep_minutes": 10,
    "cook_minutes": 15,
    "servings": 2,
    "tags": ["Weeknight"],
    "ingredients": [
        {"ingredient": "Cooked Rice", "quantity": 3, "unit": "cup", "note": "day-old"},
        {"ingredient": "Eggs", "quantity": 2},
        {"ingredient": "soy sauce", "quantity": None, "note": "to taste"},
    ],
    "steps": [
        {"text": "Scramble the eggs and set aside."},
        {"text": "Fry the rice until crisp.", "timer_seconds": 300},
    ],
}


def create_recipe(user, data=NEW_RECIPE):
    return as_user(user).post("/api/recipes/", data, format="json")


def test_logged_in_user_can_create_recipe(cook):
    res = create_recipe(cook)
    assert res.status_code == 201
    body = res.json()
    assert body["slug"] == "weeknight-fried-rice"
    assert body["author"] == "cook"  # set from the token, not the request
    assert [line["order"] for line in body["ingredients"]] == [1, 2, 3]
    assert body["ingredients"][0]["display"] == "3 cup cooked rice, day-old"
    assert [s["order"] for s in body["steps"]] == [1, 2]
    assert body["tags"] == ["Weeknight"]


def test_new_recipe_reuses_shared_ingredients(seeded, cook):
    create_recipe(cook)
    assert Ingredient.objects.filter(name="eggs").count() == 1  # same row as Shakshuka's eggs


def test_create_requires_ingredients_and_steps(cook):
    res = create_recipe(cook, {**NEW_RECIPE, "ingredients": [], "steps": []})
    assert res.status_code == 400
    assert {"ingredients", "steps"} <= res.json().keys()


def test_create_rejects_unknown_unit(cook):
    bad = {**NEW_RECIPE, "ingredients": [{"ingredient": "rice", "quantity": 1, "unit": "bucket"}]}
    res = create_recipe(cook, bad)
    assert res.status_code == 400
    assert "ingredients" in res.json()


def test_author_can_edit_and_lists_are_replaced(cook):
    create_recipe(cook)
    res = as_user(cook).patch(
        "/api/recipes/weeknight-fried-rice/",
        {"title": "Better Fried Rice", "ingredients": [{"ingredient": "rice", "quantity": 1, "unit": "cup"}]},
        format="json",
    )
    assert res.status_code == 200
    body = res.json()
    assert body["title"] == "Better Fried Rice"
    assert body["slug"] == "weeknight-fried-rice"  # URLs stay stable when the title changes
    assert len(body["ingredients"]) == 1
    assert len(body["steps"]) == 2  # not sent in the PATCH, so left alone


def test_other_user_cannot_edit_or_delete(cook, other_cook):
    create_recipe(cook)
    intruder = as_user(other_cook)
    assert intruder.patch("/api/recipes/weeknight-fried-rice/", {"title": "Mine now"}, format="json").status_code == 403
    assert intruder.delete("/api/recipes/weeknight-fried-rice/").status_code == 403


def test_author_can_delete(cook):
    create_recipe(cook)
    client = as_user(cook)
    assert client.delete("/api/recipes/weeknight-fried-rice/").status_code == 204
    assert client.get("/api/recipes/weeknight-fried-rice/").status_code == 404


def test_nobody_can_edit_seed_recipes(seeded, cook):
    res = as_user(cook).patch("/api/recipes/shakshuka/", {"title": "Hijacked"}, format="json")
    assert res.status_code == 403


def test_author_can_upload_photo(cook):
    create_recipe(cook)
    res = as_user(cook).post(
        "/api/recipes/weeknight-fried-rice/photo/",
        {"hero_image": make_image((1200, 900))},
        format="multipart",
    )
    assert res.status_code == 200
    assert res.json()["hero_thumbnail"]  # processed by the Phase 3 pipeline


def test_photo_upload_rejects_gif(cook):
    create_recipe(cook)
    res = as_user(cook).post(
        "/api/recipes/weeknight-fried-rice/photo/",
        {"hero_image": make_image((100, 100), "GIF")},
        format="multipart",
    )
    assert res.status_code == 400


def test_other_user_cannot_upload_photo(cook, other_cook):
    create_recipe(cook)
    res = as_user(other_cook).post(
        "/api/recipes/weeknight-fried-rice/photo/",
        {"hero_image": make_image((800, 600))},
        format="multipart",
    )
    assert res.status_code == 403


def test_author_can_remove_photo(cook):
    create_recipe(cook)
    client = as_user(cook)
    client.post("/api/recipes/weeknight-fried-rice/photo/", {"hero_image": make_image((800, 600))}, format="multipart")
    res = client.delete("/api/recipes/weeknight-fried-rice/photo/")
    assert res.status_code == 200
    assert res.json()["hero_image"] is None
    

# ---------- Recipe box ----------

def test_save_and_unsave(seeded, cook):
    client = as_user(cook)
    assert client.post("/api/recipes/shakshuka/save/").json() == {"is_saved": True}
    assert client.get("/api/recipes/shakshuka/").json()["is_saved"] is True

    assert client.delete("/api/recipes/shakshuka/save/").json() == {"is_saved": False}
    assert client.get("/api/recipes/shakshuka/").json()["is_saved"] is False


def test_saving_twice_is_harmless(seeded, cook):
    client = as_user(cook)
    client.post("/api/recipes/shakshuka/save/")
    client.post("/api/recipes/shakshuka/save/")
    assert SavedRecipe.objects.filter(user=cook).count() == 1


def test_anyone_logged_in_can_save_recipes_they_didnt_write(seeded, cook):
    # Seed recipes have no author; saving must not require authorship
    assert as_user(cook).post("/api/recipes/classic-guacamole/save/").status_code == 200


def test_anonymous_cannot_save(client, seeded):
    assert client.post("/api/recipes/shakshuka/save/").status_code == 401


def test_recipe_box_shows_only_my_saves(seeded, cook, other_cook):
    as_user(cook).post("/api/recipes/shakshuka/save/")
    as_user(other_cook).post("/api/recipes/classic-guacamole/save/")

    body = as_user(cook).get("/api/recipes/?saved=true").json()
    assert body["count"] == 1
    assert body["results"][0]["slug"] == "shakshuka"
    assert body["results"][0]["is_saved"] is True


def test_anonymous_sees_is_saved_false_and_empty_box(client, seeded):
    cards = client.get("/api/recipes/").json()["results"]
    assert all(card["is_saved"] is False for card in cards)
    assert client.get("/api/recipes/?saved=true").json()["count"] == 0


def test_database_blocks_duplicate_saves(seeded, cook):
    recipe = Recipe.objects.get(slug="shakshuka")
    SavedRecipe.objects.create(user=cook, recipe=recipe)
    with pytest.raises(IntegrityError):
        SavedRecipe.objects.create(user=cook, recipe=recipe)


def test_logged_in_list_still_avoids_n_plus_one(seeded, cook, django_assert_max_num_queries):
    client = as_user(cook)
    with django_assert_max_num_queries(3):
        client.get("/api/recipes/")
        
# ---------- Reviews ----------

def review(user, slug="shakshuka", rating=5, comment=""):
    return as_user(user).put(
        f"/api/recipes/{slug}/reviews/", {"rating": rating, "comment": comment}, format="json"
    )


def test_user_can_review_a_recipe(seeded, cook):
    res = review(cook, rating=5, comment="Perfect brunch.")
    assert res.status_code == 201
    assert res.json()["user"] == "cook"
    detail = as_user(cook).get("/api/recipes/shakshuka/").json()
    assert detail["avg_rating"] == 5.0
    assert detail["review_count"] == 1


def test_second_review_updates_instead_of_duplicating(seeded, cook):
    review(cook, rating=5)
    res = review(cook, rating=3)
    assert res.status_code == 200  # updated, not created
    assert Review.objects.filter(user=cook).count() == 1
    assert as_user(cook).get("/api/recipes/shakshuka/").json()["avg_rating"] == 3.0


def test_average_across_users_and_unreviewed_recipes(seeded, cook, other_cook):
    review(cook, rating=5)
    review(other_cook, rating=2)
    cards = {c["slug"]: c for c in APIClient().get("/api/recipes/").json()["results"]}
    assert cards["shakshuka"]["avg_rating"] == 3.5
    assert cards["shakshuka"]["review_count"] == 2
    assert cards["classic-guacamole"]["avg_rating"] is None
    assert cards["classic-guacamole"]["review_count"] == 0


def test_rating_must_be_between_1_and_5(seeded, cook):
    assert review(cook, rating=0).status_code == 400
    assert review(cook, rating=6).status_code == 400


def test_cannot_review_own_recipe(cook):
    create_recipe(cook)
    assert review(cook, slug="weeknight-fried-rice").status_code == 403


def test_anyone_can_read_reviews_but_only_users_can_write(client, seeded, cook):
    review(cook, comment="Loved it")
    res = client.get("/api/recipes/shakshuka/reviews/")
    assert res.status_code == 200
    assert res.json()["results"][0]["comment"] == "Loved it"
    assert res.json()["mine"] is None
    assert client.put("/api/recipes/shakshuka/reviews/", {"rating": 4}, format="json").status_code == 401


def test_user_can_delete_their_review(seeded, cook):
    review(cook)
    assert as_user(cook).delete("/api/recipes/shakshuka/reviews/").status_code == 204
    detail = as_user(cook).get("/api/recipes/shakshuka/").json()
    assert detail["review_count"] == 0
    assert detail["avg_rating"] is None


def test_review_list_marks_mine(seeded, cook, other_cook):
    review(cook, rating=4)
    review(other_cook, rating=2)
    body = as_user(cook).get("/api/recipes/shakshuka/reviews/").json()
    assert body["mine"]["rating"] == 4
    assert [r["is_mine"] for r in body["results"]].count(True) == 1


def test_database_rejects_out_of_range_rating(seeded, cook):
    recipe = Recipe.objects.get(slug="shakshuka")
    with pytest.raises(IntegrityError):
        Review.objects.create(user=cook, recipe=recipe, rating=9)  # skips validators; the CheckConstraint still stops it


def test_list_with_ratings_avoids_n_plus_one(seeded, cook, other_cook, django_assert_max_num_queries):
    for slug in ("shakshuka", "classic-guacamole", "chocolate-chip-cookies"):
        review(cook, slug=slug, rating=4)
        review(other_cook, slug=slug, rating=5)
    with django_assert_max_num_queries(3):
        as_user(cook).get("/api/recipes/")
        
# ---------- Search ----------

def search(query, client=None):
    client = client or APIClient()
    return [r["slug"] for r in client.get("/api/recipes/", {"q": query}).json()["results"]]


def test_search_finds_title(seeded):
    assert search("shakshuka")[0] == "shakshuka"


def test_search_finds_ingredients(seeded):
    assert search("avocado") == ["classic-guacamole"]  # "ripe avocados" stems to "avocado"


def test_search_understands_word_forms(seeded):
    assert "lemon-garlic-roast-chicken" in search("roasting")  # roasting -> roast


def test_title_matches_rank_above_ingredient_matches(seeded):
    # Garlic is in the chicken's TITLE but only in Shakshuka's INGREDIENTS
    assert search("garlic") == ["lemon-garlic-roast-chicken", "shakshuka"]


def test_search_supports_exclusion(seeded):
    assert search("garlic -lemon") == ["shakshuka"]


def test_search_with_no_matches(seeded):
    assert search("lasagna") == []


def test_new_recipe_is_searchable(cook):
    create_recipe(cook)
    assert search("soy") == ["weeknight-fried-rice"]  # indexed after its ingredients were saved


def test_edited_recipe_is_reindexed(cook):
    create_recipe(cook)
    as_user(cook).patch("/api/recipes/weeknight-fried-rice/", {"title": "Kimchi Fried Rice"}, format="json")
    assert search("kimchi") == ["weeknight-fried-rice"]


def test_search_avoids_n_plus_one(seeded, django_assert_max_num_queries):
    with django_assert_max_num_queries(3):
        APIClient().get("/api/recipes/", {"q": "garlic"})
        

# ---------- Filters ----------

def find(**params):
    return {r["slug"] for r in APIClient().get("/api/recipes/", params).json()["results"]}


def test_filter_by_max_time(seeded):
    # Totals: chicken 60, shakshuka 35, guacamole 10, cookies 26
    assert find(max_time=30) == {"classic-guacamole", "chocolate-chip-cookies"}


def test_filter_by_course(seeded):
    assert find(course="breakfast") == {"shakshuka"}


def test_filter_by_cuisine_ignores_case(seeded):
    assert find(cuisine="american") == {"lemon-garlic-roast-chicken", "chocolate-chip-cookies"}


def test_multiple_tags_must_all_match(seeded):
    assert find(tag="vegetarian") == {"shakshuka", "chocolate-chip-cookies"}
    assert find(tag=["vegetarian", "gluten-free"]) == {"shakshuka"}


def test_filters_combine_with_search(seeded):
    assert find(q="garlic", tag="vegetarian") == {"shakshuka"}


def test_bad_filter_values_are_400(client, seeded):
    assert client.get("/api/recipes/", {"max_time": "abc"}).status_code == 400
    assert client.get("/api/recipes/", {"course": "brunch"}).status_code == 400


def test_filters_dont_affect_detail_urls(client, seeded):
    assert client.get("/api/recipes/shakshuka/", {"tag": "dessert"}).status_code == 200


def test_filter_options(client, seeded):
    body = client.get("/api/filters/").json()
    assert len(body["courses"]) == 6
    assert body["cuisines"] == ["American", "Mexican", "Middle Eastern"]
    assert {"slug": "vegetarian", "name": "Vegetarian"} in body["tags"]


def test_filtered_list_avoids_n_plus_one(seeded, django_assert_max_num_queries):
    with django_assert_max_num_queries(3):
        APIClient().get("/api/recipes/", {"tag": "vegetarian", "max_time": "60"})
        
# ---------- Pantry search ----------

def pantry(have, **params):
    return APIClient().get("/api/recipes/", {"have": have, **params}).json()["results"]


def test_pantry_ranks_by_ingredients_used(seeded):
    # Chicken uses chicken, lemon AND garlic (3); Shakshuka only uses garlic (1)
    results = pantry("chicken, lemon, garlic")
    assert [r["slug"] for r in results] == ["lemon-garlic-roast-chicken", "shakshuka"]


def test_pantry_reports_have_total_and_missing(seeded):
    chicken = pantry("chicken,lemon,garlic")[0]["pantry"]
    # 7 lines minus 3 staples (olive oil, salt, black pepper) = 4 that count
    assert chicken["have"] == 3
    assert chicken["total"] == 4
    assert chicken["missing"] == ["dried oregano"]
    assert set(chicken["assumed"]) == {"olive oil", "salt", "black pepper"}


def test_pantry_matches_word_starts_and_plurals(seeded):
    assert {r["slug"] for r in pantry("egg")} == {"shakshuka", "chocolate-chip-cookies"}  # egg -> eggs
    assert {r["slug"] for r in pantry("onion")} == {"shakshuka", "classic-guacamole"}  # yellow + red onion


def test_pantry_ties_go_to_fewer_missing(seeded):
    # Staples off so the counts are raw: both use eggs (1); cookies need 8 more, Shakshuka 9 more
    assert [r["slug"] for r in pantry("eggs", staples="false")] == ["chocolate-chip-cookies", "shakshuka"]


def test_pantry_with_no_matches(seeded):
    assert pantry("caviar") == []


def test_pantry_combines_with_filters(seeded):
    assert [r["slug"] for r in pantry("eggs", course="breakfast")] == ["shakshuka"]


def test_pantry_rejects_too_many_ingredients(client, seeded):
    too_many = ",".join(f"item{i}" for i in range(11))
    assert client.get("/api/recipes/", {"have": too_many}).status_code == 400


def test_normal_list_has_no_pantry_info(client, seeded):
    assert all(r["pantry"] is None for r in client.get("/api/recipes/").json()["results"])


def test_pantry_search_query_count(seeded, django_assert_max_num_queries):
    # ingredient match + count + page + tags + ingredient lines = 5, however many recipes match
    with django_assert_max_num_queries(6):
        APIClient().get("/api/recipes/", {"have": "eggs,garlic,onion"})
        
def test_staples_false_counts_everything(seeded):
    chicken = pantry("chicken,lemon,garlic", staples="false")[0]["pantry"]
    assert chicken["total"] == 7
    assert "salt" in chicken["missing"]
    assert chicken["assumed"] == []


def test_staples_alone_never_match(seeded):
    assert pantry("salt") == []  # assumed anyway, so it can't be what makes a recipe match
    assert len(pantry("salt", staples="false")) == 4  # but it's searchable when staples are off


def test_red_bell_pepper_is_not_a_staple(seeded):
    shakshuka = next(r for r in pantry("eggs") if r["slug"] == "shakshuka")["pantry"]
    assert "red bell pepper" in shakshuka["missing"]  # exact-name staples: "pepper" didn't swallow it
    assert "olive oil" in shakshuka["assumed"]


