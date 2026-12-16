from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class ShoppingListEntry(models.Model):
    """A recipe on someone's shopping list, at the serving size they want."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="shopping_entries")
    recipe = models.ForeignKey("recipes.Recipe", on_delete=models.CASCADE, related_name="+")
    servings = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(99)])
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["added_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "recipe"], name="one_list_entry_per_recipe"),
        ]

    def __str__(self):
        return f"{self.user}: {self.recipe} x{self.servings}"


class CheckedItem(models.Model):
    """An ingredient someone has already picked up."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="checked_items")
    ingredient = models.ForeignKey("recipes.Ingredient", on_delete=models.CASCADE, related_name="+")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "ingredient"], name="one_check_per_ingredient"),
        ]
