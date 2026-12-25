"""Chapter 02: intentionally abandon a partial update, then commit a full one."""

from seekdb_course.runtime import open_lab


def balances(cursor):
    cursor.execute("SELECT id, balance FROM accounts ORDER BY id")
    return cursor.fetchall()


def main():
    with open_lab("lab02") as db:
        print(f"Data directory: {db.directory}", flush=True)
        with db.connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "CREATE TABLE accounts (id INT PRIMARY KEY, balance INT NOT NULL)"
                )
                cursor.execute("INSERT INTO accounts VALUES (1, 100), (2, 50)")
                print("Initial:", balances(cursor))

                connection.begin()
                try:
                    cursor.execute("UPDATE accounts SET balance = balance - 30 WHERE id = 1")
                    print("Inside transaction, only first update:", balances(cursor))
                    # This rollback deliberately models failure before the second update.
                finally:
                    connection.rollback()
                after_rollback = balances(cursor)
                print("After rollback:", after_rollback)
                if after_rollback != ((1, 100), (2, 50)):
                    raise RuntimeError("Rollback failed to restore the original balances.")

                connection.begin()
                try:
                    cursor.execute("UPDATE accounts SET balance = balance - 30 WHERE id = 1")
                    cursor.execute("UPDATE accounts SET balance = balance + 30 WHERE id = 2")
                    connection.commit()
                except Exception:
                    connection.rollback()
                    raise
                after_commit = balances(cursor)
                print("After commit:", after_commit)
                if after_commit != ((1, 70), (2, 80)):
                    raise RuntimeError("Committed balances differ from the expected values.")
                print("PASS: rollback and commit have different, verified outcomes.")


if __name__ == "__main__":
    main()
