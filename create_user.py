import sqlite3
from getpass import getpass
from werkzeug.security import generate_password_hash

username = input("Username: ").strip()
password = getpass("Password: ")
confirmation = getpass("Confirm password: ")

if not username:
    raise SystemExit("Username cannot be empty.")

if len(password) < 12:
    raise SystemExit("Use a password with at least 12 characters.")

if password != confirmation:
    raise SystemExit("Passwords do not match.")

password_hash = generate_password_hash(password)

connection = sqlite3.connect("posts.db")

try:
    connection.execute(
        "INSERT INTO users (username, password_hash) VALUES (?, ?)",
        (username, password_hash)
    )
    connection.commit()
    print("Account created.")
except sqlite3.IntegrityError:
    print("That username already exists.")
finally:
    connection.close()
