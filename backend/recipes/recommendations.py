"""Content-based recommendations: recipes that share what they're made of.

Score = 2 per shared ingredient (staples excluded) + 1 per shared tag (+ 1 for the same course).
Every pick comes with a human-readable reason.
"""
from django.db.models import Case, Count, F, OuterRef, Q, Subquery, Value, When
from django.db.models.functions import Coalesce

from .constants import PANTRY_STAPLES
from .models import Recipe, RecipeIngredient, Review, SavedRecipe

RecipeTag = Recipe.tags.through  # the join table Django made for Recipe.tags
POPULAR = (F("avg_rating").desc(nulls_last=True), "-review_count", "-created_at", "-id")


def _ingredient_ids(recipe_ids):
    """Meaningful ingredients of these recipes: everything except staples like salt and oil."""
    return set(
        RecipeIngredient.objects.filter(recipe_id__in=recipe_ids)
        .exclude(ingredient__name__in=PANTRY_STAPLES)
        .values_list("ingredient_id", flat=True)
    )


def _tag_ids(recipe_ids):
    return set(RecipeTag.objects.filter(recipe_id__in=recipe_ids).values_list("tag_id", flat=True))


def _count_matching(queryset, recipe_field):
    """A per-recipe COUNT as a subquery, 0 when nothing matches."""
    return Coalesce(
        Subquery(
            queryset.filter(**{recipe_field: OuterRef("pk")})
            .values(recipe_field).annotate(c=Count("pk")).values("c")
        ),
        0,
    )


def score_by_overlap(candidates, ingredient_ids, tag_ids, course=None):
    shared_ingredients = (
        _count_matching(RecipeIngredient.objects.filter(ingredient_id__in=ingredient_ids), "recipe")
        if ingredient_ids else Value(0)
    )
    shared_tags = (
        _count_matching(RecipeTag.objects.filter(tag_id__in=tag_ids), "recipe_id")
        if tag_ids else Value(0)
    )
    same_course = Case(When(course=course, then=1), default=0) if course else Value(0)
    return candidates.annotate(
        shared_ingredients=shared_ingredients,
        shared_tags=shared_tags,
        score=F("shared_ingredients") * 2 + F("shared_tags") + same_course,
    )


def _ingredient_names_by_recipe(recipe_ids, only_ids):
    names = {}
    rows = (
        RecipeIngredient.objects.filter(recipe_id__in=recipe_ids, ingredient_id__in=only_ids)
        .order_by("order")
        .values_list("recipe_id", "ingredient__name")
    )
    for recipe_id, name in rows:
        names.setdefault(recipe_id, []).append(name)
    return names


def _join(words):
    """['eggs'] -> 'eggs'; ['eggs', 'garlic', 'paprika'] -> 'eggs, garlic and paprika'"""
    return words[0] if len(words) == 1 else f"{', '.join(words[:-1])} and {words[-1]}"


def similar_to(recipe, candidates, limit=4):
    """[(recipe, reason)] for the 'More like this' shelf."""
    ingredient_ids = _ingredient_ids([recipe.pk])
    scored = score_by_overlap(
        candidates.exclude(pk=recipe.pk), ingredient_ids, _tag_ids([recipe.pk]), course=recipe.course
    )
    picks = list(
        scored.filter(Q(shared_ingredients__gt=0) | Q(shared_tags__gt=0))
        .order_by("-score", "-created_at", "-id")[:limit]
    )
    shared = _ingredient_names_by_recipe([p.pk for p in picks], ingredient_ids)
    return [
        (pick, f"Also uses {_join(shared[pick.pk][:3])}" if pick.pk in shared else "Similar style")
        for pick in picks
    ]


def popular(candidates, limit, exclude_ids=()):
    picks = candidates.exclude(pk__in=exclude_ids).order_by(*POPULAR)[:limit]
    return [(pick, "Popular on Simmer" if pick.review_count else "New on Simmer") for pick in picks]


def for_user(user, candidates, limit=8):
    """[(recipe, reason)] for the 'Recommended for you' shelf."""
    if not user.is_authenticated:
        return popular(candidates, limit)

    liked_ids = set(SavedRecipe.objects.filter(user=user).values_list("recipe_id", flat=True))
    liked_ids |= set(Review.objects.filter(user=user, rating__gte=4).values_list("recipe_id", flat=True))
    rated_ids = set(Review.objects.filter(user=user).values_list("recipe_id", flat=True))

    # Not things you've already saved or rated (even low), and not your own recipes
    pool = candidates.exclude(pk__in=liked_ids | rated_ids).exclude(author=user)
    if not liked_ids:
        return popular(pool, limit)  # cold start: nothing to go on yet

    ingredient_ids = _ingredient_ids(liked_ids)
    picks = list(
        score_by_overlap(pool, ingredient_ids, _tag_ids(liked_ids))
        .filter(score__gt=0)
        .order_by("-score", *POPULAR)[:limit]
    )

    # Explain each pick by the liked recipe it shares the most ingredients with
    liked_sets = {}
    for recipe_id, ingredient_id in RecipeIngredient.objects.filter(
        recipe_id__in=liked_ids, ingredient_id__in=ingredient_ids
    ).values_list("recipe_id", "ingredient_id"):
        liked_sets.setdefault(recipe_id, set()).add(ingredient_id)
    pick_sets = {}
    for recipe_id, ingredient_id in RecipeIngredient.objects.filter(
        recipe_id__in=[p.pk for p in picks], ingredient_id__in=ingredient_ids
    ).values_list("recipe_id", "ingredient_id"):
        pick_sets.setdefault(recipe_id, set()).add(ingredient_id)
    titles = dict(Recipe.objects.filter(pk__in=liked_ids).values_list("pk", "title"))

    results = []
    for pick in picks:
        mine = pick_sets.get(pick.pk, set())
        best = max(liked_sets, key=lambda liked: len(liked_sets[liked] & mine), default=None)
        if best is not None and liked_sets[best] & mine:
            results.append((pick, f"Because you liked {titles[best]}"))
        else:
            results.append((pick, "Matches tags you like"))

    # Not enough matches? Top up with popular recipes so the shelf is never short
    if len(results) < limit:
        results += popular(pool, limit - len(results), exclude_ids=[p.pk for p in picks])
    return results