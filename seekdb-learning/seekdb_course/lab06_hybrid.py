"""Chapter 06: hybrid search (full-text + vector) with weighted scores and RRF."""

from __future__ import annotations

import json

from seekdb_course.runtime import open_lab

DOCS = [
    (1, "alice", False, "E1024 连接超时 错误码", [1.0, 0.0, 0.0, 0.0]),
    (2, "alice", False, "seekdb database vector index", [0.9, 0.1, 0.0, 0.0]),
    (3, "bob", False, "E1024 别人的记录", [1.0, 0.0, 0.0, 0.0]),
    (4, "alice", True, "E1024 已归档", [1.0, 0.0, 0.0, 0.0]),
    (5, "alice", False, "网络超时排查指南", [0.0, 1.0, 0.0, 0.0]),
    (6, "alice", False, "事务回滚与提交", [0.0, 0.0, 1.0, 0.0]),
]


def create_hybrid_table(cursor, table: str):
    cursor.execute(
        f"""
        CREATE TABLE {table} (
            id INT PRIMARY KEY,
            owner VARCHAR(32) NOT NULL,
            archived BOOLEAN NOT NULL DEFAULT FALSE,
            body TEXT NOT NULL,
            vec VECTOR(4),
            FULLTEXT INDEX ft_{table} (body) WITH PARSER IK,
            VECTOR INDEX idx_{table} (vec) WITH (
                distance = l2, type = hnsw, lib = vsag, sync_mode = immediate
            )
        ) ORGANIZATION = HEAP
        """
    )


def insert_docs(cursor, table: str, docs=DOCS):
    cursor.executemany(
        f"INSERT INTO {table} VALUES (%s, %s, %s, %s, %s)",
        [(doc_id, owner, archived, body, json.dumps(vector)) for doc_id, owner, archived, body, vector in docs],
    )


def fulltext_search(cursor, table: str, query: str, owner: str | None = None) -> list[int]:
    if owner is None:
        cursor.execute(
            f"SELECT id FROM {table} WHERE archived = FALSE AND MATCH(body) AGAINST(%s) "
            f"ORDER BY id",
            (query,),
        )
    else:
        cursor.execute(
            f"SELECT id FROM {table} WHERE owner = %s AND archived = FALSE AND MATCH(body) AGAINST(%s) "
            f"ORDER BY id",
            (owner, query),
        )
    return [row[0] for row in cursor.fetchall()]


def vector_search(cursor, table: str, query_vector, k: int, owner: str | None = None) -> list[int]:
    if owner is None:
        cursor.execute(
            f"SELECT id FROM {table} WHERE archived = FALSE "
            f"ORDER BY l2_distance(vec, %s) APPROXIMATE LIMIT %s",
            (json.dumps(query_vector), k),
        )
    else:
        cursor.execute(
            f"SELECT id FROM {table} WHERE owner = %s AND archived = FALSE "
            f"ORDER BY l2_distance(vec, %s) APPROXIMATE LIMIT %s",
            (owner, json.dumps(query_vector), k),
        )
    return [row[0] for row in cursor.fetchall()]


def hybrid_param(
    text: str,
    query_vector,
    *,
    k: int = 5,
    rrf_weights: list[float] | None = None,
    owner: str | None = None,
) -> str:
    query_bool: dict = {"should": [{"match": {"body": text}}]}
    knn: dict = {"field": "vec", "k": k, "query_vector": query_vector}
    filters = [{"term": {"archived": False}}]
    if owner is not None:
        filters.insert(0, {"term": {"owner": owner}})
    # Hybrid search does not apply scalar filters automatically to either branch:
    # put the same predicates in query.bool.filter and knn.filter.
    query_bool["filter"] = filters
    knn["filter"] = filters
    param = {
        "query": {"bool": query_bool},
        "knn": knn,
        "_source": ["id", "owner", "archived", "body"],
    }
    if rrf_weights is not None:
        param["rank"] = {
            "rrf": {
                "rank_window_size": 20,
                "rank_constant": 60,
                "weights": rrf_weights,
            }
        }
    return json.dumps(param, ensure_ascii=False)


def hybrid_search(cursor, table: str, param_json: str):
    cursor.execute("SET @hybrid_param = %s", (param_json,))
    cursor.execute(f"SELECT DBMS_HYBRID_SEARCH.SEARCH('{table}', @hybrid_param)")
    return json.loads(cursor.fetchone()[0])


def hybrid_sql(cursor, table: str, param_json: str) -> str:
    cursor.execute("SET @hybrid_param = %s", (param_json,))
    cursor.execute(f"SELECT DBMS_HYBRID_SEARCH.GET_SQL('{table}', @hybrid_param)")
    return cursor.fetchone()[0]


def run_lab():
    with open_lab("lab06") as db:
        print(f"Data directory: {db.directory}", flush=True)
        with db.connection() as connection:
            with connection.cursor() as cursor:
                create_hybrid_table(cursor, "hybrid_docs")
                insert_docs(cursor, "hybrid_docs")

                keyword_only = fulltext_search(cursor, "hybrid_docs", "E1024", owner="alice")
                vector_only = vector_search(cursor, "hybrid_docs", [0.0, 1.0, 0.0, 0.0], 3, owner="alice")
                print("fulltext only for E1024 (alice):", keyword_only)
                print("vector only for [0,1,0,0] (alice):", vector_only)

                param = hybrid_param("E1024", [0.0, 1.0, 0.0, 0.0], k=3, owner="alice")
                rows = hybrid_search(cursor, "hybrid_docs", param)
                ids = [row["id"] for row in rows]
                print("hybrid result ids:", ids)
                sql = hybrid_sql(cursor, "hybrid_docs", param)
                print("GET_SQL contains MATCH and l2_distance:",
                      "match(" in sql.lower() and "l2_distance" in sql.lower())

                # With both branches filtered to alice, no other user's row may appear.
                if any(row["owner"] != "alice" for row in rows):
                    raise RuntimeError(f"Hybrid filter leaked rows: {rows}")
                if 4 in ids:
                    raise RuntimeError("Archived row appeared in hybrid results")

                # RRF weights are accepted and change scores deterministically.
                p1 = hybrid_param("E1024", [0.0, 1.0, 0.0, 0.0], k=3, rrf_weights=[1.0, 1.0], owner="alice")
                p2 = hybrid_param("E1024", [0.0, 1.0, 0.0, 0.0], k=3, rrf_weights=[2.0, 0.5], owner="alice")
                r1 = {row["id"]: row["_score"] for row in hybrid_search(cursor, "hybrid_docs", p1)}
                r2 = {row["id"]: row["_score"] for row in hybrid_search(cursor, "hybrid_docs", p2)}
                print("RRF [1,1] scores:", r1)
                print("RRF [2,0.5] scores:", r2)
                if r1 == r2:
                    raise RuntimeError("RRF weight change had no effect")
                if not set(keyword_only).issubset(set(ids)):
                    raise RuntimeError(f"Hybrid missed full-text hit: {keyword_only} vs {ids}")
                if not set(vector_only[:1]).issubset(set(ids)):
                    raise RuntimeError(f"Hybrid missed vector hit: {vector_only} vs {ids}")
        print("PASS: full-text, vector and RRF hybrid search were compared; filters held.")
        return {"fulltext": keyword_only, "vector": vector_only, "hybrid": ids}


if __name__ == "__main__":
    run_lab()
