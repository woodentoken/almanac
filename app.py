import os
import re
import tomllib
from itertools import groupby
from pathlib import Path

import psycopg2
from datetime import datetime
from dotenv import load_dotenv
import requests

from flask import (
    Flask,
    flash,
    redirect,
    render_template,
    request,
    url_for,
    abort,
    send_from_directory,
    make_response,
)
from flask_sqlalchemy import SQLAlchemy
from flask_mail import Mail, Message
import markdown
from werkzeug.utils import secure_filename

GOOGLE_WEBAPP_URL = "https://script.google.com/macros/s/AKfycbz4WU-9_xsTaQ4XwMyn6JuZF8SpskYg9L8o4xmPKjTxlV9Yowcx0DV5ULwlrJ_Mmh0_AQ/exec"
SECRET_TOKEN = "goldbug"

POEMS_DIR = Path(__file__).parent / "poems"

app = Flask(__name__)

load_dotenv()  # This loads variables from .env in dev only

app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "fallback-dev-secret")
app.config["UPLOAD_FOLDER"] = "static/uploads"

# Always enable Jinja auto-reload in development
if os.environ.get("FLASK_ENV") == "development":
    print("loaded .env - running in development mode with live reload enabled.")
    app.config["TEMPLATES_AUTO_RELOAD"] = True
    app.jinja_env.auto_reload = True
    USE_LIVERELOAD = True
else:
    USE_LIVERELOAD = False


@app.route("/submit-email", methods=["POST"])
def submit_email():
    email = request.form.get("email")

    # Send to Google Sheets
    res = requests.post(GOOGLE_WEBAPP_URL, json={"email": email, "token": SECRET_TOKEN})

    if res.ok:
        flash("your email was saved.")
    else:
        flash("oops, something went wrong.")

    return redirect("/contact")  # or render_template(...)


# --- Static file caching ---
@app.route("/static/<path:filename>")
def static_files(filename):
    response = make_response(send_from_directory("static", filename))
    print(f"Serving static file: {filename}")
    # Cache for 1 year
    response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    return response


# --- Routes ---
@app.route("/")
def splash():
    return render_template("splash.html")


@app.route("/series")
def series():
    return render_template("series.html")


@app.route("/series/japan")
def series_japan():
    return render_template("series_japan.html")


@app.route("/series/westing")
def series_westing():
    return render_template("series_westing.html")


@app.route("/series/black_white")
def series_black_white():
    return render_template("series_black_white.html")


@app.route("/portfolio")
def portfolio():
    return render_template("portfolio.html")


@app.route("/contact")
def contact():
    return render_template("contact.html")


@app.route("/about")
def about():
    return render_template("about.html")


@app.route("/blog")
def blog_index():
    # List all .md files and extract slugs
    posts = []
    for filename in os.listdir(BLOG_DIR):
        if filename.endswith(".md"):
            slug = filename[:-3]  # Remove ".md"
            title = slug.replace("-", " ").title()
            posts.append({"slug": slug, "title": title})

    return render_template("blog_index.html", posts=posts)


@app.route("/blog/<slug>")
def blog_post(slug):
    md_path = os.path.join(BLOG_DIR, f"{slug}.md")
    if not os.path.exists(md_path):
        abort(404)

    with open(md_path, "r", encoding="utf-8") as f:
        md_content = f.read()
        html = markdown.markdown(md_content, extensions=["fenced_code", "codehilite"])

    return render_template(
        "post.html", content=html, title=slug.replace("-", " ").title()
    )


# --- Poems ---
def load_poems():
    """Read poems/*.md (TOML front matter between +++ lines), newest first."""
    poems = []
    for path in POEMS_DIR.glob("*.md"):
        _, front_matter, body = path.read_text(encoding="utf-8").split("+++\n", 2)
        meta = tomllib.loads(front_matter)
        poems.append(
            {
                "slug": path.stem,
                "title": meta["title"],
                "date": meta["date"],
                "body": body,
            }
        )
    poems.sort(key=lambda p: p["title"])
    poems.sort(key=lambda p: p["date"], reverse=True)
    return poems


def render_poem(body):
    # Poems end lines with a backslash to force a line break, which
    # python-markdown only understands as two trailing spaces.
    body = re.sub(r"\\$", "  ", body, flags=re.MULTILINE)
    return markdown.markdown(body, extensions=["smarty"])


@app.route("/poems")
def poems_index():
    years = [
        (year, list(poems))
        for year, poems in groupby(load_poems(), key=lambda p: p["date"].year)
    ]
    return render_template("poems.html", years=years)


@app.route("/poems/<slug>")
def poem(slug):
    for p in load_poems():
        if p["slug"] == slug:
            return render_template("poem.html", poem=p, content=render_poem(p["body"]))
    abort(404)


# --- Run server ---
if __name__ == "__main__":
    if USE_LIVERELOAD:
        from livereload import Server

        server = Server(app.wsgi_app)
        server.watch("templates/**/*.html")
        server.watch("poems/*.md")
        server.watch("static/css/**/*.css")
        server.watch("static/js/**/*.js")
        server.serve(port=5500)
    else:
        app.run(host="0.0.0.0", port=8000)  # Or use gunicorn in production
