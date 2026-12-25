# 04：HNSW/ANN——为什么近似搜索快，代价是什么

> **本章状态**：已实现并验证（Linux x86_64，2026-12-25 复核：13 个实验脚本 + 23 项测试全部通过）。实验代码：`seekdb_course/lab04_hnsw.py`；测试：`tests/test_chapters_04_13.py`。
>
> **2026-12-25 修正**：本章最初用「两张表、不同索引级 `ef_search`」做参数对比，实测发现索引级 `ef_search` 不影响检索结果（见下文），已改为用会话变量 `ob_hnsw_ef_search` 驱动对比，并加了断言锁住该结论。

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
- 常用参数：`m`（每个节点最大邻居数，默认 16）、`ef_construction`（构建候选集，默认 200，必须大于 `m`）。
- **`ef_search` 要特别小心**：文档把它列为建索引参数（默认 64），本机 V1.4.1 实测它会被写进 DDL（`SHOW CREATE TABLE` 可见 `EF_SEARCH = 1`），但**完全不改变检索结果**。真正生效的是会话变量 `ob_hnsw_ef_search`（默认 64；设为 `0` 会报 1231 错误）。本次也没能复现文档提到的「查询级 ef_search」：`/*+ SET_VAR(ob_hnsw_ef_search=N) */` 没有改变召回率。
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
2. 建**一张**堆表 `vectors_hnsw`（HNSW 索引），写入全部数据。
3. 依次 `SET SESSION ob_hnsw_ef_search = 1 / 8 / 64 / 200`，每组都对 30 条查询执行 `ORDER BY l2_distance(vec, %s) APPROXIMATE LIMIT 10`，和 Python `math.dist` 独立算出的 Top-10 对比，计算 **Recall@10** 和 P50/P95 延迟。
4. 另建一张索引级 `ef_search=1` 的表写入相同数据，在同一会话设置下比对两表结果，验证索引级参数不影响检索。
5. 对近似查询与精确查询分别执行 `EXPLAIN`。
6. 另建混合 `owner` / `archived` 的小表，验证带过滤的近似查询不会返回其他用户或归档行。

关键 SQL 写法：

```sql
CREATE TABLE vectors_hnsw (
    id INT PRIMARY KEY,
    owner VARCHAR(32) NOT NULL,
    archived BOOLEAN NOT NULL DEFAULT FALSE,
    vec VECTOR(64),
    VECTOR INDEX idx_vectors_hnsw (vec) WITH (
        distance = l2, type = hnsw, lib = vsag,
        m = 16, ef_construction = 200,
        sync_mode = immediate
    )
) ORGANIZATION = HEAP;
```

```sql
-- 真正改变召回率的开关（会话级，作用于本连接）
SET SESSION ob_hnsw_ef_search = 64;

SELECT id FROM vectors_hnsw
ORDER BY l2_distance(vec, %s) APPROXIMATE
LIMIT 10;
```

## 实测结果（本机 Linux x86_64，2026-12-25）

```text
ob_hnsw_ef_search=1: Recall@10=0.5667, p50=0.774ms, p95=0.801ms
ob_hnsw_ef_search=8: Recall@10=0.5667, p50=0.770ms, p95=0.785ms
ob_hnsw_ef_search=64: Recall@10=0.9633, p50=0.826ms, p95=0.851ms
ob_hnsw_ef_search=200: Recall@10=0.9967, p50=0.919ms, p95=0.938ms
index-level ef_search=64 vs 1 at ob_hnsw_ef_search=64: Recall@10=0.9633 vs 0.9633, identical ids=True
APPROXIMATE plan contains VECTOR INDEX SCAN: True
exact plan contains TABLE FULL SCAN: True
filtered approximate ids (expect only 1, 4): [1, 4]
PASS: session ob_hnsw_ef_search drives Recall@10, index-level ef_search did not, the vector index was used and filters held.
```

注意：延迟数值每次运行都会变（机器、负载、缓存不同）；Recall@10、执行计划标志、两表 id 是否一致与过滤结果是稳定的。

注意：这四组召回率就是「用少量候选换速度」的代价——候选集越小（`ob_hnsw_ef_search` 越小），漏掉真实最近邻的概率越高。参数影响仍然要在自己的数据分布和规模上实测，但**要先确认改的是哪个旋钮**：本机 V1.4.1 上改索引级 `ef_search` 没有任何效果。

## 测试与验收

运行全量测试：

```bash
.venv/bin/python -m unittest discover -s tests -v
```

对应测试 `test_04_hnsw_index_recall_and_explain` 断言：

- 会话 `ob_hnsw_ef_search=1` 的 Recall@K 严格低于 `=200`，且后者 ≥ 0.9（参数确实在起作用）。
- 索引级 `ef_search=64` 与 `=1` 的两张表，在同一会话设置下返回的 Top-K id 列表完全相同（锁住「索引级参数不生效」）。
- 近似查询的 `EXPLAIN` 含 `VECTOR INDEX SCAN`，精确查询含 `TABLE FULL SCAN`。
- 带 `owner` / `archived` 过滤的近似结果只包含允许的行。

## 证明了什么、没证明什么

- 证明了：在当前数据与参数下，会话 `ob_hnsw_ef_search` 越大召回率越高、延迟也略增；索引级 `ef_search` 在本机 V1.4.1 不影响结果；索引确实被使用；过滤条件生效。
- 没证明：通用性能结论、生产级参数调优、过滤选择性很差时的最坏情况、崩溃恢复或并发下的索引一致性（第 09、11 章继续）；也没有证明索引级 `ef_search` 在其他版本或其他索引类型上同样无效——换版本要重新实测。

## C++ 按需补充

只补读当前代码需要的概念：数组在内存中连续存放、引用传参避免拷贝、对象布局对缓存的影响。不需要先学 SIMD 或 VSAG 内部实现。

## 小练习

- 把 `m` 或 `ef_construction` 调大，重新建索引，记录构建耗时和 Recall@10 的变化。
- 换一种数据分布（例如分簇数据）或增大 `K`，再跑一遍四组 `ob_hnsw_ef_search`，看召回率差距是否变化。
- 顺手验证：把索引级 `ef_search` 改成别的值再重跑，确认结果仍然不变；换用 `hnsw_sq` / `hnsw_bq` 重复一次，观察召回率与内存的差别。

---

上一章：[03 · 先算对，再搜快：精确向量检索](03-exact-vectors.md) · 下一章：[05 · 全文检索：关键词为什么不能被向量完全替代](05-full-text.md) · 返回目录：[课程 README](../README.md)
