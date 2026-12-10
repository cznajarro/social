import os
import sqlite3
from pathlib import Path
from uuid import uuid4

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    session,
    send_from_directory,
)
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import check_password_hash, generate_password_hash
from PIL import Image, ImageOps, UnidentifiedImageError


app = Flask(__name__)

app.config["SECRET_KEY"] = os.environ["TINY_SOCIAL_SECRET"]
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024

csrf = CSRFProtect(app)

avatar_folder = Path(app.instance_path) / "avatars"
avatar_folder.mkdir(parents=True, exist_ok=True)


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
               posts.id, posts.author_id, users.avatar_filename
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


@app.route("/change-password", methods=["GET", "POST"])
def change_password():
    if "user_id" not in session:
        return redirect("/login")

    if request.method == "POST":
        current_password = request.form.get("current_password", "")
        new_password = request.form.get("new_password", "")
        confirmation = request.form.get("confirmation", "")

        connection = get_connection()
        user = connection.execute(
            "SELECT password_hash FROM users WHERE id = ?",
            (session["user_id"],)
        ).fetchone()
        connection.close()

        if user is None:
            session.clear()
            return redirect("/login")

        if not check_password_hash(user[0], current_password):
            return "Current password is incorrect.", 400

        if len(new_password) < 12:
            return "New password must have at least 12 characters.", 400

        if new_password != confirmation:
            return "New passwords do not match.", 400

        password_hash = generate_password_hash(new_password)

        connection = get_connection()
        connection.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (password_hash, session["user_id"])
        )
        connection.commit()
        connection.close()

        session.clear()
        return redirect("/login")

    return render_template("change_password.html")


@app.route("/users/<int:user_id>")
def profile(user_id):
    if "user_id" not in session:
        return redirect("/login")

    connection = get_connection()
    user = connection.execute(
        "SELECT id, username, avatar_filename FROM users WHERE id = ?",
        (user_id,)
    ).fetchone()

    if user is None:
        connection.close()
        return "User not found.", 404

    posts = connection.execute(
        """
        SELECT content, created_at
        FROM posts
        WHERE author_id = ?
        ORDER BY id DESC
        """,
        (user_id,)
    ).fetchall()
    connection.close()

    return render_template("profile.html", user=user, posts=posts)


@app.route("/upload-avatar", methods=["POST"])
def upload_avatar():
    if "user_id" not in session:
        return redirect("/login")

    user_id = session["user_id"]

    connection = get_connection()
    user = connection.execute(
        "SELECT avatar_filename FROM users WHERE id = ?",
        (user_id,)
    ).fetchone()
    connection.close()

    if user is None:
        session.clear()
        return redirect("/login")

    upload = request.files.get("avatar")

    if upload is None or not upload.filename:
        return "Choose a picture first.", 400

    try:
        with Image.open(upload.stream) as image:
            if image.format not in {"JPEG", "PNG", "WEBP"}:
                return "Choose a JPEG, PNG, or WebP image.", 400

            if getattr(image, "n_frames", 1) != 1:
                return "Choose a still image, not an animation.", 400

            if image.width * image.height > 50_000_000:
                return "Choose an image with no more than 50 megapixels.", 400

            image = ImageOps.exif_transpose(image)
            image = image.convert("RGBA")

            avatar = ImageOps.fit(
                image,
                (256, 256),
                method=Image.Resampling.LANCZOS
            )
            avatar.info.clear()

    except (
        UnidentifiedImageError,
        OSError,
        ValueError,
        Image.DecompressionBombError,
    ):
        return "That image could not be processed.", 400

    filename = f"{uuid4().hex}.webp"
    destination = avatar_folder / filename

    avatar.save(destination, format="WEBP", quality=80)

    connection = get_connection()

    try:
        connection.execute(
            "UPDATE users SET avatar_filename = ? WHERE id = ?",
            (filename, user_id)
        )
        connection.commit()
    except Exception:
        connection.rollback()
        destination.unlink(missing_ok=True)
        raise
    finally:
        connection.close()

    old_filename = user[0]

    if old_filename:
        try:
            (avatar_folder / old_filename).unlink(missing_ok=True)
        except OSError:
            app.logger.warning("Could not remove the previous avatar.")

    return redirect(f"/users/{user_id}")


@app.route("/avatars/<int:user_id>")
def avatar_image(user_id):
    if "user_id" not in session:
        return redirect("/login")

    connection = get_connection()
    user = connection.execute(
        "SELECT avatar_filename FROM users WHERE id = ?",
        (user_id,)
    ).fetchone()
    connection.close()

    if user is None or not user[0]:
        return "Profile picture not found.", 404

    response = send_from_directory(avatar_folder, user[0])
    response.headers["Cache-Control"] = "no-store"

    return response


@app.errorhandler(413)
def upload_too_large(error):
    return "Upload is too large. Choose a smaller image (under 25 MiB).", 413
