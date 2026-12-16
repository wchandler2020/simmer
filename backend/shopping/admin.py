from django.contrib import admin

from .models import CheckedItem, ShoppingListEntry


@admin.register(ShoppingListEntry)
class ShoppingListEntryAdmin(admin.ModelAdmin):
    list_display = ["user", "recipe", "servings", "added_at"]


@admin.register(CheckedItem)
class CheckedItemAdmin(admin.ModelAdmin):
    list_display = ["user", "ingredient"]
