"""Regression tests for chapters 04-13 (implemented alongside the knowledge-base docs)."""

import datetime as dt
import json
import unittest

import pymysql

from seekdb_course import lab04_hnsw, lab05_fulltext, lab06_hybrid, lab07_rag
from seekdb_course import lab08_memory, lab09_visibility, lab10_branching
from seekdb_course import lab11_benchmark, lab12_source_reading, lab13_capstone
from seekdb_course.embedding import DeterministicEmbedder
from seekdb_course.runtime import open_lab


class AdvancedChaptersTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = open_lab("tests_adv")
        cls.db = cls.runtime.__enter__()
        cls.addClassCleanup(cls.runtime.__exit__, None, None, None)
        print(f"\nAdvanced test data retained at: {cls.db.directory}", flush=True)

    def test_04_hnsw_index_recall_and_explain(self):
        vectors, queries = lab04_hnsw.generate_dataset(n=300, dim=16, queries=8, seed=7)
        k = 5
        with self.db.connection() as connection:
            with connection.cursor() as cursor:
                lab04_hnsw.create_vector_table(cursor, "adv_hnsw", dim=16, ef_search=64)
                lab04_hnsw.insert_vectors(cursor, "adv_hnsw", vectors)

                # The session variable is the knob that actually changes recall.
                lab04_hnsw.set_session_ef_search(cursor, 1)
                recall_low, _ = lab04_hnsw.measure_approx(cursor, "adv_hnsw", vectors, queries, k)
                lab04_hnsw.set_session_ef_search(cursor, 200)
                recall_high, _ = lab04_hnsw.measure_approx(cursor, "adv_hnsw", vectors, queries, k)
                self.assertLess(recall_low, recall_high)
                self.assertGreaterEqual(recall_high, 0.9)

                # Index-level ef_search is stored in the DDL but must not change results.
                lab04_hnsw.create_vector_table(cursor, "adv_hnsw_ef1", dim=16, ef_search=1)
                lab04_hnsw.insert_vectors(cursor, "adv_hnsw_ef1", vectors)
                lab04_hnsw.set_session_ef_search(cursor, 64)
                _, ids_default = lab04_hnsw.measure_approx(cursor, "adv_hnsw", vectors, queries, k)
                _, ids_index_ef1 = lab04_hnsw.measure_approx(
                    cursor, "adv_hnsw_ef1", vectors, queries, k
                )
                self.assertEqual(ids_default, ids_index_ef1)

                approx_plan = lab04_hnsw.explain_lines(
                    cursor,
                    "SELECT id FROM adv_hnsw ORDER BY l2_distance(vec, %s) APPROXIMATE LIMIT %s",
                    (json.dumps(queries[0]), k),
                )
                exact_plan = lab04_hnsw.explain_lines(
                    cursor,
                    "SELECT id FROM adv_hnsw ORDER BY l2_distance(vec, %s) LIMIT %s",
                    (json.dumps(queries[0]), k),
                )
                self.assertIn("VECTOR INDEX SCAN", approx_plan)
                self.assertIn("TABLE FULL SCAN", exact_plan)

                lab04_hnsw.create_vector_table(cursor, "adv_filt", dim=4)
                cursor.executemany(
                    "INSERT INTO adv_filt VALUES (%s, %s, %s, %s)",
                    [
                        (1, "alice", False, json.dumps([1.0, 0.0, 0.0, 0.0])),
                        (2, "bob", False, json.dumps([1.0, 0.0, 0.0, 0.0])),
                        (3, "alice", True, json.dumps([1.0, 0.0, 0.0, 0.0])),
                        (4, "alice", False, json.dumps([0.0, 1.0, 0.0, 0.0])),
                    ],
                )
                filtered = lab04_hnsw.approx_topk(
                    cursor, "adv_filt", [1.0, 0.0, 0.0, 0.0], 5, owner="alice"
                )
                self.assertTrue(set(filtered).issubset({1, 4}))

    def test_05_fulltext_tokenizers(self):
        with self.db.connection() as connection:
            with connection.cursor() as cursor:
                results = {}
                for parser in ("SPACE", "IK", "NGRAM"):
                    table = f"adv_ft_{parser.lower()}"
                    lab05_fulltext.create_ft_table(cursor, table, parser)
                    lab05_fulltext.insert_docs(cursor, table)
                    results[parser] = {
                        query: lab05_fulltext.search_ids(cursor, table, query)
                        for query in lab05_fulltext.QUERIES
                    }
                self.assertEqual(results["SPACE"]["向量检索"], [])
                self.assertEqual(results["IK"]["向量检索"], [1, 5])
                self.assertEqual(results["IK"]["取消"], [])
                self.assertEqual(results["SPACE"]["seekdb database"], [2])
                self.assertEqual(results["NGRAM"]["AI"], [5])
                self.assertEqual(results["IK"]["E1024"], [4])

                cursor.execute(
                    "EXPLAIN SELECT id FROM adv_ft_ik WHERE MATCH(body) AGAINST(%s)",
                    ("向量检索",),
                )
                plan = "\n".join(row[0] for row in cursor.fetchall())
                self.assertIn("TEXT RETRIEVAL SCAN", plan)

    def test_06_hybrid_search_and_filters(self):
        with self.db.connection() as connection:
            with connection.cursor() as cursor:
                lab06_hybrid.create_hybrid_table(cursor, "adv_hyb")
                lab06_hybrid.insert_docs(cursor, "adv_hyb")

                keyword_only = lab06_hybrid.fulltext_search(cursor, "adv_hyb", "E1024", owner="alice")
                self.assertEqual(keyword_only, [1])
                vector_only = lab06_hybrid.vector_search(
                    cursor, "adv_hyb", [0.0, 1.0, 0.0, 0.0], 3, owner="alice"
                )
                self.assertIn(5, vector_only)

                param = lab06_hybrid.hybrid_param(
                    "E1024", [0.0, 1.0, 0.0, 0.0], k=3, owner="alice"
                )
                rows = lab06_hybrid.hybrid_search(cursor, "adv_hyb", param)
                ids = [row["id"] for row in rows]
                self.assertNotIn(3, ids)  # bob
                self.assertNotIn(4, ids)  # archived
                self.assertTrue(all(row["owner"] == "alice" for row in rows))
                self.assertIn(1, ids)

                sql = lab06_hybrid.hybrid_sql(cursor, "adv_hyb", param)
                self.assertIn("match(", sql.lower())
                self.assertIn("l2_distance", sql)

                p1 = lab06_hybrid.hybrid_param(
                    "E1024", [0.0, 1.0, 0.0, 0.0], k=3, rrf_weights=[1.0, 1.0], owner="alice"
                )
                p2 = lab06_hybrid.hybrid_param(
                    "E1024", [0.0, 1.0, 0.0, 0.0], k=3, rrf_weights=[2.0, 0.5], owner="alice"
                )
                r1 = {row["id"]: row["_score"] for row in lab06_hybrid.hybrid_search(cursor, "adv_hyb", p1)}
                r2 = {row["id"]: row["_score"] for row in lab06_hybrid.hybrid_search(cursor, "adv_hyb", p2)}
                self.assertNotEqual(r1, r2)

    def test_07_rag_pipeline_offline(self):
        embedder = DeterministicEmbedder(dim=16)
        with self.db.connection() as connection:
            with connection.cursor() as cursor:
                lab07_rag.create_chunk_table(cursor, "adv_rag", embedder.dim)
                count = lab07_rag.ingest_chunks(cursor, "adv_rag", lab07_rag.DOCS, embedder, size=100, overlap=0)
                self.assertGreaterEqual(count, len(lab07_rag.DOCS))
                recall, _details = lab07_rag.evaluate(cursor, "adv_rag", embedder, k=3)
                self.assertGreaterEqual(recall, 0.6)

                rows = lab07_rag.retrieve(cursor, "adv_rag", embedder, lab07_rag.QUERIES[0][0], 3)
                answer = lab07_rag.extractive_answer(lab07_rag.QUERIES[0][0], rows)
                self.assertTrue(answer["citations"])

                with self.assertRaises(pymysql.MySQLError):
                    cursor.execute(
                        "SELECT l2_distance(embedding, %s) FROM adv_rag LIMIT 1",
                        (json.dumps([1.0, 0.0]),),
                    )

    def test_08_memory_lifecycle(self):
        embedder = DeterministicEmbedder(dim=16)
        now = dt.datetime(2026, 1, 1, 12, 0, 0)
        with self.db.connection() as connection:
            with connection.cursor() as cursor:
                lab08_memory.create_memory_table(cursor, "adv_mem", embedder.dim)
                lab08_memory.add_memory(cursor, "adv_mem", 1, "alice", "p1", "pref", "美式咖啡", embedder, now=now)
                lab08_memory.add_memory(cursor, "adv_mem", 2, "alice", "p1", "fact", "seekdb 向量检索", embedder, now=now)
                lab08_memory.add_memory(cursor, "adv_mem", 3, "bob", "p1", "pref", "bob 私有", embedder, now=now)
                lab08_memory.add_memory(cursor, "adv_mem", 4, "alice", "p2", "fact", "别的项目", embedder, now=now)
                lab08_memory.add_memory(
                    cursor, "adv_mem", 5, "alice", "p1", "task", "过期任务", embedder, now=now,
                    expires_at=now - dt.timedelta(hours=1),
                )
                rows = lab08_memory.search_memories(cursor, "adv_mem", "alice", "p1", "美式咖啡", embedder, now)
                self.assertTrue({row[0] for row in rows}.issubset({1, 2}))

                lab08_memory.add_memory(cursor, "adv_mem", 99, "alice", "p1", "pref", "美式咖啡", embedder, now=now, importance=5)
                cursor.execute("SELECT COUNT(*) FROM adv_mem")
                self.assertEqual(cursor.fetchone()[0], 5)

                lab08_memory.update_memory(cursor, "adv_mem", 1, "现在喝拿铁", embedder, now)
                rows = lab08_memory.search_memories(cursor, "adv_mem", "alice", "p1", "拿铁", embedder, now)
                self.assertIn(1, [row[0] for row in rows])

                lab08_memory.archive_memory(cursor, "adv_mem", 2, now)
                rows = lab08_memory.search_memories(cursor, "adv_mem", "alice", "p1", "seekdb 向量检索", embedder, now)
                self.assertNotIn(2, [row[0] for row in rows])
                lab08_memory.delete_memory(cursor, "adv_mem", 4)
                cursor.execute("SELECT COUNT(*) FROM adv_mem WHERE id = 4")
                self.assertEqual(cursor.fetchone()[0], 0)

    def test_09_visibility_and_transactions(self):
        with self.db.connection() as connection:
            with connection.cursor() as cursor:
                for mode in ("immediate", "async"):
                    table = f"adv_vis_{mode[0]}"
                    lab09_visibility.create_visibility_table(cursor, table, mode)
                    payload = [(i, json.dumps([1.0, 0.0, 0.0, 0.0]), f"row {i}") for i in range(1, 21)]
                    cursor.executemany(f"INSERT INTO {table} VALUES (%s, %s, %s)", payload)
                    if mode == "async":
                        cursor.execute("CALL dbms_index_manager.refresh()")
                    ids = lab09_visibility.approx_ids(cursor, table, [1.0, 0.0, 0.0, 0.0], 3)
                    self.assertTrue(ids)

                cursor.execute("CREATE TABLE adv_tx (id INT PRIMARY KEY, note VARCHAR(32))")
                with self.db.connection() as other:
                    with other.cursor() as other_cursor:
                        with self.db.connection() as writer:
                            with writer.cursor() as writer_cursor:
                                writer.begin()
                                try:
                                    writer_cursor.execute("INSERT INTO adv_tx VALUES (1, 'x')")
                                    other_cursor.execute("SELECT COUNT(*) FROM adv_tx WHERE id = 1")
                                    self.assertEqual(other_cursor.fetchone()[0], 0)
                                    writer.commit()
                                except Exception:
                                    writer.rollback()
                                    raise
                        other_cursor.execute("SELECT COUNT(*) FROM adv_tx WHERE id = 1")
                        self.assertEqual(other_cursor.fetchone()[0], 1)

                cursor.execute("DELETE FROM adv_vis_i WHERE id = 1")
                cursor.execute("CALL dbms_index_manager.refresh()")
                ids = lab09_visibility.approx_ids(cursor, "adv_vis_i", [1.0, 0.0, 0.0, 0.0], 20)
                self.assertNotIn(1, ids)
                cursor.execute("SELECT COUNT(*) FROM oceanbase.DBA_OB_CHANGE_STREAM_REFRESH_STAT")
                self.assertGreaterEqual(cursor.fetchone()[0], 0)

    def test_10_fork_diff_merge(self):
        with self.db.connection() as connection:
            with connection.cursor() as cursor:
                try:
                    lab10_branching.create_base_table(cursor, "adv_cur")
                    cursor.execute("FORK TABLE adv_cur TO adv_inc")
                    cursor.execute("UPDATE adv_inc SET score = 85 WHERE id = 1")
                    cursor.execute("DELETE FROM adv_inc WHERE id = 2")
                    cursor.execute("INSERT INTO adv_inc VALUES (4, 'David', 95)")
                    self.assertEqual(
                        lab10_branching.rows(cursor, "adv_cur"),
                        ((1, "Alice", 80), (2, "Bob", 90), (3, "Charlie", 70)),
                    )
                    cursor.execute("DIFF TABLE adv_inc AGAINST adv_cur")
                    diff = cursor.fetchall()
                    self.assertEqual(sorted({row[2] for row in diff}), [1, 2, 4])
                    cursor.execute("MERGE TABLE adv_inc INTO adv_cur STRATEGY THEIRS")
                    self.assertEqual(
                        lab10_branching.rows(cursor, "adv_cur"),
                        ((1, "Alice", 85), (2, "Bob", 90), (3, "Charlie", 70), (4, "David", 95)),
                    )

                    lab10_branching.create_base_table(cursor, "adv_ours")
                    cursor.execute("FORK TABLE adv_ours TO adv_ours_inc")
                    cursor.execute("UPDATE adv_ours_inc SET score = 85 WHERE id = 1")
                    cursor.execute("MERGE TABLE adv_ours_inc INTO adv_ours STRATEGY OURS")
                    self.assertEqual(lab10_branching.rows(cursor, "adv_ours")[0], (1, "Alice", 80))

                    lab10_branching.create_base_table(cursor, "adv_fail")
                    cursor.execute("FORK TABLE adv_fail TO adv_fail_inc")
                    cursor.execute("UPDATE adv_fail_inc SET score = 85 WHERE id = 1")
                    with self.assertRaises(pymysql.MySQLError):
                        cursor.execute("MERGE TABLE adv_fail_inc INTO adv_fail STRATEGY FAIL")
                    cursor.execute("ROLLBACK")
                    self.assertEqual(lab10_branching.rows(cursor, "adv_fail")[0], (1, "Alice", 80))

                    cursor.execute("DROP DATABASE IF EXISTS adv_db_src")
                    cursor.execute("DROP DATABASE IF EXISTS adv_db_fork")
                    cursor.execute("CREATE DATABASE adv_db_src")
                    cursor.execute("USE adv_db_src")
                    cursor.execute("CREATE TABLE t1 (c1 INT PRIMARY KEY, c2 INT)")
                    cursor.execute("INSERT INTO t1 VALUES (1, 10)")
                    cursor.execute("FORK DATABASE adv_db_src TO adv_db_fork")
                    cursor.execute("USE adv_db_fork")
                    cursor.execute("SELECT c1, c2 FROM t1")
                    self.assertEqual(cursor.fetchall(), ((1, 10),))
                    cursor.execute("INSERT INTO t1 VALUES (2, 200)")
                    cursor.execute("USE adv_db_src")
                    cursor.execute("SELECT c1, c2 FROM t1")
                    self.assertEqual(cursor.fetchall(), ((1, 10),))
                finally:
                    cursor.execute("USE test")

    def test_11_benchmark_report(self):
        report = lab11_benchmark.run_benchmark(
            self.db, n=400, dim=16, query_count=10, k=5, seed=11, table_prefix="adv_b"
        )
        exact = report["configs"]["exact_full_scan"]
        approx = report["configs"]["hnsw_approx"]
        self.assertTrue(exact["plan_uses_full_scan"])
        self.assertTrue(approx["plan_uses_index"])
        self.assertGreaterEqual(approx["recall_at_k"], 0.8)
        self.assertGreater(approx["p50_ms"], 0)
        self.assertIn("used_bytes", report["vector_memory"])
        text = lab11_benchmark.format_report(report)
        self.assertIn("Benchmark report", text)

    def test_12_source_evidence(self):
        build_info = lab12_source_reading.verify_installed_evidence()
        self.assertEqual(build_info["bindings_commit"], lab12_source_reading.EXPECTED["bindings_commit"])
        self.assertEqual(build_info["seekdb_commit"], lab12_source_reading.EXPECTED["seekdb_commit"])
        lab12_source_reading.verify_sources_md()
        attrs = lab12_source_reading.check_runtime_api()
        self.assertIn("SeekdbInstance", attrs)

    def test_13_capstone_service(self):
        embedder = DeterministicEmbedder(dim=16)
        now = dt.datetime(2026, 1, 1, 12, 0, 0)
        with self.db.connection() as connection:
            with connection.cursor() as cursor:
                svc = lab13_capstone.KnowledgeService(cursor, "adv_kb", embedder)
                svc.init_schema()
                svc.ingest("alice", "pa", 1, "seekdb 向量检索支持 HNSW 近似检索。", now=now)
                svc.ingest("alice", "pa", 2, "事务回滚可以撤销未提交的修改。", now=now)
                svc.ingest("bob", "pa", 3, "bob 私有：向量检索 HNSW。", now=now)
                svc.ingest("alice", "pb", 4, "另一个项目：向量检索。", now=now)
                hits = svc.search("alice", "pa", "向量检索 HNSW", 3)
                self.assertTrue(hits)
                self.assertTrue(all(row[0] != 3 for row in hits))

                svc.update_document("alice", "pa", 1, "更新后的内容：只讲事务回滚。", now=now)
                hits = svc.search("alice", "pa", "更新后的内容 事务回滚", 3)
                self.assertTrue(any("更新后的内容" in row[2] for row in hits))
                hits = svc.search("alice", "pa", "向量检索 HNSW", 3)
                self.assertFalse(any("HNSW" in row[2] for row in hits))

                svc.forget("alice", "pa", 2)
                hits = svc.search("alice", "pa", "事务回滚", 3)
                self.assertFalse(any(row[0] == 2 for row in hits))

                with self.assertRaises(pymysql.MySQLError):
                    cursor.execute(
                        f"SELECT l2_distance(embedding, %s) FROM {svc.table} LIMIT 1",
                        (json.dumps([1.0, 0.0]),),
                    )


if __name__ == "__main__":
    unittest.main()
