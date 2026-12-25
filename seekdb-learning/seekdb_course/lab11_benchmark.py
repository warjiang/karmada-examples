"""Chapter 11: execution plans and a small, reproducible benchmark."""

from __future__ import annotations

import json
import math
import platform
import statistics
import sys
import time

from seekdb_course.lab04_hnsw import (
    approx_topk,
    create_vector_table,
    exact_topk,
    explain_lines,
    generate_dataset,
    insert_vectors,
    python_topk,
    recall_at_k,
)
from seekdb_course.runtime import open_lab


def percentile(sorted_values, fraction: float) -> float:
    if not sorted_values:
        return 0.0
    index = max(0, min(len(sorted_values) - 1, math.ceil(len(sorted_values) * fraction) - 1))
    return sorted_values[index]


def measure(cursor, table: str, query_vectors, k: int, *, approximate: bool):
    latencies = []
    recalls = []
    for query in query_vectors:
        started = time.perf_counter()
        if approximate:
            ids = approx_topk(cursor, table, query, k)
        else:
            ids = exact_topk(cursor, table, query, k)
        latencies.append((time.perf_counter() - started) * 1000)
        recalls.append(ids)
    latencies.sort()
    return {
        "p50_ms": statistics.median(latencies),
        "p95_ms": percentile(latencies, 0.95),
        "p99_ms": percentile(latencies, 0.99),
        "latencies_ms": latencies,
        "results": recalls,
    }


def run_benchmark(db, *, n: int = 2000, dim: int = 64, query_count: int = 30,
                  k: int = 10, seed: int = 42, table_prefix: str = "bench"):
    vectors, queries = generate_dataset(n=n, dim=dim, queries=query_count, seed=seed)
    truths = [python_topk(vectors, query, k) for query in queries]
    report = {
        "environment": {
            "platform": platform.platform(),
            "python": sys.version.split()[0],
            "engine_version": None,
            "n": n,
            "dim": dim,
            "queries": query_count,
            "k": k,
            "seed": seed,
        },
        "configs": {},
    }
    with db.connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT VERSION()")
            report["environment"]["engine_version"] = cursor.fetchone()[0]
            exact_table = f"{table_prefix}_exact"
            approx_table = f"{table_prefix}_hnsw"
            create_vector_table(cursor, exact_table, dim=dim, ef_search=64)
            create_vector_table(cursor, approx_table, dim=dim, ef_search=64)
            insert_vectors(cursor, exact_table, vectors)
            insert_vectors(cursor, approx_table, vectors)

            for name, table, approximate in (
                ("exact_full_scan", exact_table, False),
                ("hnsw_approx", approx_table, True),
            ):
                started = time.perf_counter()
                result = measure(cursor, table, queries, k, approximate=approximate)
                elapsed = (time.perf_counter() - started) * 1000
                recalls = [
                    recall_at_k(ids, truth, k)
                    for ids, truth in zip(result["results"], truths, strict=True)
                ]
                sql = (
                    f"SELECT id FROM {table} ORDER BY l2_distance(vec, %s) LIMIT %s"
                    if not approximate
                    else f"SELECT id FROM {table} ORDER BY l2_distance(vec, %s) APPROXIMATE LIMIT %s"
                )
                plan = explain_lines(cursor, sql, (json.dumps(queries[0]), k))
                report["configs"][name] = {
                    "recall_at_k": sum(recalls) / len(recalls),
                    "p50_ms": result["p50_ms"],
                    "p95_ms": result["p95_ms"],
                    "p99_ms": result["p99_ms"],
                    "total_ms": elapsed,
                    "plan_uses_index": "VECTOR INDEX SCAN" in plan,
                    "plan_uses_full_scan": "TABLE FULL SCAN" in plan,
                }

            cursor.execute(
                "SELECT VECTOR_MEM_USED, VECTOR_MEM_LIMIT FROM oceanbase.V$OB_VECTOR_MEMORY"
            )
            mem_used, mem_limit = cursor.fetchone()
            report["vector_memory"] = {"used_bytes": mem_used, "limit_bytes": mem_limit}
    return report


def format_report(report) -> str:
    lines = [
        "## Benchmark report",
        f"platform: {report['environment']['platform']}",
        f"python: {report['environment']['python']}",
        f"engine: {report['environment']['engine_version']}",
        f"data: n={report['environment']['n']}, dim={report['environment']['dim']}, "
        f"queries={report['environment']['queries']}, k={report['environment']['k']}, "
        f"seed={report['environment']['seed']}",
        "| config | Recall@K | p50 ms | p95 ms | p99 ms | index scan | full scan |",
        "|---|---:|---:|---:|---:|---|---|",
    ]
    for name, cfg in report["configs"].items():
        lines.append(
            f"| {name} | {cfg['recall_at_k']:.4f} | {cfg['p50_ms']:.3f} | "
            f"{cfg['p95_ms']:.3f} | {cfg['p99_ms']:.3f} | "
            f"{cfg['plan_uses_index']} | {cfg['plan_uses_full_scan']} |"
        )
    mem = report["vector_memory"]
    lines.append(f"vector memory used/limit: {mem['used_bytes']} / {mem['limit_bytes']} bytes")
    lines.append(
        "Note: timing includes engine/client overhead and is only valid for this "
        "machine, version, dataset and parameters."
    )
    return "\n".join(lines)


def run_lab():
    with open_lab("lab11") as db:
        print(f"Data directory: {db.directory}", flush=True)
        report = run_benchmark(db)
        print(format_report(report))
        exact = report["configs"]["exact_full_scan"]
        approx = report["configs"]["hnsw_approx"]
        if not approx["plan_uses_index"]:
            raise RuntimeError("HNSW query did not use the vector index")
        if not exact["plan_uses_full_scan"]:
            raise RuntimeError("Exact query did not use full scan")
        if approx["recall_at_k"] < 0.8:
            raise RuntimeError(f"Recall too low: {approx['recall_at_k']}")
        print("PASS: reproducible benchmark report produced with EXPLAIN and memory stats.")
        return report


if __name__ == "__main__":
    run_lab()
