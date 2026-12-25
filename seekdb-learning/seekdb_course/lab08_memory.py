"""Chapter 08: agent memory lifecycle (ownership, update, expiry, forget, dedupe)."""

from __future__ import annotations

import datetime as dt
import hashlib
import json

from seekdb_course.embedding import DeterministicEmbedder
from seekdb_course.runtime import open_lab


def create_memory_table(cursor, table: str, dim: int):
    cursor.execute(
        f"""
        CREATE TABLE {table} (
            id INT PRIMARY KEY,
            owner VARCHAR(64) NOT NULL,
            project_id VARCHAR(64) NOT NULL,
            kind VARCHAR(32) NOT NULL,
            content TEXT NOT NULL,
            embedding VECTOR({dim}),
            importance INT NOT NULL DEFAULT 0,
            dedupe_key VARCHAR(64) NOT NULL,
            created_at TIMESTAMP NOT NULL,
            updated_at TIMESTAMP NOT NULL,
            expires_at TIMESTAMP NULL,
            archived BOOLEAN NOT NULL DEFAULT FALSE,
            UNIQUE KEY uk_{table}_dedupe (dedupe_key)
        ) ORGANIZATION = HEAP
        """
    )


def dedupe_key(owner: str, project_id: str, kind: str, content: str) -> str:
    raw = "\x1f".join([owner, project_id, kind, content])
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def add_memory(
    cursor,
    table: str,
    memory_id: int,
    owner: str,
    project_id: str,
    kind: str,
    content: str,
    embedder: DeterministicEmbedder,
    *,
    now: dt.datetime | None = None,
    expires_at: dt.datetime | None = None,
    importance: int = 0,
):
    now = now or dt.datetime(2026, 1, 1, 12, 0, 0)
    key = dedupe_key(owner, project_id, kind, content)
    cursor.execute(
        f"""
        INSERT INTO {table}
            (id, owner, project_id, kind, content, embedding, importance,
             dedupe_key, created_at, updated_at, expires_at, archived)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, FALSE)
        ON DUPLICATE KEY UPDATE
            importance = VALUES(importance),
            updated_at = VALUES(updated_at),
            expires_at = VALUES(expires_at),
            archived = FALSE
        """,
        (
            memory_id, owner, project_id, kind, content,
            json.dumps(embedder.embed(content)), importance, key,
            now, now, expires_at,
        ),
    )


def search_memories(cursor, table: str, owner: str, project_id: str, query: str,
                    embedder: DeterministicEmbedder, now: dt.datetime, k: int = 3):
    cursor.execute(
        f"""
        SELECT id, kind, content, l2_distance(embedding, %s) AS distance
        FROM {table}
        WHERE owner = %s AND project_id = %s AND archived = FALSE
          AND (expires_at IS NULL OR expires_at > %s)
        ORDER BY distance, id
        LIMIT %s
        """,
        (json.dumps(embedder.embed(query)), owner, project_id, now, k),
    )
    return cursor.fetchall()


def update_memory(cursor, table: str, memory_id: int, content: str,
                  embedder: DeterministicEmbedder, now: dt.datetime):
    cursor.execute(
        f"UPDATE {table} SET content = %s, embedding = %s, updated_at = %s WHERE id = %s",
        (content, json.dumps(embedder.embed(content)), now, memory_id),
    )


def archive_memory(cursor, table: str, memory_id: int, now: dt.datetime):
    cursor.execute(
        f"UPDATE {table} SET archived = TRUE, updated_at = %s WHERE id = %s",
        (now, memory_id),
    )


def delete_memory(cursor, table: str, memory_id: int):
    cursor.execute(f"DELETE FROM {table} WHERE id = %s", (memory_id,))


def run_lab():
    embedder = DeterministicEmbedder(dim=16)
    now = dt.datetime(2026, 1, 1, 12, 0, 0)
    with open_lab("lab08") as db:
        print(f"Data directory: {db.directory}", flush=True)
        with db.connection() as connection:
            with connection.cursor() as cursor:
                create_memory_table(cursor, "memories", embedder.dim)
                add_memory(cursor, "memories", 1, "alice", "proj-a", "preference",
                           "我喜欢喝美式咖啡", embedder, now=now, importance=2)
                add_memory(cursor, "memories", 2, "alice", "proj-a", "fact",
                           "我的项目使用 seekdb 做向量检索", embedder, now=now)
                add_memory(cursor, "memories", 3, "bob", "proj-a", "preference",
                           "bob 的私有偏好", embedder, now=now)
                add_memory(cursor, "memories", 4, "alice", "proj-b", "fact",
                           "另一个项目的记忆", embedder, now=now)
                add_memory(cursor, "memories", 5, "alice", "proj-a", "task",
                           "已过期的任务记忆", embedder, now=now,
                           expires_at=now - dt.timedelta(hours=1))

                rows = search_memories(cursor, "memories", "alice", "proj-a",
                                       "美式咖啡", embedder, now)
                print("alice/proj-a hits:", [(row[0], row[1]) for row in rows])
                if {row[0] for row in rows} & {3, 4, 5}:
                    raise RuntimeError(f"Cross-user/project/expired leak: {rows}")

                # Duplicate content should update the existing row, not add a new one.
                add_memory(cursor, "memories", 99, "alice", "proj-a", "preference",
                           "我喜欢喝美式咖啡", embedder, now=now, importance=5)
                cursor.execute("SELECT COUNT(*) FROM memories")
                count = cursor.fetchone()[0]
                print("row count after duplicate write:", count)
                if count != 5:
                    raise RuntimeError(f"Duplicate write created a new row: {count}")

                # Update content so old content no longer matches; archive/delete also hide rows.
                update_memory(cursor, "memories", 1, "我现在改喝拿铁了", embedder, now)
                rows = search_memories(cursor, "memories", "alice", "proj-a", "拿铁", embedder, now)
                print("after update:", [(row[0], row[2]) for row in rows])
                if 1 not in [row[0] for row in rows]:
                    raise RuntimeError("Updated memory was not retrievable")

                archive_memory(cursor, "memories", 2, now)
                delete_memory(cursor, "memories", 4)
                cursor.execute("SELECT id, archived FROM memories ORDER BY id")
                states = cursor.fetchall()
                remaining = [row[0] for row in states]
                print("remaining ids and archived flags:", states)
                if 2 not in remaining or 4 in remaining:
                    raise RuntimeError(f"Archive/delete failed: {states}")
                cursor.execute("SELECT archived FROM memories WHERE id = 2")
                if not cursor.fetchone()[0]:
                    raise RuntimeError("Memory 2 was not archived")
                hidden = search_memories(cursor, "memories", "alice", "proj-a",
                                         "seekdb 向量检索", embedder, now)
                if 2 in [row[0] for row in hidden]:
                    raise RuntimeError("Archived memory still appears in search")

                # Deliberately omit the owner filter to show application responsibility.
                cursor.execute(
                    "SELECT COUNT(*) FROM memories WHERE project_id = %s AND archived = FALSE",
                    ("proj-a",),
                )
                visible_without_filter = cursor.fetchone()[0]
                print("rows visible without owner filter (application responsibility):",
                      visible_without_filter)
                if visible_without_filter < 2:
                    raise RuntimeError("Expected to demonstrate missing owner filter risk")
        print("PASS: ownership, update, expiry, archive, delete and dedupe were verified.")
        return {"remaining": remaining}


if __name__ == "__main__":
    run_lab()
