import re
from django.db.models import Avg, BooleanField, Count, Exists, OuterRef, Prefetch, Value, Q, Subquery
from django.db.models.functions import Coalesce
from rest_framework import permissions, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from .models import Recipe, RecipeIngredient, SavedRecipe, Review, Tag, Ingredient
from .permissions import IsAuthorOrReadOnly
from django.contrib.postgres.search import SearchQuery, SearchRank
from django.db.models import F
from .serializers import (
    RecipeDetailSerializer,
    RecipeListSerializer,
    RecipePhotoSerializer,
    RecipeWriteSerializer,
    ReviewSerializer
)
from rest_framework.exceptions import ValidationError
from rest_framework.views import APIView
from rest_framework.throttling import ScopedRateThrottle

from .fetching import ImportFailed, fetch_page
from .importers import extract_recipe, to_draft
from . import recommendations

PANTRY_STAPLES = [
        "salt", "kosher salt", "sea salt",
        "black pepper", "pepper",
        "olive oil", "vegetable oil", "canola oil", "oil",
        "water",
    ]

class RecipeViewSet(viewsets.ModelViewSet):
    pantry_ids = None  # set by get_queryset when ?have
    pantry_staple_ids = set()
    lookup_field = "slug"
    permission_classes = [permissions.IsAuthenticatedOrReadOnly, IsAuthorOrReadOnly]
    # Things nearly every kitchen has. Exact names only: "pepper" must not swallow "red bell pepper".
    throttle_scope = None  # only the import action sets this (to "recipe_import")
    
    def get_queryset(self):
        qs = Recipe.objects.prefetch_related("tags").annotate(
            avg_rating=Avg("reviews__rating"),
            review_count=Count("reviews", distinct=True),
        )
        ordering = ["-created_at", "-id"]
        params = self.request.query_params

        # Search and filters apply to the LIST only; a detail URL should never 404 because of a stray ?tag=
        if self.action == "list":
            q = params.get("q", "").strip()
            if q:
                query = SearchQuery(q, search_type="websearch", config="english")
                qs = qs.filter(search_vector=query).annotate(rank=SearchRank(F("search_vector"), query))
                ordering = ["-rank", *ordering]  # best match first; newest breaks ties

            max_time = params.get("max_time")
            if max_time:
                if not max_time.isdigit():
                    raise ValidationError({"max_time": "Use a whole number of minutes, like 30."})
                qs = qs.annotate(total_time=F("prep_minutes") + F("cook_minutes")).filter(
                    total_time__lte=int(max_time)
                )

            course = params.get("course")
            if course:
                if course not in Recipe.Course.values:
                    raise ValidationError({"course": f"Choose one of: {', '.join(Recipe.Course.values)}."})
                qs = qs.filter(course=course)

            cuisine = params.get("cuisine")
            if cuisine:
                qs = qs.filter(cuisine__iexact=cuisine)

            for tag in params.getlist("tag"):  # each tag narrows further: vegetarian AND gluten-free
                qs = qs.filter(tags__slug=tag)
                
            have = [t.strip().lower() for t in params.get("have", "").split(",") if t.strip()]
            if have:
                if len(have) > 10:
                    raise ValidationError({"have": "List up to 10 ingredients."})

                # Which shared Ingredient rows match what's in your kitchen? (\m = start of a word)
                matched = Q()
                for term in have:
                    matched |= Q(name__iregex=rf"\m{re.escape(term)}")
                self.pantry_ids = set(Ingredient.objects.filter(matched).values_list("id", flat=True))

                # Staples are assumed on hand: left out of have/total, never "missing"
                if params.get("staples", "true").lower() != "false":
                    self.pantry_staple_ids = set(
                        Ingredient.objects.filter(name__in=PANTRY_STAPLES).values_list("id", flat=True)
                    )

                if not self.pantry_ids:
                    qs = qs.none()
                else:
                    lines = RecipeIngredient.objects.filter(recipe=OuterRef("pk"))
                    if self.pantry_staple_ids:
                        lines = lines.exclude(ingredient_id__in=self.pantry_staple_ids)
                    qs = (
                        qs.annotate(
                            have_count=Coalesce(
                                Subquery(
                                    lines.filter(ingredient_id__in=self.pantry_ids)
                                    .values("recipe").annotate(c=Count("id")).values("c")
                                ),
                                0,
                            ),
                            total_count=Coalesce(
                                Subquery(lines.values("recipe").annotate(c=Count("id")).values("c")),
                                0,
                            ),
                        )
                        .annotate(missing_count=F("total_count") - F("have_count"))
                        .filter(have_count__gt=0)
                        .prefetch_related(
                            Prefetch(
                                "recipe_ingredients",
                                queryset=RecipeIngredient.objects.select_related("ingredient"),
                            )
                        )
                    )
                    ordering = ["-have_count", "missing_count", *ordering]
            
        user = self.request.user

        user = self.request.user
        if user.is_authenticated:
            # One extra column, computed inside the same SQL query: "does this user have a save row?"
            qs = qs.annotate(
                is_saved=Exists(SavedRecipe.objects.filter(user=user, recipe=OuterRef("pk")))
            )
            if self.request.query_params.get("saved") == "true":
                qs = qs.filter(saves__user=user)  # the recipe box
        else:
            qs = qs.annotate(is_saved=Value(False, output_field=BooleanField()))
            if self.request.query_params.get("saved") == "true":
                qs = qs.none()  # logged-out users have no box

        if self.action == "retrieve":
            qs = qs.select_related("author").prefetch_related(
                Prefetch(
                    "recipe_ingredients",
                    queryset=RecipeIngredient.objects.select_related("ingredient"),
                ),
                "steps",
            )
            
        return qs.order_by(*ordering)

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return RecipeWriteSerializer
        if self.action == "retrieve":
            return RecipeDetailSerializer
        return RecipeListSerializer
    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["pantry_ids"] = self.pantry_ids  # lets the serializer list what's missing
        context["pantry_staple_ids"] = self.pantry_staple_ids
        return context

    def perform_create(self, serializer):
        # The author is whoever is logged in, never something the client sends
        serializer.save(author=self.request.user)

    @action(detail=True, methods=["post", "delete"], parser_classes=[MultiPartParser])
    def photo(self, request, slug=None):
        recipe = self.get_object()  # runs IsAuthorOrReadOnly: only the author gets past this line

        if request.method == "DELETE":
            recipe.hero_image = ""
            recipe.save()  # your Phase 3 cleanup deletes both files
        else:
            serializer = RecipePhotoSerializer(recipe, data=request.data)
            serializer.is_valid(raise_exception=True)
            serializer.save()  # your Phase 3 processing resizes, thumbnails, strips EXIF

        return Response(RecipeDetailSerializer(recipe, context=self.get_serializer_context()).data)
    
    @action(detail=True, methods=["post", "delete"], url_path="save", permission_classes=[permissions.IsAuthenticated],)
    def save_recipe(self, request, slug=None):
        recipe = self.get_object()
        if request.method == "POST":
            SavedRecipe.objects.get_or_create(user=request.user, recipe=recipe)
        else:
            SavedRecipe.objects.filter(user=request.user, recipe=recipe).delete()
        return Response({"is_saved": request.method == "POST"})
    
    @action(detail=True, methods=["get", "put", "delete"], permission_classes=[permissions.IsAuthenticatedOrReadOnly],)
    def reviews(self, request, slug=None):
        recipe = self.get_object()
        context = self.get_serializer_context()

        if request.method == "GET":
            page = self.paginate_queryset(recipe.reviews.select_related("user"))
            response = self.get_paginated_response(ReviewSerializer(page, many=True, context=context).data)
            mine = (
                recipe.reviews.filter(user_id=request.user.id).first()
                if request.user.is_authenticated
                else None
            )
            response.data["mine"] = ReviewSerializer(mine, context=context).data if mine else None
            return response

        if request.method == "DELETE":
            Review.objects.filter(user=request.user, recipe=recipe).delete()
            return Response(status=204)

        # PUT: create my review, or replace it if I already have one
        if recipe.author_id == request.user.id:
            return Response({"detail": "You can't review your own recipe."}, status=403)
        existing = Review.objects.filter(user=request.user, recipe=recipe).first()
        serializer = ReviewSerializer(existing, data=request.data, context=context)
        serializer.is_valid(raise_exception=True)
        serializer.save(user=request.user, recipe=recipe)
        return Response(serializer.data, status=200 if existing else 201)
    
    @action(
        detail=False,
        methods=["post"],
        url_path="import",
        permission_classes=[permissions.IsAuthenticated],
        throttle_classes=[ScopedRateThrottle],
        throttle_scope="recipe_import",
    )
    def import_recipe(self, request):
        """POST {"url": "..."} -> an unsaved draft for the New Recipe form to review."""
        url = str(request.data.get("url", "")).strip()
        if not url:
            return Response({"detail": "Paste a link to a recipe."}, status=400)
        try:
            page, final_url = fetch_page(url)
        except ImportFailed as problem:
            return Response({"detail": str(problem)}, status=400)

        recipe = extract_recipe(page)
        if recipe is None:
            return Response(
                {"detail": "We couldn't find a recipe on that page. You can add it by hand."},
                status=422,
            )
        return Response(to_draft(recipe, source_url=final_url))
    
    def _cards_with_reasons(self, pairs):
        """Recipe cards plus a 'reason' line each."""
        data = RecipeListSerializer(
            [recipe for recipe, _ in pairs], many=True, context=self.get_serializer_context()
        ).data
        for card, (_, reason) in zip(data, pairs):
            card["reason"] = reason
        return Response(data)

    @action(detail=True, methods=["get"])
    def similar(self, request, slug=None):
        """GET /api/recipes/<slug>/similar/ -> the 'More like this' shelf."""
        recipe = self.get_object()
        return self._cards_with_reasons(recommendations.similar_to(recipe, self.get_queryset()))

    @action(detail=False, methods=["get"], url_path="for-you")
    def for_you(self, request):
        """GET /api/recipes/for-you/ -> personal picks, or popular ones when logged out."""
        return self._cards_with_reasons(recommendations.for_user(request.user, self.get_queryset()))
    


class FilterOptionsView(APIView):
    """What the filter panel can offer: every course, plus cuisines and tags actually in use."""

    permission_classes = [permissions.AllowAny]

    def get(self, request):
        cuisines = (
            Recipe.objects.exclude(cuisine="")
            .values_list("cuisine", flat=True)
            .distinct()
            .order_by("cuisine")
        )
        tags = Tag.objects.filter(recipes__isnull=False).distinct().values("slug", "name")
        return Response(
            {
                "courses": [{"value": v, "label": label} for v, label in Recipe.Course.choices],
                "cuisines": list(cuisines),
                "tags": list(tags),
            }
        )