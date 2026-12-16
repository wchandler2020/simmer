from django.db.models import Prefetch
from django.shortcuts import get_object_or_404
from rest_framework import permissions, serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from recipes.constants import PANTRY_STAPLES
from recipes.models import Ingredient, Recipe, RecipeIngredient

from .models import CheckedItem, ShoppingListEntry


def build_shopping_list(user):
    """The raw list: each recipe with its ingredient lines. The frontend merges and converts units."""
    entries = (
        ShoppingListEntry.objects.filter(user=user)
        .select_related("recipe")
        .prefetch_related(
            Prefetch(
                "recipe__recipe_ingredients",
                queryset=RecipeIngredient.objects.select_related("ingredient"),
            )
        )
    )
    staples = set(PANTRY_STAPLES)
    return {
        "recipes": [
            {
                "slug": entry.recipe.slug,
                "title": entry.recipe.title,
                "servings": entry.servings,
                "base_servings": entry.recipe.servings or 1,
                "lines": [
                    {
                        "ingredient_id": line.ingredient_id,
                        "ingredient": line.ingredient.name,
                        "quantity": float(line.quantity) if line.quantity is not None else None,
                        "unit": line.unit,
                        "is_staple": line.ingredient.name in staples,
                    }
                    for line in entry.recipe.recipe_ingredients.all()
                ],
            }
            for entry in entries
        ],
        "checked": list(CheckedItem.objects.filter(user=user).values_list("ingredient_id", flat=True)),
    }


class AddRecipeSerializer(serializers.Serializer):
    slug = serializers.SlugField()
    servings = serializers.IntegerField(min_value=1, max_value=99, required=False)


class CheckSerializer(serializers.Serializer):
    ingredient_id = serializers.IntegerField()
    checked = serializers.BooleanField()

    def validate_ingredient_id(self, value):
        if not Ingredient.objects.filter(pk=value).exists():
            raise serializers.ValidationError("Unknown ingredient.")
        return value


class ShoppingListView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        return Response(build_shopping_list(request.user))

    def delete(self, request):
        ShoppingListEntry.objects.filter(user=request.user).delete()
        CheckedItem.objects.filter(user=request.user).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ShoppingListRecipeView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        data = AddRecipeSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        recipe = get_object_or_404(Recipe, slug=data.validated_data["slug"])
        servings = data.validated_data.get("servings") or min(recipe.servings or 1, 99)

        ShoppingListEntry.objects.update_or_create(
            user=request.user, recipe=recipe, defaults={"servings": servings}
        )
        # You need more of this recipe's ingredients now, so earlier check-offs for them no longer hold
        CheckedItem.objects.filter(user=request.user, ingredient__used_in__recipe=recipe).delete()
        return Response(build_shopping_list(request.user), status=status.HTTP_201_CREATED)

    def delete(self, request, slug):
        ShoppingListEntry.objects.filter(user=request.user, recipe__slug=slug).delete()
        # Drop check-offs for ingredients no remaining recipe needs
        still_needed = RecipeIngredient.objects.filter(
            recipe_id__in=ShoppingListEntry.objects.filter(user=request.user).values("recipe_id")
        ).values("ingredient_id")
        CheckedItem.objects.filter(user=request.user).exclude(ingredient_id__in=still_needed).delete()
        return Response(build_shopping_list(request.user))


class ShoppingListCheckView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        data = CheckSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        ingredient_id, checked = data.validated_data["ingredient_id"], data.validated_data["checked"]
        if checked:
            CheckedItem.objects.get_or_create(user=request.user, ingredient_id=ingredient_id)
        else:
            CheckedItem.objects.filter(user=request.user, ingredient_id=ingredient_id).delete()
        return Response({"ingredient_id": ingredient_id, "checked": checked})
