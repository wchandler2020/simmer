from django.urls import path

from .views import ShoppingListCheckView, ShoppingListRecipeView, ShoppingListView

urlpatterns = [
    path("", ShoppingListView.as_view(), name="shopping-list"),
    path("recipes/", ShoppingListRecipeView.as_view(), name="shopping-list-add"),
    path("recipes/<slug:slug>/", ShoppingListRecipeView.as_view(), name="shopping-list-remove"),
    path("check/", ShoppingListCheckView.as_view(), name="shopping-list-check"),
]