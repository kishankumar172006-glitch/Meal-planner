import json
from pathlib import Path

# Resolve the path to data/meals.json relative to this file.
BASE_DIR = Path(__file__).resolve().parent
MEALS_PATH = BASE_DIR / "data" / "meals.json"


def load_recipes():
    """Read and return the list of recipes from data/meals.json."""
    with open(MEALS_PATH, "r", encoding="utf-8") as file:
        return json.load(file)


def clean_ingredient_list(ingredients):
    """Return a list of unique, lowercase ingredient names without extra spaces."""
    cleaned = []
    for item in ingredients:
        if not isinstance(item, str):
            continue
        name = " ".join(item.strip().lower().split())
        if name and name not in cleaned:
            cleaned.append(name)
    return cleaned


def get_match_count(recipe_result):
    """Return the match count of a recipe result for sorting."""
    return recipe_result["match_count"]


def find_matching_recipes(user_ingredients):
    """Return recipes with at least one matching ingredient, ranked best first."""
    cleaned_user = clean_ingredient_list(user_ingredients)
    if not cleaned_user:
        return []

    recipes = load_recipes()
    matches = []

    for recipe in recipes:
        recipe_ingredients = clean_ingredient_list(recipe["ingredients"])
        matched_ingredients = []

        for ingredient in recipe_ingredients:
            if ingredient in cleaned_user:
                matched_ingredients.append(ingredient)

        if len(matched_ingredients) > 0:
            # Copy the recipe dictionary so the original loaded data stays unchanged.
            recipe_copy = dict(recipe)
            recipe_copy["match_count"] = len(matched_ingredients)
            recipe_copy["matched_ingredients"] = matched_ingredients
            matches.append(recipe_copy)

    # sorted() keeps the original order when two recipes have the same match count.
    return sorted(matches, key=get_match_count, reverse=True)
