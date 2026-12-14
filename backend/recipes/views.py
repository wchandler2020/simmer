from django.db.models import Prefetch
from rest_framework import permissions, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response

from .models import Recipe, RecipeIngredient
from .permissions import IsAuthorOrReadOnly
from .serializers import (
    RecipeDetailSerializer,
    RecipeListSerializer,
    RecipePhotoSerializer,
    RecipeWriteSerializer,
)


class RecipeViewSet(viewsets.ModelViewSet):
    lookup_field = "slug"
    permission_classes = [permissions.IsAuthenticatedOrReadOnly, IsAuthorOrReadOnly]

    def get_queryset(self):
        qs = Recipe.objects.prefetch_related("tags")
        if self.action == "retrieve":
            qs = qs.select_related("author").prefetch_related(
                Prefetch(
                    "recipe_ingredients",
                    queryset=RecipeIngredient.objects.select_related("ingredient"),
                ),
                "steps",
            )
        return qs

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