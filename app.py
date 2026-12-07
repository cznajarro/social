import sqlite3
from flask import Flask, render_template, request, redirect

app = Flask(__name__)

@app.route("/", methods=["GET", "POST"])
def index():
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

@app.route("/login")
def login():
    return render_template("login.html")
