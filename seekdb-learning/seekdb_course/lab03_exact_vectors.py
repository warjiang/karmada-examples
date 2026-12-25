"""Chapter 03: test exact vector search before introducing ANN or real models."""

import json
from math import isclose

from seekdb_course.dataset import EXACT_SEARCH, QUERY_VECTOR, reference_search, seed_notes
from seekdb_course.runtime import open_lab


def main():
    with open_lab("lab03") as db:
        print(f"Data directory: {db.directory}", flush=True)
        with db.connection() as connection:
            with connection.cursor() as cursor:
                seed_notes(cursor)
                cursor.execute(EXACT_SEARCH, (json.dumps(QUERY_VECTOR), "alice", 3))
                actual = cursor.fetchall()
                expected = reference_search(QUERY_VECTOR, "alice", 3)
                print("Hand-written vectors; this is NOT a semantic-quality benchmark.")
                for note_id, title, distance in actual:
                    print(f"id={note_id}, distance={float(distance):.6f}, title={title}")
                if [row[0] for row in actual] != [row[0] for row in expected]:
                    raise RuntimeError(f"Ranking differs from Python: {actual!r}")
                for result, reference in zip(actual, expected, strict=True):
                    if not isclose(float(result[2]), reference[2], abs_tol=1e-6):
                        raise RuntimeError(f"Distance differs from Python: {result!r}")
                print("PASS: rankings and distances match Python's independent calculation.")
                print("PASS: Bob's note and Alice's archived note are excluded.")
                print("No HNSW index, embedding model, remote API, or APPROXIMATE search was used.")


if __name__ == "__main__":
    main()
