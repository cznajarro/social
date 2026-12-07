import os
import sqlite3
from flask import Flask, render_template, request, redirect, session
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import check_password_hash

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ["TINY_SOCIAL_SECRET"]
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

csrf = CSRFProtect(app)


@app.route("/", methods=["GET", "POST"])
def index():
    if "user_id" not in session:
        return redirect("/login")

    if request.method == "POST":
        content = request.form.get("content", "").strip()

        if not content:
            return "Post cannot be empty.", 400

        if len(content) > 200:
            return "Post cannot exceed 200 characters.", 400

        connection = sqlite3.connect("posts.db")
        connection.execute(
            "INSERT INTO posts (content) VALUES (?)",
            (content,)
        )
        connection.commit()
        connection.close()

        return redirect("/")

    connection = sqlite3.connect("posts.db")
    posts = connection.execute(
        "SELECT content, created_at FROM posts ORDER BY id DESC"
    ).fetchall()
    connection.close()

    return render_template("index.html", posts=posts)


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        connection = sqlite3.connect("posts.db")
        user = connection.execute(
            "SELECT id, password_hash FROM users WHERE username = ?",
            (username,)
        ).fetchone()
        connection.close()

        if user is None:
            return "Incorrect username or password.", 401

        if not check_password_hash(user[1], password):
            return "Incorrect username or password.", 401

        session.clear()
        session["user_id"] = user[0]
        return redirect("/")

    return render_template("login.html")


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect("/login")
