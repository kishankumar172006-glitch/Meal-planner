from datetime import datetime
import json
from pathlib import Path

# Resolve data file paths relative to this file.
BASE_DIR = Path(__file__).resolve().parent
MEALS_PATH = BASE_DIR / "data" / "meals.json"
MEAL_PLAN_PATH = BASE_DIR / "data" / "meal_plan.json"
EXTRA_GROCERIES_PATH = BASE_DIR / "data" / "extra_groceries.json"
REMOVED_GROCERIES_PATH = BASE_DIR / "data" / "removed_groceries.json"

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


def load_json_list(file_path):
    """Read and return a JSON list from file_path, or [] if missing/empty."""
    if not file_path.is_file():
        return []
    content = file_path.read_text(encoding="utf-8").strip()
    if not content:
        return []
    return json.loads(content)


def save_json_list(file_path, items):
    """Write a Python list as formatted JSON to file_path."""
    with open(file_path, "w", encoding="utf-8") as file:
        json.dump(items, file, indent=2)


def load_meal_plan():
    """Read and return the list of planned meals from data/meal_plan.json."""
    return load_json_list(MEAL_PLAN_PATH)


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
    save_json_list(MEAL_PLAN_PATH, meal_plan)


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


def load_extra_groceries():
    """Read and return manually added grocery ingredients from extra_groceries.json."""
    return clean_ingredient_list(load_json_list(EXTRA_GROCERIES_PATH))


def save_extra_groceries(ingredients):
    """Save a sorted list of unique lowercase extra groceries to extra_groceries.json."""
    cleaned = sorted(clean_ingredient_list(ingredients))
    save_json_list(EXTRA_GROCERIES_PATH, cleaned)


def load_removed_groceries():
    """Read and return deleted planned-meal ingredients from removed_groceries.json."""
    return clean_ingredient_list(load_json_list(REMOVED_GROCERIES_PATH))


def save_removed_groceries(ingredients):
    """Save a sorted list of unique lowercase removed groceries."""
    cleaned = sorted(clean_ingredient_list(ingredients))
    save_json_list(REMOVED_GROCERIES_PATH, cleaned)


def get_planned_meal_ingredients():
    """Return unique cleaned ingredients from all recipes in the meal plan."""
    meal_plan = load_meal_plan()
    planned_ingredients = []

    for entry in meal_plan:
        recipe_id = parse_recipe_id_input(entry.get("recipe_id"))
        recipe = get_recipe_by_id(recipe_id) if recipe_id is not None else None
        if recipe is not None:
            planned_ingredients.extend(recipe.get("ingredients", []))

    return clean_ingredient_list(planned_ingredients)


def generate_grocery_list():
    """Return a sorted list of unique active grocery ingredients."""
    all_ingredients = get_planned_meal_ingredients()
    all_ingredients.extend(load_extra_groceries())

    unique_ingredients = clean_ingredient_list(all_ingredients)
    removed = load_removed_groceries()

    active_ingredients = []
    for item in unique_ingredients:
        if item not in removed:
            active_ingredients.append(item)

    return sorted(active_ingredients)


def add_extra_groceries(selected_ingredients):
    """Add selected ingredients to the grocery list without duplicates."""
    cleaned_selected = clean_ingredient_list(selected_ingredients)
    if not cleaned_selected:
        return {"success": False, "message": "Please select at least one ingredient."}

    current_grocery_list = generate_grocery_list()
    planned_ingredients = get_planned_meal_ingredients()
    existing_extra = load_extra_groceries()
    removed = load_removed_groceries()

    added_items = []
    for item in cleaned_selected:
        if item in current_grocery_list:
            continue
        if item in removed:
            removed.remove(item)
        if item not in planned_ingredients and item not in existing_extra:
            existing_extra.append(item)
        current_grocery_list.append(item)
        added_items.append(item)

    if not added_items:
        return {
            "success": False,
            "message": "Selected ingredients are already in your grocery list.",
        }

    save_extra_groceries(existing_extra)
    save_removed_groceries(removed)
    added_text = ", ".join(added_items)
    return {
        "success": True,
        "message": f"Added to grocery list: {added_text}.",
    }


def delete_grocery_item(ingredient):
    """Remove one ingredient from the grocery list without changing meal plans."""
    cleaned = clean_ingredient_list([ingredient])
    if not cleaned:
        return {"success": False, "message": "Invalid grocery ingredient."}

    target = cleaned[0]
    current_grocery_list = generate_grocery_list()
    if target not in current_grocery_list:
        return {"success": False, "message": "Grocery ingredient not found."}

    # Remove from manually added groceries if present.
    existing_extra = load_extra_groceries()
    if target in existing_extra:
        updated_extra = []
        for item in existing_extra:
            if item != target:
                updated_extra.append(item)
        save_extra_groceries(updated_extra)

    # If it comes from a saved meal plan recipe, mark it removed so it stays hidden.
    planned_ingredients = get_planned_meal_ingredients()
    if target in planned_ingredients:
        removed = load_removed_groceries()
        if target not in removed:
            removed.append(target)
            save_removed_groceries(removed)

    return {"success": True, "message": f"Removed '{target}' from your grocery list."}
