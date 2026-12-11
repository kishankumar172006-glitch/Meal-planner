import html
from http.server import BaseHTTPRequestHandler, HTTPServer
import os
from pathlib import Path
from urllib.parse import parse_qs, urlencode

from planner import (
    add_extra_groceries,
    delete_grocery_item,
    delete_planned_meal,
    filter_recipes_by_category,
    find_matching_recipes,
    generate_grocery_list,
    get_recipe_by_id,
    load_meal_plan,
    save_planned_meal,
    sort_meal_plan,
)

HOST = "0.0.0.0"
DEFAULT_PORT = 8000

# Resolve paths relative to this file so the server works from any directory.
BASE_DIR = Path(__file__).resolve().parent
INDEX_PATH = BASE_DIR / "templates" / "index.html"
CSS_PATH = BASE_DIR / "static" / "style.css"

MEAL_TYPES = ("Breakfast", "Lunch", "Dinner", "Snacks")


def parse_ingredients_input(raw_text: str) -> list[str]:
    """Split comma-separated ingredient text into a clean list."""
    ingredients = []
    for item in raw_text.split(","):
        cleaned = item.strip()
        if cleaned:
            ingredients.append(cleaned)
    return ingredients


def normalize_category(raw_category: str) -> str:
    """Normalize the submitted category to 'All', 'Diet', or 'Cheat'."""
    cleaned = raw_category.strip().lower()
    if cleaned == "diet":
        return "Diet"
    if cleaned == "cheat":
        return "Cheat"
    return "All"


def parse_recipe_id(raw_id: str) -> int | None:
    """Convert a recipe ID string into an integer, or return None."""
    cleaned = raw_id.strip()
    if not cleaned:
        return None
    try:
        return int(cleaned)
    except ValueError:
        return None


def build_search_url(raw_input: str, selected_category: str) -> str:
    """Build a URL to return to the current search results."""
    if not raw_input:
        return "/"
    query = urlencode({"ingredients": raw_input, "category": selected_category})
    return f"/?{query}"


def build_results_html(raw_input: str, selected_category: str, matches: list[dict]) -> str:
    """Convert matched recipes into escaped HTML for the page."""
    safe_input = html.escape(raw_input)
    safe_category = html.escape(selected_category)
    parts = [
        '<section class="results">',
        f"<p><strong>Your ingredients:</strong> {safe_input} | <strong>Category:</strong> {safe_category}</p>",
    ]

    if not matches:
        if selected_category == "All":
            parts.append("<p>No matching recipes found. Try entering different ingredients.</p>")
        else:
            parts.append(
                f"<p>No matching {safe_category} recipes found. Try entering different ingredients or selecting All.</p>"
            )
        parts.append("</section>")
        return "\n".join(parts)

    parts.append(f"<h2>Matching Recipes ({len(matches)})</h2>")

    for recipe in matches:
        recipe_id = int(recipe["id"])
        name = html.escape(str(recipe["name"]))
        category = html.escape(str(recipe["category"]))
        prep_time = html.escape(str(recipe["preparation_time"]))
        match_count = html.escape(str(recipe["match_count"]))

        matched_items = []
        for item in recipe["matched_ingredients"]:
            matched_items.append(html.escape(str(item)))
        matched_text = ", ".join(matched_items)

        all_items = []
        for item in recipe["ingredients"]:
            all_items.append(html.escape(str(item)))
        all_text = ", ".join(all_items)

        detail_params = urlencode(
            {
                "id": recipe_id,
                "ingredients": raw_input,
                "category": selected_category,
            }
        )
        detail_url = html.escape(f"/recipe?{detail_params}")

        parts.append('<article class="recipe">')
        parts.append(f"<h3>{name}</h3>")
        parts.append(f"<p><strong>Category:</strong> {category}</p>")
        parts.append(f"<p><strong>Preparation time:</strong> {prep_time} minutes</p>")
        parts.append(f"<p><strong>Matching ingredients:</strong> {match_count}</p>")
        parts.append(f"<p><strong>Matched ingredients:</strong> {matched_text}</p>")
        parts.append(f"<p><strong>All required ingredients:</strong> {all_text}</p>")
        parts.append(f'<a class="view-recipe-btn" href="{detail_url}">View Recipe</a>')
        parts.append("</article>")
        parts.append("<hr>")

    parts.append("</section>")
    return "\n".join(parts)


def build_detail_page_html(title: str, body_html: str) -> str:
    """Wrap recipe detail or error content in a styled HTML page."""
    safe_title = html.escape(title)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{safe_title} - Smart Meal Planner</title>
    <link rel="stylesheet" href="/static/style.css">
