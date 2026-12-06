import sqlite3

connection = sqlite3.connect("posts.db")

connection.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY,
        username TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        avatar_filename TEXT
	author_id INTEGER REFERENCES users(id),
    )
""")

connection.commit()
connection.close()
