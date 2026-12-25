import json
from pathlib import Path
import unittest

import pymysql

from seekdb_course.dataset import EXACT_SEARCH, QUERY_VECTOR, reference_search, seed_notes
from seekdb_course.runtime import open_lab


class SeekdbBasicsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = open_lab("tests")
        cls.db = cls.runtime.__enter__()
        cls.addClassCleanup(cls.runtime.__exit__, None, None, None)
        print(f"\nTest data retained at: {cls.db.directory}", flush=True)
        with cls.db.connection() as connection:
            with connection.cursor() as cursor:
                seed_notes(cursor)
                cursor.execute(
                    "CREATE TABLE accounts (id INT PRIMARY KEY, balance INT NOT NULL)"
                )
                cursor.execute("INSERT INTO accounts VALUES (1, 100)")

    def search(self, owner, limit=3):
        with self.db.connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(EXACT_SEARCH, (json.dumps(QUERY_VECTOR), owner, limit))
                return cursor.fetchall()

    def test_select_one(self):
        with self.db.connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                self.assertEqual(cursor.fetchone()[0], 1)

    def test_chinese_text_roundtrip(self):
        with self.db.connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT title FROM notes WHERE note_id = %s", (1,))
                self.assertEqual(cursor.fetchone()[0], "索引是什么")

    def test_exact_distances_and_ranking_match_python(self):
        actual = self.search("alice", 20)
        expected = reference_search(QUERY_VECTOR, "alice", 20)
        self.assertEqual([row[0] for row in actual], [row[0] for row in expected])
        for result, reference in zip(actual, expected, strict=True):
            self.assertAlmostEqual(float(result[2]), reference[2], places=6)

    def test_owner_filter_excludes_other_users(self):
        # This validates the explicit WHERE predicate, NOT database-enforced RLS.
        self.assertEqual([row[0] for row in self.search("bob", 20)], [3])
        self.assertNotIn(3, [row[0] for row in self.search("alice", 20)])

    def test_archived_notes_are_excluded(self):
        self.assertNotIn(5, [row[0] for row in self.search("alice", 20)])

    def test_unknown_user_gets_no_rows(self):
        self.assertEqual(len(self.search("nobody", 20)), 0)

    def test_owner_parameter_is_not_executed_as_sql(self):
        self.assertEqual(len(self.search("alice' OR 1=1 -- ", 20)), 0)

    def test_duplicate_primary_key_is_rejected(self):
        with self.db.connection() as connection:
            with connection.cursor() as cursor:
                with self.assertRaises(pymysql.err.IntegrityError):
                    cursor.execute(
                        "INSERT INTO accounts VALUES (%s, %s)", (1, 999)
                    )
                cursor.execute("SELECT COUNT(*) FROM accounts WHERE id = 1")
                self.assertEqual(cursor.fetchone()[0], 1)

    def test_rollback_discards_update(self):
        with self.db.connection() as connection:
            with connection.cursor() as cursor:
                connection.begin()
                try:
                    cursor.execute("UPDATE accounts SET balance = 7 WHERE id = 1")
                    cursor.execute("SELECT balance FROM accounts WHERE id = 1")
                    self.assertEqual(cursor.fetchone()[0], 7)
                finally:
                    connection.rollback()
                cursor.execute("SELECT balance FROM accounts WHERE id = 1")
                self.assertEqual(cursor.fetchone()[0], 100)

    def test_committed_data_visible_to_new_connection(self):
        with self.db.connection() as connection:
            with connection.cursor() as cursor:
                connection.begin()
                try:
                    cursor.execute("INSERT INTO accounts VALUES (%s, %s)", (2, 250))
                    connection.commit()
                except Exception:
                    connection.rollback()
                    raise
        with self.db.connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT balance FROM accounts WHERE id = 2")
                self.assertEqual(cursor.fetchone()[0], 250)

    def test_vector_dimension_mismatch_is_rejected(self):
        with self.db.connection() as connection:
            with connection.cursor() as cursor:
                with self.assertRaises(pymysql.MySQLError):
                    cursor.execute(
                        "SELECT l2_distance(embedding, %s) FROM notes WHERE note_id = 1",
                        ("[1,0]",),
                    )


class PersistenceTests(unittest.TestCase):
    def test_committed_data_survives_clean_restart(self):
        # Own the full lifecycle so this test never depends on test execution order.
        with open_lab("persistence") as original:
            directory = original.directory
            with original.connection() as connection:
                with connection.cursor() as cursor:
                    cursor.execute(
                        "CREATE TABLE restart_probe (id INT PRIMARY KEY, message VARCHAR(100))"
                    )
                    cursor.execute(
                        "INSERT INTO restart_probe VALUES (%s, %s)",
                        (1, "committed before restart"),
                    )
        # All clients and the runtime were closed; this is NOT a crash test.
        with open_lab("restart", directory=directory) as reopened:
            with reopened.connection() as connection:
                with connection.cursor() as cursor:
                    cursor.execute("SELECT message FROM restart_probe WHERE id = 1")
                    self.assertEqual(cursor.fetchone()[0], "committed before restart")


class RuntimeSafetyTests(unittest.TestCase):
    def test_refuses_opening_data_outside_course(self):
        with self.assertRaises(ValueError):
            with open_lab("invalid", directory=Path("/tmp")):
                self.fail("Opening outside the course's data directory should fail.")


if __name__ == "__main__":
    unittest.main()
