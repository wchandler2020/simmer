from django.core.management.base import BaseCommand

from recipes.models import Recipe


class Command(BaseCommand):
    help = "Rebuild the full-text search index for every recipe."

    def handle(self, *args, **options):
        recipes = Recipe.objects.all()
        for recipe in recipes:
            recipe.refresh_search_vector()
        self.stdout.write(self.style.SUCCESS(f"Indexed {recipes.count()} recipe(s)."))