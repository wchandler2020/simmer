from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import FilterOptionsView, RecipeViewSet

router = DefaultRouter()
router.register("recipes", RecipeViewSet, basename="recipe")

urlpatterns = [
    path("filters/", FilterOptionsView.as_view(), name="filter-options"),
    *router.urls,
]