"""Chapter 05: full-text index, tokenizers and keyword matching boundaries."""

from __future__ import annotations

from seekdb_course.runtime import open_lab

DOCS = [
    (1, "向量检索与事务回滚，先算对再搜快"),
    (2, "seekdb database vector search and transaction rollback"),
    (3, "型号 A1-2024 支持批量导入，详见文档"),
    (4, "错误码 E1024 表示连接超时，请重试"),
    (5, "短词 AI 与向量检索"),
    (6, "回滚事务可以撤销未提交的修改"),
]

PARSERS = ("SPACE", "NGRAM", "IK")
QUERIES = ["向量检索", "回滚", "A1-2024", "E1024", "seekdb database", "AI", "撤销", "取消"]


def create_ft_table(cursor, table: str, parser: str):
    cursor.execute(
        f"CREATE TABLE {table} ("
        f"id INT PRIMARY KEY, body TEXT, "
        f"FULLTEXT INDEX ft_{table} (body) WITH PARSER {parser})"
    )


def insert_docs(cursor, table: str, docs=DOCS):
    cursor.executemany(f"INSERT INTO {table} VALUES (%s, %s)", list(docs))


def search_ids(cursor, table: str, query: str) -> list[int]:
    cursor.execute(
        f"SELECT id FROM {table} WHERE MATCH(body) AGAINST(%s) ORDER BY id",
        (query,),
    )
    return [row[0] for row in cursor.fetchall()]


def search_scored(cursor, table: str, query: str):
    cursor.execute(
        f"SELECT id, MATCH(body) AGAINST(%s) AS score FROM {table} "
        f"WHERE MATCH(body) AGAINST(%s) ORDER BY score DESC, id",
        (query, query),
    )
    return cursor.fetchall()


def run_lab():
    with open_lab("lab05") as db:
        print(f"Data directory: {db.directory}", flush=True)
        results = {}
        with db.connection() as connection:
            with connection.cursor() as cursor:
                for parser in PARSERS:
                    table = f"docs_{parser.lower()}"
                    create_ft_table(cursor, table, parser)
                    insert_docs(cursor, table)
                    results[parser] = {}
                    for query in QUERIES:
                        results[parser][query] = search_ids(cursor, table, query)
                    print(f"{parser}: {results[parser]}", flush=True)

                cursor.execute(
                    "EXPLAIN SELECT id FROM docs_ik WHERE MATCH(body) AGAINST(%s)",
                    ("向量检索",),
                )
                plan = "\n".join(row[0] for row in cursor.fetchall())
                print("IK plan contains TEXT RETRIEVAL SCAN:", "TEXT RETRIEVAL SCAN" in plan)

                expectations = [
                    (results["SPACE"]["向量检索"] == [], "SPACE should not split continuous Chinese"),
                    (results["IK"]["向量检索"] == [1, 5], "IK should find Chinese phrase"),
                    (results["IK"]["取消"] == [], "full-text search has no synonym expansion"),
                    (results["SPACE"]["seekdb database"] == [2], "English Space query should match"),
                    (results["NGRAM"]["AI"] == [5], "NGRAM should match short token"),
                    (results["IK"]["AI"] == [5], "IK should match short token"),
                ]
                for ok, message in expectations:
                    if not ok:
                        raise RuntimeError(f"Expectation failed: {message}")
                if "TEXT RETRIEVAL SCAN" not in plan:
                    raise RuntimeError("Full-text query did not use TEXT RETRIEVAL SCAN")
        print("PASS: tokenizer differences, hit/miss boundaries and EXPLAIN were verified.")
        return results


if __name__ == "__main__":
    run_lab()
