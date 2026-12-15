from django.db.models import Avg, BooleanField, Count, Exists, OuterRef, Prefetch, Value
from rest_framework import permissions, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from .models import Recipe, RecipeIngredient, SavedRecipe, Review, Tag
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

class RecipeViewSet(viewsets.ModelViewSet):
    lookup_field = "slug"
    permission_classes = [permissions.IsAuthenticatedOrReadOnly, IsAuthorOrReadOnly]
    # def get_queryset(self):
    #     qs = Recipe.objects.prefetch_related("tags")
    #     if self.action == "retrieve":
    #         qs = qs.select_related("author").prefetch_related(
    #             Prefetch(
    #                 "recipe_ingredients",
    #                 queryset=RecipeIngredient.objects.select_related("ingredient"),
    #             ),
    #             "steps",
    #         )
    #     return qs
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