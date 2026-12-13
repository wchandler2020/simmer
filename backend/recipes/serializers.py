from rest_framework import serializers

from .models import Recipe, RecipeIngredient, Step


class RecipeIngredientSerializer(serializers.ModelSerializer):
    ingredient = serializers.CharField(source="ingredient.name")
    quantity = serializers.DecimalField(
        max_digits=7, decimal_places=3, coerce_to_string=False, allow_null=True
    )
    display = serializers.CharField(source="__str__")

    class Meta:
        model = RecipeIngredient
        fields = ["id", "order", "quantity", "unit", "ingredient", "note", "display"]


class StepSerializer(serializers.ModelSerializer):
    class Meta:
        model = Step
        fields = ["id", "order", "text", "timer_seconds"]


class RecipeListSerializer(serializers.ModelSerializer):
    tags = serializers.SlugRelatedField(many=True, read_only=True, slug_field="name")
    total_minutes = serializers.IntegerField(read_only=True)

    class Meta:
        model = Recipe
        fields = [
            "slug", "title", "description", "hero_image", "hero_thumbnail", "course", "cuisine",
            "total_minutes", "servings", "tags",
        ]


class RecipeDetailSerializer(RecipeListSerializer):
    author = serializers.CharField(source="author.username", default=None, read_only=True)
    ingredients = RecipeIngredientSerializer(source="recipe_ingredients", many=True, read_only=True)
    steps = StepSerializer(many=True, read_only=True)

    class Meta(RecipeListSerializer.Meta):
        fields = RecipeListSerializer.Meta.fields + [
            "prep_minutes", "cook_minutes", "author",
            "ingredients", "steps", "created_at", "updated_at",
        ]