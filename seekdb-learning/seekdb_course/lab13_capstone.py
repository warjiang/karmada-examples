"""Chapter 13: small knowledge/memory service with filtering, update, forget and regression checks."""

from __future__ import annotations

import datetime as dt
import json

from seekdb_course.embedding import DeterministicEmbedder, chunk_text
from seekdb_course.runtime import open_lab


class KnowledgeService:
    def __init__(self, cursor, table: str, embedder: DeterministicEmbedder):
        self.cursor = cursor
        self.table = table
        self.embedder = embedder
        self.next_id = 1

    def init_schema(self):
        self.cursor.execute(
            f"""
            CREATE TABLE {self.table} (
                id INT PRIMARY KEY,
                owner VARCHAR(64) NOT NULL,
                project_id VARCHAR(64) NOT NULL,
                doc_id INT NOT NULL,
                chunk_no INT NOT NULL,
                body TEXT NOT NULL,
                embedding VECTOR({self.embedder.dim}),
                archived BOOLEAN NOT NULL DEFAULT FALSE,
                updated_at TIMESTAMP NOT NULL
            ) ORGANIZATION = HEAP
            """
        )

    def ingest(self, owner: str, project_id: str, doc_id: int, text: str, *, now: dt.datetime):
        rows = []
        for chunk_no, chunk in enumerate(chunk_text(text, size=80, overlap=20)):
            rows.append(
                (
                    self.next_id, owner, project_id, doc_id, chunk_no, chunk,
                    json.dumps(self.embedder.embed(chunk)), now,
                )
            )
            self.next_id += 1
        self.cursor.executemany(
            f"INSERT INTO {self.table} VALUES (%s, %s, %s, %s, %s, %s, %s, FALSE, %s)",
            rows,
        )
        return len(rows)

    def search(self, owner: str, project_id: str, query: str, k: int = 3):
        self.cursor.execute(
            f"""
            SELECT doc_id, chunk_no, body, l2_distance(embedding, %s) AS distance
            FROM {self.table}
            WHERE owner = %s AND project_id = %s AND archived = FALSE
            ORDER BY distance, id
            LIMIT %s
            """,
            (json.dumps(self.embedder.embed(query)), owner, project_id, k),
        )
        return self.cursor.fetchall()

    def update_document(self, owner: str, project_id: str, doc_id: int, text: str,
                        now: dt.datetime):
        self.cursor.execute(
            f"UPDATE {self.table} SET archived = TRUE, updated_at = %s "
            f"WHERE owner = %s AND project_id = %s AND doc_id = %s",
            (now, owner, project_id, doc_id),
        )
        return self.ingest(owner, project_id, doc_id, text, now=now)

    def forget(self, owner: str, project_id: str, doc_id: int):
        self.cursor.execute(
            f"DELETE FROM {self.table} WHERE owner = %s AND project_id = %s AND doc_id = %s",
            (owner, project_id, doc_id),
        )

    def count(self, owner: str | None = None) -> int:
        if owner is None:
            self.cursor.execute(f"SELECT COUNT(*) FROM {self.table}")
        else:
            self.cursor.execute(
                f"SELECT COUNT(*) FROM {self.table} WHERE owner = %s", (owner,)
            )
        return self.cursor.fetchone()[0]


def run_lab():
    embedder = DeterministicEmbedder(dim=16)
    now = dt.datetime(2026, 1, 1, 12, 0, 0)
    with open_lab("lab13") as db:
        print(f"Data directory: {db.directory}", flush=True)
        with db.connection() as connection:
            with connection.cursor() as cursor:
                svc = KnowledgeService(cursor, "kb_capstone", embedder)
                svc.init_schema()
                svc.ingest("alice", "proj-a", 1, "seekdb 向量检索支持 HNSW 近似检索和精确距离排序。", now=now)
                svc.ingest("alice", "proj-a", 2, "事务回滚可以撤销未提交的修改，提交后数据持久化。", now=now)
                svc.ingest("bob", "proj-a", 3, "bob 的私有知识：向量检索和 HNSW。", now=now)
                svc.ingest("alice", "proj-b", 4, "另一个项目的知识：向量检索。", now=now)

                hits = svc.search("alice", "proj-a", "向量检索 HNSW", 3)
                print("alice/proj-a hits:", [(row[0], row[1]) for row in hits])
                if not hits or any(row[0] == 3 for row in hits):
                    raise RuntimeError(f"Isolation failed: {hits}")

                svc.update_document("alice", "proj-a", 1, "更新后的内容：只讲事务回滚。", now=now)
                hits = svc.search("alice", "proj-a", "向量检索 HNSW", 3)
                bodies = [row[2] for row in hits]
                if any("HNSW" in body for body in bodies):
                    raise RuntimeError(f"Updated document still returned old chunks: {hits}")
                hits = svc.search("alice", "proj-a", "更新后的内容 事务回滚", 3)
                if not any("更新后的内容" in row[2] for row in hits):
                    raise RuntimeError(f"Updated document not retrievable: {hits}")

                svc.forget("alice", "proj-a", 2)
                hits = svc.search("alice", "proj-a", "事务回滚", 3)
                if any(row[0] == 2 for row in hits):
                    raise RuntimeError(f"Forgotten document still returned: {hits}")

                # Dimension mismatch must be rejected by the database.
                try:
                    cursor.execute(
                        f"SELECT l2_distance(embedding, %s) FROM {svc.table} LIMIT 1",
                        (json.dumps([1.0, 0.0]),),
                    )
                except Exception as exc:
                    print("dimension mismatch rejected:", type(exc).__name__)
                else:
                    raise RuntimeError("Dimension mismatch was not rejected")

                print("alice rows:", svc.count("alice"), "bob rows:", svc.count("bob"))
        print("PASS: capstone ingest/search/update/forget/isolation regression checks passed.")
        print("Selection memo template: compare seekdb vs baseline on features, ops, memory, latency, recall, ecosystem, limits.")
        return {"ok": True}


if __name__ == "__main__":
    run_lab()
