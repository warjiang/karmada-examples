"""Synthetic vectors for distance tests, NOT embeddings produced from these texts."""

import json
from math import dist

NOTES = (
    (1, "alice", "索引是什么", "database index lookup", [1.0, 0.0, 0.0], False),
    (2, "alice", "事务回滚", "database transaction rollback", [0.9, 0.1, 0.0], False),
    (3, "bob", "别人的索引笔记", "database private index", [1.0, 0.0, 0.0], False),
    (4, "alice", "网络超时", "network timeout connection", [0.0, 1.0, 0.0], False),
    (5, "alice", "已归档的数据库笔记", "database archived", [1.0, 0.0, 0.0], True),
    (6, "alice", "视频剪辑", "video editing", [0.0, 0.0, 1.0], False),
)

QUERY_VECTOR = [1.0, 0.0, 0.0]

CREATE_NOTES = """
CREATE TABLE notes (
    note_id INT PRIMARY KEY,
    owner VARCHAR(64) NOT NULL,
    title VARCHAR(200) NOT NULL,
    body TEXT,
    embedding VECTOR(3),
    archived BOOLEAN NOT NULL DEFAULT FALSE
) ORGANIZATION = HEAP
"""

INSERT_NOTE = """
INSERT INTO notes (note_id, owner, title, body, embedding, archived)
VALUES (%s, %s, %s, %s, %s, %s)
"""

# Exact search deliberately has NO APPROXIMATE clause and NO vector index.
# Explicit tie-breaking keeps the toy example deterministic.
EXACT_SEARCH = """
SELECT note_id, title, l2_distance(embedding, %s) AS distance
FROM notes
WHERE owner = %s AND archived = FALSE
ORDER BY distance, note_id
LIMIT %s
"""


def seed_notes(cursor):
    cursor.execute(CREATE_NOTES)
    for note_id, owner, title, body, vector, archived in NOTES:
        cursor.execute(
            INSERT_NOTE,
            (note_id, owner, title, body, json.dumps(vector), archived),
        )


def reference_search(query, owner, limit=3):
    """Independent Python oracle, not another call to the database under test."""
    rows = [
        (note_id, title, dist(vector, query))
        for note_id, note_owner, title, _body, vector, archived in NOTES
        if note_owner == owner and not archived
    ]
    return sorted(rows, key=lambda row: (row[2], row[0]))[:limit]