</head>
<body>
    <h1>Smart Meal Planner</h1>
    {body_html}
</body>
</html>
"""


def build_recipe_detail_html(
    recipe: dict,
    back_url: str,
    raw_input: str = "",
    selected_category: str = "All",
    status_message: str = "",
    is_success: bool = True,
    selected_date: str = "",
    selected_meal_type: str = "Breakfast",
    grocery_message: str = "",
    grocery_success: bool = True,
) -> str:
    """Build escaped HTML for a recipe's details, ingredient selection, and meal-plan form."""
    recipe_id = int(recipe["id"])
    name = html.escape(str(recipe["name"]))
    category = html.escape(str(recipe["category"]))
    prep_time = html.escape(str(recipe["preparation_time"]))
    safe_back_url = html.escape(back_url)
    safe_raw_input = html.escape(raw_input)
    safe_selected_category = html.escape(selected_category)
    safe_date = html.escape(selected_date)
    back_label = "Back to Search Results" if raw_input else "Back to Search"

    ingredient_items = []
    for item in recipe["ingredients"]:
        safe_item = html.escape(str(item))
        ingredient_items.append(
            f'<li><label class="ingredient-check"><input type="checkbox" name="selected_ingredients" value="{safe_item}"> <span>{safe_item}</span></label></li>'
        )

    step_items = []
    for step in recipe["instructions"]:
        step_items.append(f"<li>{html.escape(str(step))}</li>")

    meal_options = []
    normalized_meal = selected_meal_type.strip().lower()
    for option in MEAL_TYPES:
        is_selected = " selected" if option.lower() == normalized_meal else ""
        safe_option = html.escape(option)
        meal_options.append(f'<option value="{safe_option}"{is_selected}>{safe_option}</option>')

    grocery_message_html = ""
    if grocery_message:
        grocery_class = "plan-success" if grocery_success else "plan-error"
        grocery_message_html = f'<p class="plan-message {grocery_class}">{html.escape(grocery_message)}</p>'

    message_html = ""
    if status_message:
        message_class = "plan-success" if is_success else "plan-error"
        safe_message = html.escape(status_message)
        message_html = f'<p class="plan-message {message_class}">{safe_message}</p>'

    body_html = f"""<article class="recipe-detail">
        <h2>{name}</h2>
        <p class="recipe-category"><strong>Category:</strong> {category}</p>
        <p><strong>Preparation time:</strong> {prep_time} minutes</p>

        <h3>Ingredients</h3>
        {grocery_message_html}
        <form class="ingredient-select-form" action="/grocery-list/add" method="POST">
            <input type="hidden" name="recipe_id" value="{recipe_id}">
            <input type="hidden" name="ingredients" value="{safe_raw_input}">
            <input type="hidden" name="category" value="{safe_selected_category}">
            <ul class="ingredient-check-list">
                {"".join(ingredient_items)}
            </ul>
            <button type="submit">Add Selected Ingredients to Grocery List</button>
        </form>

        <h3>Cooking Instructions</h3>
        <ol class="detail-steps">
            {"".join(step_items)}
        </ol>

        <section class="plan-form-section">
            <h3>Add to Meal Plan</h3>
            {message_html}
            <form class="plan-form" action="/recipe" method="POST">
                <input type="hidden" name="recipe_id" value="{recipe_id}">
                <input type="hidden" name="ingredients" value="{safe_raw_input}">
                <input type="hidden" name="category" value="{safe_selected_category}">

                <label for="meal_date">Date:</label>
                <input type="date" id="meal_date" name="meal_date" value="{safe_date}">

                <label for="meal_type">Meal Type:</label>
                <select id="meal_type" name="meal_type">
                    {"".join(meal_options)}
                </select>

                <button type="submit">Add to Meal Plan</button>
            </form>
        </section>

        <div class="page-actions">
            <a class="back-link" href="{safe_back_url}">&larr; {back_label}</a>
            <a class="nav-link" href="/grocery-list">View Grocery List</a>
        </div>
    </article>"""
    return build_detail_page_html(str(recipe["name"]), body_html)


