from django.conf import settings
from django.db import models
from django.utils.text import slugify
from pathlib import Path
from uuid import uuid4
from django.db.models.signals import post_delete  # noqa: E402
from django.dispatch import receiver  # noqa: E402
from django.core.validators import MaxValueValidator, MinValueValidator

from django.contrib.postgres.aggregates import StringAgg
from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVector, SearchVectorField
from django.db.models import OuterRef, Subquery, Value
from django.db.models.functions import Coalesce

from .images import process_upload, validate_image_upload

class Tag(models.Model):
    """Dietary/occasion labels: vegetarian, gluten-free, weeknight..."""
    name = models.CharField(max_length=50, unique=True)
    slug = models.SlugField(max_length=60, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Ingredient(models.Model):
    """Each food exists once and is shared by every recipe that uses it."""
    name = models.CharField(max_length=100, unique=True)

    class Meta:
        ordering = ["name"]

    def save(self, *args, **kwargs):
        # "Yellow Onion " and "yellow onion" must be the same row
        self.name = self.name.strip().lower()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name
    
def recipe_image_path(instance, filename):
    # "IMG_2041.JPG" -> "recipes/3f9c2a...e1.jpg"
    ext = Path(filename).suffix.lower()
    return f"recipes/{uuid4().hex}{ext}"

def recipe_thumb_path(instance, filename):
    return f"recipes/thumbs/{uuid4().hex}.jpg"


RESERVED_SLUGS = {"new", "import", "for-you"} # already URLs: /recipes/new (React) and /api/recipes/import/

class Recipe(models.Model):
    class Course(models.TextChoices):
        BREAKFAST = "breakfast", "Breakfast"
        APPETIZER = "appetizer", "Appetizer"
        MAIN = "main", "Main"
        SIDE = "side", "Side"
        DESSERT = "dessert", "Dessert"
        DRINK = "drink", "Drink"

    title = models.CharField(max_length=200)
    hero_image = models.ImageField(upload_to=recipe_image_path, blank=True, validators=[validate_image_upload])
    hero_thumbnail = models.ImageField(upload_to=recipe_thumb_path, blank=True, editable=False)
    source_url = models.URLField(max_length=500, blank=True)  # where an imported recipe came from
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    description = models.TextField(blank=True)
    search_vector = SearchVectorField(null=True, editable=False)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recipes",
    )
    course = models.CharField(max_length=20, choices=Course.choices, default=Course.MAIN)
    cuisine = models.CharField(max_length=50, blank=True)
    prep_minutes = models.PositiveSmallIntegerField(default=0)
    cook_minutes = models.PositiveSmallIntegerField(default=0)
    servings = models.PositiveSmallIntegerField(default=4)
    tags = models.ManyToManyField(Tag, blank=True, related_name="recipes")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [GinIndex(fields=["search_vector"], name="recipe_search_idx")]

    @property
    def total_minutes(self):
        return self.prep_minutes + self.cook_minutes
    
    def refresh_search_vector(self):
        """Rebuild this recipe's search index from its title, description and ingredient names.
        Call AFTER ingredients are saved; they live in another table."""
        ingredient_names = (
            RecipeIngredient.objects.filter(recipe=OuterRef("pk"))
            .values("recipe")
            .annotate(names=StringAgg("ingredient__name", delimiter=" "))
            .values("names")
        )
        Recipe.objects.filter(pk=self.pk).update(
            search_vector=(
                SearchVector("title", weight="A", config="english")
                + SearchVector("description", weight="B", config="english")
                + SearchVector(
                    Coalesce(Subquery(ingredient_names), Value(""), output_field=models.TextField()),
                    weight="C",
                    config="english",
                )
            )
        )

    def save(self, *args, **kwargs):
                # Remember the current files so we can delete them if they get replaced
        old = None
        if self.pk:
            old = Recipe.objects.filter(pk=self.pk).values("hero_image", "hero_thumbnail").first()
        # "Chili" -> "chili"; a second "Chili" -> "chili-2"
        if not self.slug:
            base = slugify(self.title)
            slug, n = base, 2
            while slug in RESERVED_SLUGS or Recipe.objects.filter(slug=slug).exists():
                slug, n = f"{base}-{n}", n + 1
            self.slug = slug   
        # A freshly uploaded file isn't "committed" to storage yet. That's how we spot new uploads
        if self.hero_image and not getattr(self.hero_image, "_committed", True):
            main, thumb = process_upload(self.hero_image)
            self.hero_image.save("hero.jpg", main, save=False)
            self.hero_thumbnail.save("thumb.jpg", thumb, save=False)
        elif not self.hero_image:
            self.hero_thumbnail = ""  # photo cleared in admin -> clear the thumbnail
        super().save(*args, **kwargs)
        if old:
            for field_name in ("hero_image", "hero_thumbnail"):
                old_name = old[field_name]
                current = getattr(self, field_name)
                if old_name and old_name != current.name:
                    current.storage.delete(old_name)

    def __str__(self):
        return self.title


