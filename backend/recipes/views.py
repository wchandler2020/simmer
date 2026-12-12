from django.shortcuts import render
from django.db.models import Prefetch
from rest_framework import viewsets

from .models import Recipe, RecipeIngredient
from .serializers import RecipeDetailSerializer, RecipeListSerializer


class RecipeViewSet(viewsets.ReadOnlyModelViewSet):
    lookup_field = "slug"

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
        if self.action == "retrieve":
            return RecipeDetailSerializer
        return RecipeListSerializer