def build_meal_plan_html(
    meal_plan: list[dict],
    status_message: str = "",
    status_kind: str = "",
) -> str:
    """Build escaped HTML for the saved meal plan list with Delete forms."""
    parts = ['<section class="meal-plan-section">', "<h2>My Meal Plan</h2>"]

    if status_message and status_kind in ("success", "error"):
        message_class = "plan-success" if status_kind == "success" else "plan-error"
        safe_message = html.escape(status_message)
        parts.append(f'<p class="plan-message {message_class}">{safe_message}</p>')

    if not meal_plan:
        parts.append('<p class="empty-plan">Your meal plan is empty.</p>')
    else:
        for entry in meal_plan:
            recipe_id = html.escape(str(entry.get("recipe_id", "")))
            recipe_name = html.escape(str(entry.get("recipe_name", "")))
            meal_date = html.escape(str(entry.get("date", "")))
            meal_type = html.escape(str(entry.get("meal_type", "")))

            parts.append('<article class="meal-plan-card">')
            parts.append('<div class="meal-plan-info">')
            parts.append(f"<h3>{recipe_name}</h3>")
            parts.append(f'<p class="meal-type-badge"><strong>Meal Type:</strong> {meal_type}</p>')
            parts.append(f"<p><strong>Date:</strong> {meal_date}</p>")
            parts.append("</div>")
            parts.append('<form class="delete-form" action="/meal-plan/delete" method="POST">')
            parts.append(f'<input type="hidden" name="recipe_id" value="{recipe_id}">')
            parts.append(f'<input type="hidden" name="meal_date" value="{meal_date}">')
            parts.append(f'<input type="hidden" name="meal_type" value="{meal_type}">')
            parts.append('<button class="delete-btn" type="submit">Delete</button>')
            parts.append("</form>")
            parts.append("</article>")

    parts.append('<div class="page-actions">')
    parts.append('<a class="back-link" href="/">&larr; Back to Homepage</a>')
    parts.append('<a class="nav-link" href="/grocery-list">Grocery List</a>')
    parts.append("</div>")
    parts.append("</section>")
    return build_detail_page_html("My Meal Plan", "\n".join(parts))


def build_grocery_list_html(
    ingredients: list[str],
    status_message: str = "",
    status_kind: str = "",
) -> str:
    """Build escaped HTML for the combined grocery list page with Delete buttons."""
    parts = ['<section class="grocery-section">', "<h2>Combined Grocery List</h2>"]

    if status_message and status_kind in ("success", "error"):
        message_class = "plan-success" if status_kind == "success" else "plan-error"
        safe_message = html.escape(status_message)
        parts.append(f'<p class="plan-message {message_class}">{safe_message}</p>')

    if not ingredients:
        parts.append(
            '<p class="empty-plan">Your grocery list is empty. Add meals to your meal plan or select ingredients from a recipe.</p>'
        )
    else:
        parts.append(f"<p>Total unique ingredients: <strong>{len(ingredients)}</strong></p>")
        parts.append('<ul class="grocery-list">')
        for item in ingredients:
            safe_item = html.escape(str(item))
            parts.append('<li class="grocery-item">')
            parts.append(f'<span class="grocery-name">{safe_item}</span>')
            parts.append('<form class="delete-form" action="/grocery-list/delete" method="POST">')
            parts.append(f'<input type="hidden" name="ingredient" value="{safe_item}">')
            parts.append('<button class="delete-btn" type="submit">Delete</button>')
            parts.append("</form>")
            parts.append("</li>")
        parts.append("</ul>")

    parts.append('<div class="page-actions">')
    parts.append('<a class="back-link" href="/">&larr; Back to Homepage</a>')
    parts.append('<a class="nav-link" href="/meal-plan">View Meal Plan</a>')
    parts.append("</div>")
    parts.append("</section>")
    return build_detail_page_html("Grocery List", "\n".join(parts))


