"""Chapter 04: exact search vs HNSW approximate search, Recall@K and EXPLAIN."""

from __future__ import annotations

import json
import math
import random
import statistics
import time

from seekdb_course.runtime import open_lab


def generate_dataset(n: int = 2000, dim: int = 64, queries: int = 30, seed: int = 42):
    rng = random.Random(seed)
    vectors = [[round(rng.random(), 4) for _ in range(dim)] for _ in range(n)]
    query_vectors = [[round(rng.random(), 4) for _ in range(dim)] for _ in range(queries)]
    return vectors, query_vectors


def create_vector_table(cursor, table: str, dim: int, *, ef_search: int = 64, sync_mode: str = "immediate"):
    cursor.execute(
        f"""
        CREATE TABLE {table} (
            id INT PRIMARY KEY,
            owner VARCHAR(32) NOT NULL,
            archived BOOLEAN NOT NULL DEFAULT FALSE,
            vec VECTOR({dim}),
            VECTOR INDEX idx_{table} (vec) WITH (
                distance = l2,
                type = hnsw,
                lib = vsag,
                m = 16,
                ef_construction = 200,
                ef_search = {ef_search},
                sync_mode = {sync_mode}
            )
        ) ORGANIZATION = HEAP
        """
    )


def insert_vectors(cursor, table: str, vectors, owner: str = "alice", archived: bool = False):
    cursor.executemany(
        f"INSERT INTO {table} (id, owner, archived, vec) VALUES (%s, %s, %s, %s)",
        [(index + 1, owner, archived, json.dumps(vector)) for index, vector in enumerate(vectors)],
    )


def exact_topk(cursor, table: str, query, k: int, owner: str | None = None) -> list[int]:
    if owner is None:
        cursor.execute(
            f"SELECT id FROM {table} WHERE archived = FALSE "
            f"ORDER BY l2_distance(vec, %s), id LIMIT %s",
            (json.dumps(query), k),
        )
    else:
        cursor.execute(
            f"SELECT id FROM {table} WHERE owner = %s AND archived = FALSE "
            f"ORDER BY l2_distance(vec, %s), id LIMIT %s",
            (owner, json.dumps(query), k),
        )
    return [row[0] for row in cursor.fetchall()]


def approx_topk(cursor, table: str, query, k: int, owner: str | None = None) -> list[int]:
    if owner is None:
        cursor.execute(
            f"SELECT id FROM {table} ORDER BY l2_distance(vec, %s) APPROXIMATE LIMIT %s",
            (json.dumps(query), k),
        )
    else:
        cursor.execute(
            f"SELECT id FROM {table} WHERE owner = %s AND archived = FALSE "
            f"ORDER BY l2_distance(vec, %s) APPROXIMATE LIMIT %s",
            (owner, json.dumps(query), k),
        )
    return [row[0] for row in cursor.fetchall()]


def recall_at_k(approx: list[int], truth: list[int], k: int) -> float:
    return len(set(approx[:k]) & set(truth[:k])) / k


def explain_lines(cursor, sql: str, params=None) -> str:
    cursor.execute("EXPLAIN " + sql, params)
    return "\n".join(row[0] for row in cursor.fetchall())


def python_topk(vectors, query, k: int) -> list[int]:
    scored = sorted(
        range(1, len(vectors) + 1),
        key=lambda index: (math.dist(vectors[index - 1], query), index),
    )
    return scored[:k]


def run_lab():
    vectors, queries = generate_dataset(n=2000, dim=64, queries=30)
    k = 10
    with open_lab("lab04") as db:
        print(f"Data directory: {db.directory}", flush=True)
        results = {}
        with db.connection() as connection:
            with connection.cursor() as cursor:
                for ef in (8, 64):
                    table = f"vectors_ef{ef}"
                    create_vector_table(cursor, table, dim=64, ef_search=ef)
                    insert_vectors(cursor, table, vectors)
                    latencies = []
                    recalls = []
                    for query in queries:
                        truth = python_topk(vectors, query, k)
                        started = time.perf_counter()
                        approx = approx_topk(cursor, table, query, k)
                        latencies.append((time.perf_counter() - started) * 1000)
                        recalls.append(recall_at_k(approx, truth, k))
                    latencies.sort()
                    results[ef] = {
                        "recall": sum(recalls) / len(recalls),
                        "p50_ms": statistics.median(latencies),
                        "p95_ms": latencies[max(0, int(len(latencies) * 0.95) - 1)],
                    }
                    print(
                        f"ef_search={ef}: Recall@{k}={results[ef]['recall']:.4f}, "
                        f"p50={results[ef]['p50_ms']:.3f}ms, p95={results[ef]['p95_ms']:.3f}ms",
                        flush=True,
                    )

                approx_plan = explain_lines(
                    cursor,
                    "SELECT id FROM vectors_ef64 ORDER BY l2_distance(vec, %s) APPROXIMATE LIMIT %s",
                    (json.dumps(queries[0]), k),
                )
                exact_plan = explain_lines(
                    cursor,
                    "SELECT id FROM vectors_ef64 ORDER BY l2_distance(vec, %s) LIMIT %s",
                    (json.dumps(queries[0]), k),
                )
                print("APPROXIMATE plan contains VECTOR INDEX SCAN:", "VECTOR INDEX SCAN" in approx_plan)
                print("exact plan contains TABLE FULL SCAN:", "TABLE FULL SCAN" in exact_plan)

                # Filtered approximate search must not return other owners' rows.
                cursor.execute(
                    """
                    CREATE TABLE vectors_filter (
                        id INT PRIMARY KEY,
                        owner VARCHAR(32) NOT NULL,
                        archived BOOLEAN NOT NULL DEFAULT FALSE,
                        vec VECTOR(4),
                        VECTOR INDEX idx_vectors_filter (vec) WITH (
                            distance = l2, type = hnsw, lib = vsag, sync_mode = immediate
                        )
                    ) ORGANIZATION = HEAP
                    """
                )
                cursor.executemany(
                    "INSERT INTO vectors_filter VALUES (%s, %s, %s, %s)",
                    [
                        (1, "alice", False, json.dumps([1.0, 0.0, 0.0, 0.0])),
                        (2, "bob", False, json.dumps([1.0, 0.0, 0.0, 0.0])),
                        (3, "alice", True, json.dumps([1.0, 0.0, 0.0, 0.0])),
                        (4, "alice", False, json.dumps([0.0, 1.0, 0.0, 0.0])),
                    ],
                )
                filtered = approx_topk(cursor, "vectors_filter", [1.0, 0.0, 0.0, 0.0], 5, owner="alice")
                print("filtered approximate ids (expect only 1, 4):", filtered)
                if not set(filtered).issubset({1, 4}):
                    raise RuntimeError(f"Filtered approximate search leaked rows: {filtered}")

                if "VECTOR INDEX SCAN" not in approx_plan:
                    raise RuntimeError("APPROXIMATE query did not use the vector index")
                if "TABLE FULL SCAN" not in exact_plan:
                    raise RuntimeError("Exact query unexpectedly skipped the full scan")
                if results[64]["recall"] < 0.8:
                    raise RuntimeError(f"Recall too low: {results[64]['recall']}")
        print("PASS: HNSW approximate search used the vector index, Recall@10 was measured, filters held.")
        return results


if __name__ == "__main__":
    run_lab()
