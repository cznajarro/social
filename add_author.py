import sqlite3

connection = sqlite3.connect("posts.db")

columns = connection.execute("PRAGMA table_info(posts)").fetchall()
column_names = [column[1] for column in columns]

if "author_id" not in column_names:
    connection.execute(
        "ALTER TABLE posts ADD COLUMN author_id INTEGER REFERENCES users(id)"
    )
    connection.commit()
    print("Author column added.")
else:
    print("Author column already exists.")

connection.close()