class MealPlannerHandler(BaseHTTPRequestHandler):
    """Handles incoming HTTP requests for the Smart Meal Planner."""

    def send_bytes(self, content: bytes, content_type: str, status: int = 200) -> None:
        """Send an HTTP response with the given status code and content bytes."""
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def send_redirect(self, location: str) -> None:
        """Redirect the browser with 303 See Other after a POST request."""
        self.send_response(303)
        self.send_header("Location", location)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def render_index(self, result_html: str = "", selected_category: str = "All") -> None:
        """Load index.html, set selected category and results, and send it."""
        if not INDEX_PATH.is_file():
            self.send_error(404, "Template Not Found")
            return

        category = normalize_category(selected_category)
        template = INDEX_PATH.read_text(encoding="utf-8")
        page = template.replace("{{RESULT}}", result_html)
        page = page.replace("{{SELECTED_ALL}}", "selected" if category == "All" else "")
        page = page.replace("{{SELECTED_DIET}}", "selected" if category == "Diet" else "")
        page = page.replace("{{SELECTED_CHEAT}}", "selected" if category == "Cheat" else "")
        self.send_bytes(page.encode("utf-8"), "text/html; charset=utf-8")

    def run_search(self, raw_input: str, raw_category: str) -> None:
        """Run ingredient matching and category filtering and render index.html."""
        cleaned_input = raw_input.strip()
        selected_category = normalize_category(raw_category)
        user_ingredients = parse_ingredients_input(cleaned_input)

        if not user_ingredients:
            result_html = "<p>Please enter at least one ingredient.</p>"
        else:
            matches = find_matching_recipes(user_ingredients)
            filtered_matches = filter_recipes_by_category(matches, selected_category)
            result_html = build_results_html(cleaned_input, selected_category, filtered_matches)

        self.render_index(result_html, selected_category)

    def send_recipe_not_found(self, back_url: str, message: str = "The requested recipe could not be found.") -> None:
        """Send a styled 404 page when a recipe ID is missing or invalid."""
        safe_back_url = html.escape(back_url)
        safe_message = html.escape(message)
        error_body = f"""<section class="recipe-detail">
            <h2>Recipe Not Found</h2>
            <p class="plan-message plan-error">{safe_message}</p>
            <a class="back-link" href="{safe_back_url}">&larr; Back to Search</a>
        </section>"""
        page = build_detail_page_html("Recipe Not Found", error_body)
        self.send_bytes(page.encode("utf-8"), "text/html; charset=utf-8", status=404)

    def handle_recipe_detail(self, query_string: str) -> None:
        """Display details for one recipe ID, or return 404 if invalid/missing."""
        params = parse_qs(query_string)
        raw_id = params.get("id", [""])[0]
        raw_input = params.get("ingredients", [""])[0].strip()
        selected_category = normalize_category(params.get("category", ["All"])[0])
        back_url = build_search_url(raw_input, selected_category)

        recipe_id = parse_recipe_id(raw_id)
        recipe = get_recipe_by_id(recipe_id) if recipe_id is not None else None

        if recipe is None:
            self.send_recipe_not_found(back_url)
            return

        page = build_recipe_detail_html(
            recipe,
            back_url,
            raw_input=raw_input,
            selected_category=selected_category,
        )
        self.send_bytes(page.encode("utf-8"), "text/html; charset=utf-8")

    def handle_add_to_meal_plan(self, raw_body: str) -> None:
        """Handle POST /recipe submissions using planner.save_planned_meal()."""
        form_data = parse_qs(raw_body)
        raw_id = form_data.get("recipe_id", [""])[0]
        meal_date = form_data.get("meal_date", [""])[0].strip()
        meal_type = form_data.get("meal_type", [""])[0].strip()
        raw_input = form_data.get("ingredients", [""])[0].strip()
        selected_category = normalize_category(form_data.get("category", ["All"])[0])
        back_url = build_search_url(raw_input, selected_category)

        result = save_planned_meal(raw_id, meal_date, meal_type)

        recipe_id = parse_recipe_id(raw_id)
        recipe = get_recipe_by_id(recipe_id) if recipe_id is not None else None
        if recipe is None:
            self.send_recipe_not_found(back_url, message=result["message"])
            return

        page = build_recipe_detail_html(
            recipe,
            back_url,
            raw_input=raw_input,
            selected_category=selected_category,
            status_message=result["message"],
            is_success=result["success"],
            selected_date=meal_date,
            selected_meal_type=meal_type or "Breakfast",
        )
        self.send_bytes(page.encode("utf-8"), "text/html; charset=utf-8")

    def handle_delete_planned_meal(self, raw_body: str) -> None:
        """Handle POST /meal-plan/delete and redirect back to /meal-plan."""
        form_data = parse_qs(raw_body)
        raw_id = form_data.get("recipe_id", [""])[0]
        meal_date = form_data.get("meal_date", [""])[0].strip()
        meal_type = form_data.get("meal_type", [""])[0].strip()

        result = delete_planned_meal(raw_id, meal_date, meal_type)
        status_kind = "success" if result["success"] else "error"
        query = urlencode({"status": status_kind, "message": result["message"]})
        self.send_redirect(f"/meal-plan?{query}")

    def handle_add_extra_groceries(self, raw_body: str) -> None:
        """Handle POST /grocery-list/add from the recipe detail ingredient checkboxes."""
        form_data = parse_qs(raw_body)
        raw_id = form_data.get("recipe_id", [""])[0]
        raw_input = form_data.get("ingredients", [""])[0].strip()
        selected_category = normalize_category(form_data.get("category", ["All"])[0])
        selected_ingredients = form_data.get("selected_ingredients", [])
        back_url = build_search_url(raw_input, selected_category)

        recipe_id = parse_recipe_id(raw_id)
        recipe = get_recipe_by_id(recipe_id) if recipe_id is not None else None
        if recipe is None:
            self.send_recipe_not_found(back_url, message="Invalid recipe ID.")
            return

        result = add_extra_groceries(selected_ingredients)
        page = build_recipe_detail_html(
            recipe,
            back_url,
            raw_input=raw_input,
            selected_category=selected_category,
            grocery_message=result["message"],
            grocery_success=result["success"],
        )
        self.send_bytes(page.encode("utf-8"), "text/html; charset=utf-8")

    def handle_delete_grocery_item(self, raw_body: str) -> None:
        """Handle POST /grocery-list/delete and redirect back to /grocery-list."""
        form_data = parse_qs(raw_body)
        ingredient = form_data.get("ingredient", [""])[0].strip()

        result = delete_grocery_item(ingredient)
        status_kind = "success" if result["success"] else "error"
        query = urlencode({"status": status_kind, "message": result["message"]})
        self.send_redirect(f"/grocery-list?{query}")

    def do_GET(self) -> None:
        """Respond to GET requests from the browser."""
        if "?" in self.path:
            request_path, query_string = self.path.split("?", 1)
        else:
            request_path, query_string = self.path, ""

        if request_path in ("/", "/index.html"):
            params = parse_qs(query_string)
            if "ingredients" in params:
                raw_input = params.get("ingredients", [""])[0]
                raw_category = params.get("category", ["All"])[0]
                self.run_search(raw_input, raw_category)
            else:
                self.render_index()
        elif request_path == "/recipe":
            self.handle_recipe_detail(query_string)
        elif request_path == "/meal-plan":
            params = parse_qs(query_string)
            status_kind = params.get("status", [""])[0].strip().lower()
            status_message = params.get("message", [""])[0].strip()
            meal_plan = sort_meal_plan(load_meal_plan())
            page = build_meal_plan_html(meal_plan, status_message=status_message, status_kind=status_kind)
            self.send_bytes(page.encode("utf-8"), "text/html; charset=utf-8")
        elif request_path == "/grocery-list":
            params = parse_qs(query_string)
            status_kind = params.get("status", [""])[0].strip().lower()
            status_message = params.get("message", [""])[0].strip()
            ingredients = generate_grocery_list()
            page = build_grocery_list_html(
                ingredients,
                status_message=status_message,
                status_kind=status_kind,
            )
            self.send_bytes(page.encode("utf-8"), "text/html; charset=utf-8")
        elif request_path == "/static/style.css":
            if not CSS_PATH.is_file():
                self.send_error(404, "CSS File Not Found")
                return
            self.send_bytes(CSS_PATH.read_bytes(), "text/css; charset=utf-8")
        else:
            self.send_error(404, "Page Not Found")

    def do_POST(self) -> None:
        """Handle form submissions sent with POST."""
        request_path = self.path.split("?", 1)[0]
        content_length = int(self.headers.get("Content-Length", 0))
        raw_body = self.rfile.read(content_length).decode("utf-8", errors="replace")

        if request_path == "/":
            form_data = parse_qs(raw_body)
            raw_input = form_data.get("ingredients", [""])[0]
            raw_category = form_data.get("category", ["All"])[0]
            self.run_search(raw_input, raw_category)
        elif request_path == "/recipe":
            self.handle_add_to_meal_plan(raw_body)
        elif request_path == "/meal-plan/delete":
            self.handle_delete_planned_meal(raw_body)
        elif request_path == "/grocery-list/add":
            self.handle_add_extra_groceries(raw_body)
        elif request_path == "/grocery-list/delete":
            self.handle_delete_grocery_item(raw_body)
        else:
            self.send_error(404, "Page Not Found")


def get_server_port() -> int:
    """Read the listening port from PORT, falling back to 8000 locally."""
    return int(os.environ.get("PORT") or DEFAULT_PORT)


def run_server() -> None:
    """Start the HTTP server until interrupted with Ctrl+C."""
    port = get_server_port()
    server = HTTPServer((HOST, port), MealPlannerHandler)
    print(f"Smart Meal Planner server running on http://{HOST}:{port} (local: http://localhost:{port})")
    print("Press Ctrl+C to stop the server.")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping server...")
    finally:
        server.server_close()


if __name__ == "__main__":
    run_server()
