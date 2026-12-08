import sqlite3

connection = sqlite3.connect("posts.db")

columns = connection.execute("PRAGMA table_info(users)").fetchall()
column_names = [column[1] for column in columns]

if "avatar_filename" not in column_names:
    connection.execute(
        "ALTER TABLE users ADD COLUMN avatar_filename TEXT"
    )
    connection.commit()
    print("Avatar column added.")
else:
    print("Avatar column already exists.")

connection.close()
