import html
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs

from planner import find_matching_recipes

HOST = "localhost"
PORT = 8000

# Resolve paths relative to this file so the server works from any directory.
BASE_DIR = Path(__file__).resolve().parent
INDEX_PATH = BASE_DIR / "templates" / "index.html"
CSS_PATH = BASE_DIR / "static" / "style.css"


def parse_ingredients_input(raw_text: str) -> list[str]:
    """Split comma-separated ingredient text into a clean list."""
    ingredients = []
    for item in raw_text.split(","):
        cleaned = item.strip()
        if cleaned:
            ingredients.append(cleaned)
    return ingredients


def build_results_html(raw_input: str, matches: list[dict]) -> str:
    """Convert matched recipes into escaped HTML for the page."""
    safe_input = html.escape(raw_input)
    parts = [f'<section class="results">', f"<p><strong>Your ingredients:</strong> {safe_input}</p>"]

    if not matches:
        parts.append("<p>No matching recipes found. Try entering different ingredients.</p>")
        parts.append("</section>")
        return "\n".join(parts)

    parts.append(f"<h2>Matching Recipes ({len(matches)})</h2>")

    for recipe in matches:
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

        parts.append('<article class="recipe">')
        parts.append(f"<h3>{name}</h3>")
        parts.append(f"<p><strong>Category:</strong> {category}</p>")
        parts.append(f"<p><strong>Preparation time:</strong> {prep_time} minutes</p>")
        parts.append(f"<p><strong>Matching ingredients:</strong> {match_count}</p>")
        parts.append(f"<p><strong>Matched ingredients:</strong> {matched_text}</p>")
        parts.append(f"<p><strong>All required ingredients:</strong> {all_text}</p>")
        parts.append("</article>")
        parts.append("<hr>")

    parts.append("</section>")
    return "\n".join(parts)


class MealPlannerHandler(BaseHTTPRequestHandler):
    """Handles incoming HTTP requests for the Smart Meal Planner."""

    def send_bytes(self, content: bytes, content_type: str) -> None:
        """Send a 200 OK response with the given content bytes."""
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def render_index(self, result_html: str = "") -> None:
        """Load index.html, insert any result HTML, and send it to the browser."""
        if not INDEX_PATH.is_file():
            self.send_error(404, "Template Not Found")
            return

        template = INDEX_PATH.read_text(encoding="utf-8")
        page = template.replace("{{RESULT}}", result_html)
        self.send_bytes(page.encode("utf-8"), "text/html; charset=utf-8")

    def do_GET(self) -> None:
        """Respond to GET requests from the browser."""
        request_path = self.path.split("?", 1)[0]

        if request_path in ("/", "/index.html"):
            self.render_index()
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
        if request_path != "/":
            self.send_error(404, "Page Not Found")
            return

        content_length = int(self.headers.get("Content-Length", 0))
        raw_body = self.rfile.read(content_length).decode("utf-8", errors="replace")

        form_data = parse_qs(raw_body)
        raw_input = form_data.get("ingredients", [""])[0].strip()
        user_ingredients = parse_ingredients_input(raw_input)

        if not user_ingredients:
            result_html = "<p>Please enter at least one ingredient.</p>"
        else:
            matches = find_matching_recipes(user_ingredients)
            result_html = build_results_html(raw_input, matches)

        self.render_index(result_html)


def run_server() -> None:
    """Start the local HTTP server until interrupted with Ctrl+C."""
    server = HTTPServer((HOST, PORT), MealPlannerHandler)
    print(f"Smart Meal Planner server running at http://{HOST}:{PORT}")
    print("Press Ctrl+C to stop the server.")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping server...")
    finally:
        server.server_close()


if __name__ == "__main__":
    run_server()
