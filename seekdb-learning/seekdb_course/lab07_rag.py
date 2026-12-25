"""Chapter 07: chunking + embedding + retrieval pipeline with an offline stand-in embedder.

No network, API key or model download is used. DeterministicEmbedder only tests
the pipeline; replace it with a real embedding provider to evaluate semantics.
"""

from __future__ import annotations

import json


from seekdb_course.embedding import DeterministicEmbedder, chunk_text
from seekdb_course.runtime import open_lab

DOCS = [
    (
        1,
        "seekdb 向量检索",
        "seekdb 支持精确向量检索和 HNSW 近似检索。精确检索逐行计算距离，结果准确但数据量大时较慢。"
        "近似检索先建向量索引，再按距离排序取前 K 条。",
    ),
    (
        2,
        "事务与回滚",
        "事务里的修改可以回滚。只完成一半的更新不应留下部分状态，先回滚再提交完整事务。"
        "提交后数据在正常重启后仍然保留。",
    ),
    (
        3,
        "全文检索",
        "全文索引适合关键词匹配，例如错误码 E1024 和型号 A1-2024。中文通常需要选择 IK 或 NGRAM 分词器。",
    ),
    (
        4,
        "混合检索",
        "混合检索同时使用全文检索和向量检索，通过 RRF 按名次融合两路结果，兼顾关键词和语义召回。",
    ),
    (
        5,
        "可见性与并发",
        "异步向量索引是最终一致的。写入提交后普通查询能立刻读到主表，近似搜索可能需要调用 refresh 才能查到。",
    ),
]

QUERIES = [
    ("向量检索 距离 排序", 1),
    ("事务 回滚 提交", 2),
    ("错误码 E1024 分词器", 3),
    ("混合检索 RRF 融合", 4),
    ("异步 索引 refresh 可见性", 5),
]


def create_chunk_table(cursor, table: str, dim: int):
    cursor.execute(
        f"""
        CREATE TABLE {table} (
            id INT PRIMARY KEY,
            doc_id INT NOT NULL,
            chunk_no INT NOT NULL,
            owner VARCHAR(32) NOT NULL,
            body TEXT NOT NULL,
            embedding VECTOR({dim})
        ) ORGANIZATION = HEAP
        """
    )


def build_chunks(docs, size: int, overlap: int):
    rows = []
    for doc_id, _title, text in docs:
        for chunk_no, chunk in enumerate(chunk_text(text, size=size, overlap=overlap)):
            rows.append((doc_id, chunk_no, chunk))
    return rows


def ingest_chunks(cursor, table: str, docs, embedder: DeterministicEmbedder,
                  *, size: int = 60, overlap: int = 15, owner: str = "alice"):
    cursor.execute(f"SELECT COUNT(*) FROM {table}")
    next_id = cursor.fetchone()[0] + 1
    rows = build_chunks(docs, size, overlap)
    payload = []
    for doc_id, chunk_no, chunk in rows:
        payload.append(
            (next_id, doc_id, chunk_no, owner, chunk, json.dumps(embedder.embed(chunk)))
        )
        next_id += 1
    cursor.executemany(
        f"INSERT INTO {table} VALUES (%s, %s, %s, %s, %s, %s)", payload
    )
    return len(rows)


def retrieve(cursor, table: str, embedder: DeterministicEmbedder, query: str, k: int = 3):
    cursor.execute(
        f"SELECT doc_id, chunk_no, body, l2_distance(embedding, %s) AS distance "
        f"FROM {table} ORDER BY distance, id LIMIT %s",
        (json.dumps(embedder.embed(query)), k),
    )
    return cursor.fetchall()


def extractive_answer(query: str, rows) -> dict:
    """Tiny stand-in for a generator: cite retrieved doc ids without calling an LLM."""
    doc_ids = []
    for row in rows:
        if row[0] not in doc_ids:
            doc_ids.append(row[0])
    evidence = " ".join(row[2] for row in rows[:2])
    return {"query": query, "citations": doc_ids, "answer": f"根据检索到的证据：{evidence}"}


def evaluate(cursor, table: str, embedder: DeterministicEmbedder, k: int = 3):
    hits = 0
    details = []
    for query, expected_doc_id in QUERIES:
        rows = retrieve(cursor, table, embedder, query, k)
        doc_ids = [row[0] for row in rows]
        hit = expected_doc_id in doc_ids
        hits += int(hit)
        details.append((query, expected_doc_id, doc_ids, hit))
    return hits / len(QUERIES), details


def run_lab():
    embedder = DeterministicEmbedder(dim=16)
    with open_lab("lab07") as db:
        print(f"Data directory: {db.directory}", flush=True)
        print("Using DeterministicEmbedder (offline stand-in, NOT a semantic model).")
        with db.connection() as connection:
            with connection.cursor() as cursor:
                for table, size, overlap in (("rag_small", 40, 10), ("rag_large", 100, 0)):
                    create_chunk_table(cursor, table, dim=embedder.dim)
                    count = ingest_chunks(cursor, table, DOCS, embedder, size=size, overlap=overlap)
                    recall, details = evaluate(cursor, table, embedder)
                    print(f"{table}: chunks={count}, Recall@3={recall:.2f}")
                    for query, expected, got, hit in details:
                        print(f"  q={query!r} expected={expected} got={got} hit={hit}")
                    if recall < 0.6:
                        raise RuntimeError(f"Pipeline retrieval too low: {recall}")

                rows = retrieve(cursor, "rag_small", embedder, QUERIES[0][0], 3)
                answer = extractive_answer(QUERIES[0][0], rows)
                print("cited doc ids:", answer["citations"])
                if not answer["citations"]:
                    raise RuntimeError("No citations returned")

                # Dimension mismatch must still be rejected by the database.
                try:
                    cursor.execute(
                        "SELECT l2_distance(embedding, %s) FROM rag_small LIMIT 1",
                        (json.dumps([1.0, 0.0]),),
                    )
                except Exception as exc:  # pymysql.MySQLError
                    print("dimension mismatch rejected:", type(exc).__name__)
                else:
                    raise RuntimeError("Dimension mismatch was not rejected")
        print("PASS: chunking, embedding, retrieval, citations and dimension checks ran offline.")
        return {"embedder": "DeterministicEmbedder(16)"}


if __name__ == "__main__":
    run_lab()
