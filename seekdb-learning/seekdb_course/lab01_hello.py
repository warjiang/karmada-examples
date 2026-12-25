"""Chapter 01: runtime -> connection -> SQL -> rows -> graceful shutdown."""

from importlib.metadata import version

from seekdb_course.runtime import open_lab


def main():
    print(f"Python binding: pylibseekdb {version('pylibseekdb')}", flush=True)
    with open_lab("lab01") as db:
        print(f"Data directory: {db.directory}", flush=True)
        with db.connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT VERSION(), DATABASE()")
                print("Engine version and database:", cursor.fetchone())
                cursor.execute("""
                    CREATE TABLE first_notes (
                        id INT PRIMARY KEY,
                        title VARCHAR(200) NOT NULL
                    )
                """)
                # Values go in parameters, never concatenated into SQL.
                cursor.execute(
                    "INSERT INTO first_notes (id, title) VALUES (%s, %s)",
                    (1, "我的第一条 seekdb 笔记"),
                )
                cursor.execute("SELECT id, title FROM first_notes ORDER BY id")
                rows = cursor.fetchall()
                print("Query result:", rows)
                if rows != ((1, "我的第一条 seekdb 笔记"),):
                    raise RuntimeError(f"Unexpected round-trip result: {rows!r}")
                print("PASS: Chinese text round-trips correctly.")
    print("Connection and local runtime have been closed.")


if __name__ == "__main__":
    main()