class RecipeIngredient(models.Model):
    """One line of a recipe: '2 cup yellow onion, finely diced'."""
    class Unit(models.TextChoices):
        NONE = "", "(none)"          # "3 eggs"
        TSP = "tsp", "tsp"
        TBSP = "tbsp", "tbsp"
        CUP = "cup", "cup"
        FL_OZ = "fl oz", "fl oz"
        ML = "ml", "ml"
        L = "l", "l"
        G = "g", "g"
        KG = "kg", "kg"
        OZ = "oz", "oz"
        LB = "lb", "lb"
        PINCH = "pinch", "pinch"
        CLOVE = "clove", "clove"
        CAN = "can", "can"

    recipe = models.ForeignKey(Recipe, on_delete=models.CASCADE, related_name="recipe_ingredients")
    ingredient = models.ForeignKey(Ingredient, on_delete=models.PROTECT, related_name="used_in")
    quantity = models.DecimalField(max_digits=7, decimal_places=3, null=True, blank=True)
    unit = models.CharField(max_length=10, choices=Unit.choices, blank=True)
    note = models.CharField(max_length=100, blank=True)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order"]

    def __str__(self):
        qty = f"{self.quantity.normalize():f} " if self.quantity is not None else ""
        unit = f"{self.unit} " if self.unit else ""
        note = f", {self.note}" if self.note else ""
        return f"{qty}{unit}{self.ingredient}{note}"


class Step(models.Model):
    recipe = models.ForeignKey(Recipe, on_delete=models.CASCADE, related_name="steps")
    order = models.PositiveSmallIntegerField(default=0)
    text = models.TextField()
    timer_seconds = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return f"Step {self.order}: {self.text[:40]}"
    

class SavedRecipe(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="saved_recipes"
    )
    recipe = models.ForeignKey(Recipe, on_delete=models.CASCADE, related_name="saves")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "recipe"], name="unique_saved_recipe"),
        ]

    def __str__(self):
        return f"{self.user} saved {self.recipe}"
    

class Review(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reviews")
    recipe = models.ForeignKey(Recipe, on_delete=models.CASCADE, related_name="reviews")
    rating = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    comment = models.TextField(blank=True, max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "recipe"], name="one_review_per_user_per_recipe"),
            models.CheckConstraint(
                condition=models.Q(rating__gte=1) & models.Q(rating__lte=5),
                name="rating_between_1_and_5",
            ),
        ]

    def __str__(self):
        return f"{self.user} rated {self.recipe} {self.rating}/5"
    
@receiver(post_delete, sender=Recipe)
def delete_recipe_images(sender, instance, **kwargs):
    for f in (instance.hero_image, instance.hero_thumbnail):
        if f:
            f.storage.delete(f.name)
