from django.contrib import admin

from .models import Ingredient, Recipe, RecipeIngredient, Step, Tag, SavedRecipe, Review


class RecipeIngredientInline(admin.TabularInline):
    model = RecipeIngredient
    extra = 3
    autocomplete_fields = ["ingredient"]


class StepInline(admin.TabularInline):
    model = Step
    extra = 2


@admin.register(Recipe)
class RecipeAdmin(admin.ModelAdmin):
    list_display = ["title", "course", "cuisine", "total_minutes", "created_at"]
    list_filter = ["course", "tags"]
    search_fields = ["title", "description"]
    prepopulated_fields = {"slug": ("title",)}
    filter_horizontal = ["tags"]
    inlines = [RecipeIngredientInline, StepInline]
    
    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)  # inline ingredients and steps are saved here
        form.instance.refresh_search_vector()


@admin.register(Ingredient)
class IngredientAdmin(admin.ModelAdmin):
    search_fields = ["name"]  # required for the autocomplete box above


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    prepopulated_fields = {"slug": ("name",)}
    
@admin.register(SavedRecipe)
class SavedRecipeAdmin(admin.ModelAdmin):
    list_display = ["user", "recipe", "created_at"]
    
@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ["recipe", "user", "rating", "created_at"]
    list_filter = ["rating"]