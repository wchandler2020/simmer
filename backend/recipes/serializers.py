from rest_framework import serializers
from decimal import Decimal
from django.db import transaction
from django.utils.text import slugify
from .models import Ingredient, Tag, Recipe, RecipeIngredient, Step, Review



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
    is_saved = serializers.SerializerMethodField()
    avg_rating = serializers.SerializerMethodField()
    review_count = serializers.SerializerMethodField()
    pantry = serializers.SerializerMethodField()

    class Meta:
        model = Recipe
        fields = [
            "slug", "title", "description", "hero_image", "hero_thumbnail", "course", "cuisine",
            "total_minutes", "servings", "tags", "is_saved", "avg_rating", "review_count", "pantry"
        ]

    def get_is_saved(self, obj):
        # Set by the view's queryset; recipes loaded any other way default to False
        return getattr(obj, "is_saved", False)
    
    def get_avg_rating(self, obj):
        avg = getattr(obj, "avg_rating", None)
        return round(avg, 1) if avg is not None else None  # 4.333… -> 4.3; no reviews -> null

    def get_review_count(self, obj):
        return getattr(obj, "review_count", 0)
    
    def get_pantry(self, obj):
        pantry_ids = self.context.get("pantry_ids")
        if pantry_ids is None:
            return None  # not a pantry search
        staple_ids = self.context.get("pantry_staple_ids") or set()
        missing, assumed = [], []
        for line in obj.recipe_ingredients.all():  # prefetched, so no extra queries
            name = line.ingredient.name
            if line.ingredient_id in staple_ids:
                assumed.append(name)
            elif line.ingredient_id not in pantry_ids:
                missing.append(name)
        return {"have": obj.have_count, "total": obj.total_count, "missing": missing, "assumed": assumed}

class RecipeDetailSerializer(RecipeListSerializer):
    author = serializers.CharField(source="author.username", default=None, read_only=True)
    ingredients = RecipeIngredientSerializer(source="recipe_ingredients", many=True, read_only=True)
    steps = StepSerializer(many=True, read_only=True)

    class Meta(RecipeListSerializer.Meta):
        fields = RecipeListSerializer.Meta.fields + [
            "prep_minutes", "cook_minutes", "author", "source_url",
            "ingredients", "steps", "created_at", "updated_at",
        ]
        
        
# ---------- Writing ----------

class IngredientLineWriteSerializer(serializers.Serializer):
    ingredient = serializers.CharField(max_length=100)
    quantity = serializers.DecimalField(
        max_digits=7, decimal_places=3, min_value=Decimal("0"), required=False, allow_null=True
    )
    unit = serializers.ChoiceField(
        choices=RecipeIngredient.Unit.choices, required=False, allow_blank=True, default=""
    )
    note = serializers.CharField(max_length=100, required=False, allow_blank=True, default="")


class StepWriteSerializer(serializers.Serializer):
    text = serializers.CharField()
    timer_seconds = serializers.IntegerField(min_value=1, required=False, allow_null=True)


class RecipeWriteSerializer(serializers.ModelSerializer):
    ingredients = IngredientLineWriteSerializer(many=True, allow_empty=False)
    steps = StepWriteSerializer(many=True, allow_empty=False)
    tags = serializers.ListField(child=serializers.CharField(max_length=50), required=False)

    class Meta:
        model = Recipe
        fields = [
            "title", "description", "course", "cuisine",
            "prep_minutes", "cook_minutes", "servings", "source_url",
            "tags", "ingredients", "steps",
        ]

    @transaction.atomic
    def create(self, validated_data):
        lines = validated_data.pop("ingredients")
        steps = validated_data.pop("steps")
        tag_names = validated_data.pop("tags", [])
        recipe = Recipe.objects.create(**validated_data)  # includes author, from the view
        self._save_children(recipe, lines, steps, tag_names)
        recipe.refresh_search_vector()
        return recipe

    @transaction.atomic
    def update(self, instance, validated_data):
        # On PATCH, a list that isn't sent stays as is (None = "leave alone")
        lines = validated_data.pop("ingredients", None)
        steps = validated_data.pop("steps", None)
        tag_names = validated_data.pop("tags", None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        self._save_children(instance, lines, steps, tag_names)
        instance.refresh_search_vector()
        return instance

    def _save_children(self, recipe, lines, steps, tag_names):
        if lines is not None:
            recipe.recipe_ingredients.all().delete()
            RecipeIngredient.objects.bulk_create([
                RecipeIngredient(
                    recipe=recipe,
                    ingredient=Ingredient.objects.get_or_create(name=line["ingredient"].strip().lower())[0],
                    quantity=line.get("quantity"),
                    unit=line.get("unit", ""),
                    note=line.get("note", ""),
                    order=position,
                )
                for position, line in enumerate(lines, start=1)
            ])
        if steps is not None:
            recipe.steps.all().delete()
            Step.objects.bulk_create([
                Step(recipe=recipe, order=position, text=s["text"], timer_seconds=s.get("timer_seconds"))
                for position, s in enumerate(steps, start=1)
            ])
        if tag_names is not None:
            tags = [
                Tag.objects.get_or_create(slug=slugify(name), defaults={"name": name.strip()})[0]
                for name in tag_names
                if name.strip()
            ]
            recipe.tags.set(tags)

    def to_representation(self, instance):
        # After saving, respond with the full recipe, the same shape the detail page reads
        return RecipeDetailSerializer(instance, context=self.context).data


class RecipePhotoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Recipe
        fields = ["hero_image"]
        extra_kwargs = {"hero_image": {"required": True, "allow_null": False}}
        
        
class ReviewSerializer(serializers.ModelSerializer):
    user = serializers.CharField(source="user.username", read_only=True)
    is_mine = serializers.SerializerMethodField()

    class Meta:
        model = Review
        fields = ["id", "user", "rating", "comment", "created_at", "updated_at", "is_mine"]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_is_mine(self, obj):
        request = self.context.get("request")
        return bool(request and request.user.is_authenticated and obj.user_id == request.user.id)