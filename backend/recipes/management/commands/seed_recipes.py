from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils.text import slugify

from recipes.models import Ingredient, Recipe, RecipeIngredient, Step, Tag

# Ingredient lines: (quantity, unit, ingredient name, note)
#   quantity None -> "to taste" style line;  unit "" -> countable item like "6 eggs"
# Steps: plain text, or (text, timer_seconds)
RECIPES = [
    {
        "title": "Lemon Garlic Roast Chicken",
        "description": "Crispy-skinned thighs with bright lemon and garlic. A weeknight staple.",
        "course": "main",
        "cuisine": "American",
        "prep_minutes": 15,
        "cook_minutes": 45,
        "servings": 4,
        "tags": ["Weeknight", "Gluten-Free"],
        "ingredients": [
            ("2.5", "lb", "bone-in chicken thighs", "about 6 thighs"),
            ("2", "tbsp", "olive oil", ""),
            ("4", "clove", "garlic", "minced"),
            ("1", "", "lemon", "zested and juiced"),
            ("1", "tsp", "dried oregano", ""),
            ("1", "tsp", "salt", ""),
            ("0.5", "tsp", "black pepper", ""),
        ],
        "steps": [
            "Preheat the oven to 425°F.",
            "Pat the chicken dry. In a large bowl, toss it with the olive oil, garlic, "
            "lemon zest and juice, oregano, salt and pepper.",
            "Arrange the thighs skin-side up in a baking dish.",
            ("Roast until the skin is golden and the chicken reaches 165°F inside.", 2700),
            ("Rest for 5 minutes, then spoon the pan juices over the top.", 300),
        ],
    },
    {
        "title": "Shakshuka",
        "description": "Eggs gently poached in a spiced tomato and pepper sauce.",
        "course": "breakfast",
        "cuisine": "Middle Eastern",
        "prep_minutes": 10,
        "cook_minutes": 25,
        "servings": 4,
        "tags": ["Vegetarian", "Gluten-Free"],
        "ingredients": [
            ("2", "tbsp", "olive oil", ""),
            ("1", "", "yellow onion", "diced"),
            ("1", "", "red bell pepper", "diced"),
            ("3", "clove", "garlic", "minced"),
            ("1", "tsp", "ground cumin", ""),
            ("1", "tsp", "smoked paprika", ""),
            ("1", "can", "crushed tomatoes", "28 oz"),
            ("6", "", "eggs", ""),
            (None, "", "salt", "to taste"),
            (None, "", "fresh parsley", "chopped, for serving"),
        ],
        "steps": [
            ("Heat the olive oil in a large skillet over medium heat. "
             "Cook the onion and bell pepper until soft.", 360),
            ("Add the garlic, cumin and paprika and stir until fragrant.", 60),
            ("Pour in the crushed tomatoes, season with salt, and simmer until slightly thickened.", 600),
            ("Make 6 wells in the sauce and crack an egg into each. Cover and cook until "
             "the whites are set but the yolks are still runny.", 420),
            "Sprinkle with parsley and serve straight from the pan with crusty bread.",
        ],
    },
    {
        "title": "Classic Guacamole",
        "description": "Chunky, bright, and ready in ten minutes.",
        "course": "appetizer",
        "cuisine": "Mexican",
        "prep_minutes": 10,
        "cook_minutes": 0,
        "servings": 4,
        "tags": ["Vegan", "Gluten-Free", "No-Cook"],
        "ingredients": [
            ("3", "", "ripe avocados", ""),
            ("1", "", "lime", "juiced"),
            ("0.25", "cup", "red onion", "finely diced"),
            ("1", "", "jalapeño", "seeded and minced"),
            ("2", "tbsp", "fresh cilantro", "chopped"),
            ("0.5", "tsp", "salt", ""),
        ],
        "steps": [
            "Halve and pit the avocados, scoop them into a bowl, and mash with a fork, leaving it chunky.",
            "Stir in the lime juice, red onion, jalapeño, cilantro and salt.",
            "Taste and adjust the salt and lime. Serve right away.",
        ],
    },
    {
        "title": "Chocolate Chip Cookies",
        "description": "Golden edges, soft middles. The classic.",
        "course": "dessert",
        "cuisine": "American",
        "prep_minutes": 15,
        "cook_minutes": 11,
        "servings": 24,
        "tags": ["Vegetarian", "Kid-Friendly"],
        "ingredients": [
            ("2.25", "cup", "all-purpose flour", ""),
            ("1", "tsp", "baking soda", ""),
            ("1", "tsp", "salt", ""),
            ("1", "cup", "butter", "softened"),
            ("0.75", "cup", "granulated sugar", ""),
            ("0.75", "cup", "brown sugar", "packed"),
            ("2", "", "eggs", "room temperature"),
            ("2", "tsp", "vanilla extract", ""),
            ("2", "cup", "chocolate chips", ""),
        ],
        "steps": [
            "Preheat the oven to 375°F.",
            "Whisk the flour, baking soda and salt in a bowl.",
            "Beat the butter and both sugars until creamy, then beat in the eggs and vanilla.",
            "Mix in the flour mixture, then stir in the chocolate chips.",
            ("Drop rounded tablespoons onto ungreased baking sheets and bake until golden.", 600),
            ("Cool on the sheet for 2 minutes before moving to a rack.", 120),
        ],
    },
]


class Command(BaseCommand):
    help = "Load sample recipes. Safe to run more than once."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Delete the sample recipes first, then load them fresh.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        slugs = [slugify(r["title"]) for r in RECIPES]

        if options["reset"]:
            Recipe.objects.filter(slug__in=slugs).delete()
            self.stdout.write("Removed earlier sample recipes.")

        added = 0
        for data in RECIPES:
            slug = slugify(data["title"])
            if Recipe.objects.filter(slug=slug).exists():
                self.stdout.write(f"  skip   {data['title']} (already exists)")
                continue

            recipe = Recipe.objects.create(
                title=data["title"],
                slug=slug,
                description=data["description"],
                course=data["course"],
                cuisine=data["cuisine"],
                prep_minutes=data["prep_minutes"],
                cook_minutes=data["cook_minutes"],
                servings=data["servings"],
            )

            for tag_name in data["tags"]:
                tag, _ = Tag.objects.get_or_create(
                    slug=slugify(tag_name), defaults={"name": tag_name}
                )
                recipe.tags.add(tag)

            for order, (qty, unit, name, note) in enumerate(data["ingredients"], start=1):
                # Reuse the shared ingredient row if it exists ("salt" is one row for every recipe)
                ingredient, _ = Ingredient.objects.get_or_create(name=name.strip().lower())
                RecipeIngredient.objects.create(
                    recipe=recipe,
                    ingredient=ingredient,
                    quantity=Decimal(qty) if qty is not None else None,
                    unit=unit,
                    note=note,
                    order=order,
                )

            for order, step in enumerate(data["steps"], start=1):
                text, timer = step if isinstance(step, tuple) else (step, None)
                Step.objects.create(recipe=recipe, order=order, text=text, timer_seconds=timer)

            recipe.refresh_search_vector() 
            added += 1
            self.stdout.write(self.style.SUCCESS(f"  added  {data['title']}"))

        self.stdout.write(self.style.SUCCESS(f"Done: {added} recipe(s) added."))