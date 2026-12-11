from datetime import datetime
import json
from pathlib import Path

# Resolve data file paths relative to this file.
BASE_DIR = Path(__file__).resolve().parent
MEALS_PATH = BASE_DIR / "data" / "meals.json"
MEAL_PLAN_PATH = BASE_DIR / "data" / "meal_plan.json"

VALID_MEAL_TYPES = {
    "breakfast": "Breakfast",
    "lunch": "Lunch",
    "dinner": "Dinner",
    "snacks": "Snacks",
}

MEAL_TYPE_ORDER = {
    "breakfast": 1,
    "lunch": 2,
    "dinner": 3,
    "snacks": 4,
}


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


def filter_recipes_by_category(recipes, category):
    """Return only recipes matching the selected category (or all for 'All')."""
    selected = str(category).strip().lower()
    if not selected or selected == "all":
        return recipes

    filtered = []
    for recipe in recipes:
        recipe_category = str(recipe.get("category", "")).strip().lower()
        if recipe_category == selected:
            filtered.append(recipe)
    return filtered


def get_recipe_by_id(recipe_id):
    """Find and return a single recipe by its integer id, or None if not found."""
    recipes = load_recipes()
    for recipe in recipes:
        if recipe.get("id") == recipe_id:
            return recipe
    return None


def load_meal_plan():
    """Read and return the list of planned meals from data/meal_plan.json."""
    if not MEAL_PLAN_PATH.is_file():
        return []
    content = MEAL_PLAN_PATH.read_text(encoding="utf-8").strip()
    if not content:
        return []
    return json.loads(content)


def validate_date(meal_date):
    """Validate YYYY-MM-DD date text and return it, or None if invalid."""
    if not isinstance(meal_date, str):
        return None
    cleaned = meal_date.strip()
    if len(cleaned) != 10:
        return None
    try:
        datetime.strptime(cleaned, "%Y-%m-%d")
        return cleaned
    except ValueError:
        return None


def parse_recipe_id_input(recipe_id):
    """Parse a recipe ID as an integer, or return None if invalid."""
    if isinstance(recipe_id, bool) or isinstance(recipe_id, float):
        return None
    try:
        return int(recipe_id)
    except (TypeError, ValueError):
        return None


def normalize_meal_type(meal_type):
    """Return canonical meal type ('Breakfast', 'Lunch', 'Dinner', 'Snacks') or None."""
    meal_key = str(meal_type).strip().lower() if isinstance(meal_type, str) else ""
    return VALID_MEAL_TYPES.get(meal_key)


def save_meal_plan(meal_plan):
    """Write the given meal-plan list to data/meal_plan.json."""
    with open(MEAL_PLAN_PATH, "w", encoding="utf-8") as file:
        json.dump(meal_plan, file, indent=2)


def save_planned_meal(recipe_id, meal_date, meal_type):
    """Validate and save a planned meal to data/meal_plan.json."""
    parsed_id = parse_recipe_id_input(recipe_id)
    recipe = get_recipe_by_id(parsed_id) if parsed_id is not None else None
    if recipe is None:
        return {"success": False, "message": "Invalid recipe ID."}

    valid_date = validate_date(meal_date)
    if valid_date is None:
        return {"success": False, "message": "Invalid date. Use YYYY-MM-DD format."}

    normalized_meal_type = normalize_meal_type(meal_type)
    if normalized_meal_type is None:
        return {
            "success": False,
            "message": "Invalid meal type. Choose Breakfast, Lunch, Dinner, or Snacks.",
        }
    meal_key = normalized_meal_type.lower()

    meal_plan = load_meal_plan()

    # Prevent duplicate entries for the same recipe, date, and meal type.
    for entry in meal_plan:
        same_recipe = entry.get("recipe_id") == parsed_id
        same_date = entry.get("date") == valid_date
        same_meal = str(entry.get("meal_type", "")).strip().lower() == meal_key
        if same_recipe and same_date and same_meal:
            return {
                "success": False,
                "message": "This meal is already saved for that date and meal type.",
            }

    new_entry = {
        "recipe_id": parsed_id,
        "recipe_name": recipe["name"],
        "date": valid_date,
        "meal_type": normalized_meal_type,
    }
    meal_plan.append(new_entry)
    save_meal_plan(meal_plan)

    return {"success": True, "message": "Meal saved to plan.", "entry": new_entry}


def delete_planned_meal(recipe_id, meal_date, meal_type):
    """Remove a planned meal matching recipe_id, date, and meal_type."""
    parsed_id = parse_recipe_id_input(recipe_id)
    if parsed_id is None:
        return {"success": False, "message": "Invalid recipe ID."}

    valid_date = validate_date(meal_date)
    if valid_date is None:
        return {"success": False, "message": "Invalid date. Use YYYY-MM-DD format."}

    normalized_meal_type = normalize_meal_type(meal_type)
    if normalized_meal_type is None:
        return {
            "success": False,
            "message": "Invalid meal type. Choose Breakfast, Lunch, Dinner, or Snacks.",
        }
    meal_key = normalized_meal_type.lower()

    meal_plan = load_meal_plan()
    updated_plan = []
    deleted = False

    for entry in meal_plan:
        same_recipe = entry.get("recipe_id") == parsed_id
        same_date = entry.get("date") == valid_date
        same_meal = str(entry.get("meal_type", "")).strip().lower() == meal_key

        if not deleted and same_recipe and same_date and same_meal:
            deleted = True
            continue
        updated_plan.append(entry)

    if not deleted:
        if get_recipe_by_id(parsed_id) is None:
            return {"success": False, "message": "Invalid recipe ID."}
        return {"success": False, "message": "Planned meal not found."}

    save_meal_plan(updated_plan)
    return {"success": True, "message": "Meal removed from your plan."}


def get_meal_sort_key(entry):
    """Return (date, meal_type_order) for sorting planned meals."""
    meal_date = str(entry.get("date", ""))
    meal_key = str(entry.get("meal_type", "")).strip().lower()
    meal_order = MEAL_TYPE_ORDER.get(meal_key, 99)
    return (meal_date, meal_order)


def sort_meal_plan(meal_plan):
    """Sort planned meals by date, then Breakfast, Lunch, Dinner, Snacks."""
    return sorted(meal_plan, key=get_meal_sort_key)


def generate_grocery_list():
    """Return a sorted list of unique ingredients across all planned meals."""
    meal_plan = load_meal_plan()
    all_ingredients = []

    for entry in meal_plan:
        recipe_id = parse_recipe_id_input(entry.get("recipe_id"))
        recipe = get_recipe_by_id(recipe_id) if recipe_id is not None else None
        if recipe is not None:
            all_ingredients.extend(recipe.get("ingredients", []))

    unique_ingredients = clean_ingredient_list(all_ingredients)
    return sorted(unique_ingredients)
