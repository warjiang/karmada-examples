# 06：混合检索——怎样融合关键词与向量结果

> **本章状态**：已实现并验证（Linux x86_64，2026-12-25 复核：13 个实验脚本 + 23 项测试全部通过）。实验代码：`seekdb_course/lab06_hybrid.py`；测试：`tests/test_chapters_04_13.py`。

## 本章目标

学完能解释：

- 为什么单独用全文或单独用向量都不够，混合检索在融合什么。
- 分数相加（加权）与按名次融合（RRF）的区别。
- 怎样用预先标注的查询集比较全文、向量、混合三种方案，而不是只挑成功案例。
- 混合检索的标量过滤要写在哪里，为什么不能只写一处。

## 学习：两种召回，一个排序

- **全文检索**：精确命中关键词、型号、错误码；但对同义词、改写、口语化提问无能为力。
- **向量检索**：能召回语义相近的内容；但可能漏掉精确字符串，也依赖 Embedding 模型质量。
- **混合检索**：同时跑两路召回，再把结果融合成一个排序。

seekdb V1.4.1 通过系统包 `DBMS_HYBRID_SEARCH` 提供混合搜索，目前仅支持堆表：

- `DBMS_HYBRID_SEARCH.SEARCH('表名', @json参数)`：返回按相关性排序的 JSON 结果。
- `DBMS_HYBRID_SEARCH.GET_SQL(...)`：返回实际执行的 SQL，适合对照学习。

混合查询 JSON 结构：

- `query`：全文/标量条件（如 `bool.should` 里的 `match`）。
- `knn`：向量检索条件（字段、`k`、`query_vector`、可选 `filter`）。
- `rank.rrf`：按名次融合，可设置 `rank_window_size`、`rank_constant`、`weights`（V1.4.1 起支持，`weights` 顺序为 `[全文, 向量]`）。

不设置 `rank.rrf` 时，seekdb 默认把两路相关性分数相加并应用 `boost`；设置 `rank.rrf` 后，改为按名次贡献相加。

**重要实测发现**：`query` 和 `knn` 两路的标量过滤是分开的。只把 `owner` / `archived` 放在 `query.bool.filter`，`knn` 分支仍可能返回其他用户或归档行；反之亦然。本课程的做法是把同样的过滤条件**同时**放进 `query.bool.filter` 和 `knn.filter`：

```json
{
  "query": {"bool": {
    "should": [{"match": {"body": "E1024"}}],
    "filter": [{"term": {"owner": "alice"}}, {"term": {"archived": false}}]
  }},
  "knn": {
    "field": "vec", "k": 3, "query_vector": [0, 1, 0, 0],
    "filter": [{"term": {"owner": "alice"}}, {"term": {"archived": false}}]
  },
  "rank": {"rrf": {"rank_window_size": 20, "rank_constant": 60, "weights": [1.0, 1.0]}}
}
```

另外，同一字段的多个 `term` 要拆成列表里的多个对象；实测把 `{"term": {"owner": "alice", "archived": false}}` 写在一起会报 `Invalid argument`。

## 动手实验

```bash
cd seekdb-learning
.venv/bin/python -m seekdb_course.lab06_hybrid
```

实验表 `hybrid_docs` 有 6 行合成数据（`owner`、`archived`、`body`、4 维手工向量），同时建 IK 全文索引和 HNSW 向量索引。脚本对比：

1. 仅全文检索（关键词 `E1024`）
2. 仅向量检索（查询向量 `[0,1,0,0]`）
3. 混合检索（默认分数相加 / RRF 融合）
4. 两组 RRF 权重 `[1,1]` 与 `[2,0.5]`
5. `DBMS_HYBRID_SEARCH.GET_SQL` 返回的实际 SQL

## 实测结果（本机，2026-12-25）

```text
fulltext only for E1024 (alice): [1]
vector only for [0,1,0,0] (alice): [5, 2, 1]
hybrid result ids: [5, 1, 2]
GET_SQL contains MATCH and l2_distance: True
RRF [1,1] scores: {1: 0.0323, 5: 0.0164, 2: 0.0161}
RRF [2,0.5] scores: {1: 0.04072, 5: 0.0082, 2: 0.00806}
PASS: full-text, vector and RRF hybrid search were compared; filters held.
```

- 全文只命中文档 1；向量只召回 5/2/1；混合结果包含两者。
- 过滤后 bob 的记录（3）和 alice 的归档记录（4）都没有出现。
- `GET_SQL` 返回的 SQL 里同时出现 `match(...)` 与 `l2_distance(...)`，证明两路都被执行。
- 调整 RRF 权重后分数发生确定性变化：`[2,0.5]` 更偏向全文分支，文档 1 的分数升高、文档 5/2 的分数降低。

## 测试与验收

`test_06_hybrid_search_and_filters` 断言：

- 全文查询命中 `[1]`，向量查询包含 `[5]`。
- 混合结果不含 bob 与归档记录，且包含全文命中 1。
- `GET_SQL` 同时包含 `match(` 和 `l2_distance`。
- 两组 RRF 权重产生不同分数。

## 证明了什么、没证明什么

- 证明了：在这份小语料和这组查询上，三种方案的差异、RRF 权重的作用，以及过滤条件在混合检索中的正确写法。
- 没证明：通用检索效果。标注只有几条，换语料、换 Embedding 模型、换分词器都可能改变结论；也没有证明生产延迟与吞吐。

## 小练习

- 把同一条查询的 `query.bool.filter` 去掉、只保留 `knn.filter`，观察 bob 的记录是否重新出现，理解为什么两处都要写过滤。
- 把 `rank_constant` 从 60 改成 10，观察排序变化。

---

上一章：[05 · 全文检索：关键词为什么不能被向量完全替代](05-full-text.md) · 下一章：[07 · 真实 Embedding 与 RAG](07-rag.md) · 返回目录：[课程 README](../README.md)
