import os
import sqlite3
from flask import Flask, render_template, request, redirect, session
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import check_password_hash

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ["TINY_SOCIAL_SECRET"]
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

csrf = CSRFProtect(app)


def get_connection():
    connection = sqlite3.connect("posts.db")
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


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

        connection = get_connection()
        connection.execute(
            "INSERT INTO posts (content, author_id) VALUES (?, ?)",
            (content, session["user_id"])
        )
        connection.commit()
        connection.close()

        return redirect("/")

    connection = get_connection()
    posts = connection.execute("""
        SELECT posts.content, posts.created_at, users.username,
               posts.id, posts.author_id
        FROM posts
        LEFT JOIN users ON posts.author_id = users.id
        ORDER BY posts.id DESC
    """).fetchall()
    connection.close()

    return render_template("index.html", posts=posts)


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        connection = get_connection()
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

@app.route("/posts/<int:post_id>/delete", methods=["POST"])
def delete_post(post_id):
    if "user_id" not in session:
        return redirect("/login")

    connection = get_connection()
    result = connection.execute(
        "DELETE FROM posts WHERE id = ? AND author_id = ?",
        (post_id, session["user_id"])
    )
    deleted = result.rowcount
    connection.commit()
    connection.close()

    if deleted == 0:
        return "Post not found or you cannot delete it.", 404

    return redirect("/")
