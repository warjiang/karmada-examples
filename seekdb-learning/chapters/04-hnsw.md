# 04：HNSW/ANN——为什么近似搜索快，代价是什么

> **本章状态**：已实现并验证（Linux x86_64，2026-12-25 复核：13 个实验脚本 + 23 项测试全部通过）。实验代码：`seekdb_course/lab04_hnsw.py`；测试：`tests/test_chapters_04_13.py`。

## 本章目标

学完能解释：

- 精确搜索和近似最近邻（ANN）搜索各在做什么、各自付出什么代价。
- HNSW 索引的关键参数如何影响构建速度、查询速度和召回率。
- 为什么“查询里写了 `LIMIT 3`”不等于“用了向量索引”。
- 怎样用 `EXPLAIN` 确认执行计划，以及怎样计算 Recall@K。

## 学习：用少量候选换速度

第 03 章做的是**精确搜索**：对候选集合里的每一行都算一遍距离，再排序取前 K 个。结果一定准确，但数据量变大后，距离计算次数随行数线性增长。

**近似搜索（ANN）** 先用索引找出“很可能最近”的一小批候选，再对这批候选排序。它换来了速度，代价是可能漏掉真正的最近邻。

seekdb V1.4.1 的稠密向量索引包含 HNSW 系列和 IVF 系列：

| 类型 | 特点 | 适合先了解什么 |
|---|---|---|
| HNSW | 内存图索引，搜索快 | 本章主线 |
| HNSW_SQ / HNSW_BQ | 对向量做量化，降低内存占用，召回率略降 | 内存紧张时再看 |
| IVF / IVF_PQ | 基于表实现，可不常驻内存 | 后续按需了解 |

索引相关要点（已在 V1.4.1 实测）：

- 建索引时指定 `distance`（`l2` / `inner_product` / `cosine`）、`type`（`hnsw` / `hnsw_sq` / `hnsw_bq` 中常用 `hnsw`）和 `lib=vsag`。
- 常用参数：`m`（每个节点最大邻居数，默认 16）、`ef_construction`（构建候选集，默认 200，必须大于 `m`）、`ef_search`（查询候选集，默认 64）。
- **查询必须显式写 `APPROXIMATE` 或 `APPROX`**，并且带 `ORDER BY 距离函数(...)` 与 `LIMIT`，才会走向量索引；不写 `APPROXIMATE` 时即使有索引也会退回全表扫描。
- `sync_mode` 控制索引维护：`immediate` 同步维护，`async` 异步维护（V1.3.0 起默认）。本章用 `immediate`，可见性问题在第 09 章。
- `WHERE` 条件会作为向量索引搜索的过滤条件，但过滤后的候选不足 K 条时，结果不保证补满 K 条。

## 动手实验

代码在 `seekdb_course/lab04_hnsw.py`，运行：

```bash
cd seekdb-learning
.venv/bin/python -m seekdb_course.lab04_hnsw
```

脚本做的事：

1. 固定随机种子 `42` 生成 2000 条 64 维向量和 30 条查询向量。
2. 建两张堆表，HNSW 索引分别设 `ef_search=8` 和 `ef_search=64`，写入相同数据。
3. 对每条查询用 `ORDER BY l2_distance(vec, %s) APPROXIMATE LIMIT 10` 查询，和 Python `math.dist` 独立算出的 Top-10 对比，计算 **Recall@10** 和 P50/P95 延迟。
4. 对近似查询与精确查询分别执行 `EXPLAIN`。
5. 另建混合 `owner` / `archived` 的小表，验证带过滤的近似查询不会返回其他用户或归档行。

关键 SQL 写法：

```sql
CREATE TABLE vectors_ef64 (
    id INT PRIMARY KEY,
    owner VARCHAR(32) NOT NULL,
    archived BOOLEAN NOT NULL DEFAULT FALSE,
    vec VECTOR(64),
    VECTOR INDEX idx_vectors_ef64 (vec) WITH (
        distance = l2, type = hnsw, lib = vsag,
        m = 16, ef_construction = 200, ef_search = 64,
        sync_mode = immediate
    )
) ORGANIZATION = HEAP;
```

```sql
SELECT id FROM vectors_ef64
ORDER BY l2_distance(vec, %s) APPROXIMATE
LIMIT 10;
```

## 实测结果（本机 Linux x86_64，2026-12-25）

```text
ef_search=8: Recall@10=0.9633, p50=0.806ms, p95=0.827ms
ef_search=64: Recall@10=0.9633, p50=0.804ms, p95=0.842ms
APPROXIMATE plan contains VECTOR INDEX SCAN: True
exact plan contains TABLE FULL SCAN: True
filtered approximate ids (expect only 1, 4): [1, 4]
PASS: HNSW approximate search used the vector index, Recall@10 was measured, filters held.
```

注意：延迟数值每次运行都会变（机器、负载、缓存不同）；Recall@10、执行计划标志与过滤结果是稳定的。

注意：在“均匀随机、2000 条、64 维”的合成数据上，`ef_search=8` 与 `64` 的召回率相同（都是 0.9633），延迟也接近。这说明**参数影响要在具体数据分布和规模上实测**，不能只凭文档参数表推断；想看差异可以换更难的数据分布或增大 K 再测。

## 测试与验收

运行全量测试：

```bash
.venv/bin/python -m unittest discover -s tests -v
```

对应测试 `test_04_hnsw_index_recall_and_explain` 断言：

- 近似查询的 `EXPLAIN` 含 `VECTOR INDEX SCAN`，精确查询含 `TABLE FULL SCAN`。
- Recall@K 达到阈值（小数据集上 ≥ 0.8）。
- 带 `owner` / `archived` 过滤的近似结果只包含允许的行。

## 证明了什么、没证明什么

- 证明了：在当前数据与参数下，近似搜索的召回率和延迟关系；索引确实被使用；过滤条件生效。
- 没证明：通用性能结论、生产级参数调优、过滤选择性很差时的最坏情况、崩溃恢复或并发下的索引一致性（第 09、11 章继续）。

## C++ 按需补充

只补读当前代码需要的概念：数组在内存中连续存放、引用传参避免拷贝、对象布局对缓存的影响。不需要先学 SIMD 或 VSAG 内部实现。

## 小练习

- 把 `m` 或 `ef_construction` 调大，重新建索引，记录构建耗时和 Recall@10 的变化。
- 换一种数据分布（例如分簇数据）或增大 `K`，观察 `ef_search=8` 与 `64` 是否出现差异。

---

上一章：[03 · 先算对，再搜快：精确向量检索](03-exact-vectors.md) · 下一章：[05 · 全文检索：关键词为什么不能被向量完全替代](05-full-text.md) · 返回目录：[课程 README](../README.md)
