"""Chapter 10: Fork Table / Fork Database, DIFF TABLE and MERGE TABLE."""

from __future__ import annotations

from seekdb_course.runtime import open_lab


def create_base_table(cursor, table: str):
    cursor.execute(
        f"CREATE TABLE {table} (id INT PRIMARY KEY, name VARCHAR(20), score INT)"
    )
    cursor.execute(
        f"INSERT INTO {table} VALUES (1, 'Alice', 80), (2, 'Bob', 90), (3, 'Charlie', 70)"
    )


def rows(cursor, table: str):
    cursor.execute(f"SELECT id, name, score FROM {table} ORDER BY id")
    return cursor.fetchall()


def run_lab():
    with open_lab("lab10") as db:
        print(f"Data directory: {db.directory}", flush=True)
        with db.connection() as connection:
            with connection.cursor() as cursor:
                # --- Fork Table + DIFF + MERGE THEIRS ---
                create_base_table(cursor, "branch_current")
                cursor.execute("FORK TABLE branch_current TO branch_incoming")
                cursor.execute("UPDATE branch_incoming SET score = 85 WHERE id = 1")
                cursor.execute("DELETE FROM branch_incoming WHERE id = 2")
                cursor.execute("INSERT INTO branch_incoming VALUES (4, 'David', 95)")

                current_before = rows(cursor, "branch_current")
                print("source after branch edits (must be unchanged):", current_before)
                if current_before != ((1, "Alice", 80), (2, "Bob", 90), (3, "Charlie", 70)):
                    raise RuntimeError("Fork isolation failed")

                cursor.execute("DIFF TABLE branch_incoming AGAINST branch_current")
                diff = cursor.fetchall()
                print("DIFF rows:", diff)
                diff_ids = sorted({row[2] for row in diff})
                if diff_ids != [1, 2, 4]:
                    raise RuntimeError(f"Unexpected DIFF ids: {diff_ids}")

                cursor.execute("MERGE TABLE branch_incoming INTO branch_current STRATEGY THEIRS")
                merged = rows(cursor, "branch_current")
                print("after MERGE THEIRS:", merged)
                if merged != ((1, "Alice", 85), (2, "Bob", 90), (3, "Charlie", 70), (4, "David", 95)):
                    raise RuntimeError(f"Unexpected merge result: {merged}")

                # --- MERGE OURS keeps current conflict value ---
                create_base_table(cursor, "branch_ours")
                cursor.execute("FORK TABLE branch_ours TO branch_ours_inc")
                cursor.execute("UPDATE branch_ours_inc SET score = 85 WHERE id = 1")
                cursor.execute("MERGE TABLE branch_ours_inc INTO branch_ours STRATEGY OURS")
                ours = rows(cursor, "branch_ours")
                print("after MERGE OURS:", ours)
                if ours[0] != (1, "Alice", 80):
                    raise RuntimeError("OURS did not keep current value")

                # --- MERGE FAIL raises on conflict and rolls back ---
                create_base_table(cursor, "branch_fail")
                cursor.execute("FORK TABLE branch_fail TO branch_fail_inc")
                cursor.execute("UPDATE branch_fail_inc SET score = 85 WHERE id = 1")
                try:
                    cursor.execute("MERGE TABLE branch_fail_inc INTO branch_fail STRATEGY FAIL")
                except Exception as exc:
                    print("MERGE FAIL rejected conflict:", type(exc).__name__)
                    cursor.execute("ROLLBACK")
                else:
                    raise RuntimeError("MERGE FAIL should reject conflicts")
                if rows(cursor, "branch_fail")[0] != (1, "Alice", 80):
                    raise RuntimeError("MERGE FAIL did not roll back")

                # --- Fork Database ---
                cursor.execute("DROP DATABASE IF EXISTS db_src")
                cursor.execute("DROP DATABASE IF EXISTS db_fork")
                cursor.execute("CREATE DATABASE db_src")
                cursor.execute("USE db_src")
                cursor.execute("CREATE TABLE t1 (c1 INT PRIMARY KEY, c2 INT)")
                cursor.execute("INSERT INTO t1 VALUES (1, 10)")
                cursor.execute("FORK DATABASE db_src TO db_fork")
                cursor.execute("USE db_fork")
                cursor.execute("SELECT c1, c2 FROM t1")
                fork_rows = cursor.fetchall()
                cursor.execute("INSERT INTO t1 VALUES (2, 200)")
                cursor.execute("USE db_src")
                cursor.execute("SELECT c1, c2 FROM t1")
                src_rows = cursor.fetchall()
                cursor.execute("USE test")
                print("db_fork initial:", fork_rows, "db_src after fork write:", src_rows)
                if fork_rows != ((1, 10),) or src_rows != ((1, 10),):
                    raise RuntimeError("Fork Database isolation failed")

                # --- Documented limitation: target must not exist ---
                try:
                    cursor.execute("FORK DATABASE db_src TO db_fork")
                except Exception as exc:
                    print("FORK to existing database rejected:", type(exc).__name__)
                else:
                    raise RuntimeError("Fork to existing database should fail")
        print("PASS: Fork/DIFF/MERGE and Fork Database isolation were verified.")
        return {"merged": merged, "ours": ours}


if __name__ == "__main__":
    run_lab()
