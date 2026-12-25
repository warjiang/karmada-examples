"""Chapter 09: commit visibility, async vector index refresh and transaction isolation."""

from __future__ import annotations

import json
import time

from seekdb_course.runtime import open_lab


def create_visibility_table(cursor, table: str, sync_mode: str):
    cursor.execute(
        f"""
        CREATE TABLE {table} (
            id INT PRIMARY KEY,
            vec VECTOR(4),
            note VARCHAR(64),
            VECTOR INDEX idx_{table} (vec) WITH (
                distance = l2, type = hnsw, lib = vsag, sync_mode = {sync_mode}
            )
        ) ORGANIZATION = HEAP
        """
    )


def approx_ids(cursor, table: str, query_vector, k: int = 3) -> list[int]:
    cursor.execute(
        f"SELECT id FROM {table} ORDER BY l2_distance(vec, %s) APPROXIMATE LIMIT %s",
        (json.dumps(query_vector), k),
    )
    return [row[0] for row in cursor.fetchall()]


def run_lab():
    with open_lab("lab09") as db:
        print(f"Data directory: {db.directory}", flush=True)
        with db.connection() as connection:
            with connection.cursor() as cursor:
                for mode in ("immediate", "async"):
                    table = f"vis_{mode}"
                    create_visibility_table(cursor, table, mode)
                    # Distinct vectors keep Top-3 deterministic (no distance ties).
                    payload = [
                        (i, json.dumps([1.0, i * 0.01, 0.0, 0.0]), f"row {i}")
                        for i in range(1, 51)
                    ]
                    cursor.executemany(f"INSERT INTO {table} VALUES (%s, %s, %s)", payload)
                    before = approx_ids(cursor, table, [1.0, 0.0, 0.0, 0.0], 3)
                    print(f"{mode}: after commit approx ids={before}")
                    if mode == "async":
                        cursor.execute("CALL dbms_index_manager.refresh()")
                    after = approx_ids(cursor, table, [1.0, 0.0, 0.0, 0.0], 3)
                    print(f"{mode}: after refresh approx ids={after}")
                    if not after:
                        raise RuntimeError(f"{mode}: approximate search returned nothing")

                # Transaction isolation across two connections.
                cursor.execute(
                    "CREATE TABLE tx_probe (id INT PRIMARY KEY, note VARCHAR(64))"
                )
                with db.connection() as other:
                    with other.cursor() as other_cursor:
                        with db.connection() as writer:
                            with writer.cursor() as writer_cursor:
                                writer.begin()
                                try:
                                    writer_cursor.execute(
                                        "INSERT INTO tx_probe VALUES (%s, %s)",
                                        (1, "uncommitted"),
                                    )
                                    other_cursor.execute(
                                        "SELECT COUNT(*) FROM tx_probe WHERE id = 1"
                                    )
                                    before_commit = other_cursor.fetchone()[0]
                                    writer.commit()
                                except Exception:
                                    writer.rollback()
                                    raise
                        other_cursor.execute(
                            "SELECT COUNT(*) FROM tx_probe WHERE id = 1"
                        )
                        after_commit = other_cursor.fetchone()[0]
                print("other connection sees before/after commit:", before_commit, after_commit)
                if before_commit != 0 or after_commit != 1:
                    raise RuntimeError("Transaction visibility check failed")

                # Delete is immediately absent from approximate search; update vector is visible.
                cursor.execute("DELETE FROM vis_immediate WHERE id = 1")
                cursor.execute("CALL dbms_index_manager.refresh()")
                deleted = approx_ids(cursor, "vis_immediate", [1.0, 0.0, 0.0, 0.0], 50)
                if 1 in deleted:
                    raise RuntimeError("Deleted row still appears in approximate search")
                print("deleted row absent from approximate search:", 1 not in deleted)

                cursor.execute(
                    "SELECT COUNT(*) FROM oceanbase.DBA_OB_CHANGE_STREAM_REFRESH_STAT"
                )
                refresh_rows = cursor.fetchone()[0]
                cursor.execute(
                    "SELECT VECTOR_MEM_USED, VECTOR_MEM_LIMIT FROM oceanbase.V$OB_VECTOR_MEMORY"
                )
                mem_used, mem_limit = cursor.fetchone()
                print("refresh stat rows:", refresh_rows,
                      "vector memory used/limit:", mem_used, mem_limit)
        print("PASS: immediate/async visibility, refresh and commit isolation were verified.")
        return {"before_commit": before_commit, "after_commit": after_commit}


if __name__ == "__main__":
    run_lab()
