# 11：执行计划与基准——慢在哪里，怎样做公平测试

> **本章状态**：已实现并验证（Linux x86_64，2026-12-25 复核：13 个实验脚本 + 23 项测试全部通过）。实验代码：`seekdb_course/lab11_benchmark.py`；测试：`tests/test_chapters_04_13.py`。

## 本章目标

学完能解释：

- 怎样用 `EXPLAIN` 看一条查询大致会怎么执行，而不是只看 SQL 文本猜。
- 基准测试要固定哪些变量，才能让结果有意义。
- 为什么 6 行数据上的耗时不能用来宣称性能优势。
- 怎样报告延迟分位数（P50/P95/P99）、吞吐、内存与索引构建时间。

## 学习：先问“测什么”，再问“多快”

`EXPLAIN` 会把执行计划以文本形式返回。本课程已实测看到的算子包括 `TABLE FULL SCAN`、`TOP-N SORT`、`VECTOR INDEX SCAN`、`TEXT RETRIEVAL SCAN`（具体名称以当前版本输出为准）。它回答“计划怎么做”，不等于实际耗时；要确认索引是否生效，也要看过滤条件是否被下推。

做基准测试前先写下：

1. **问题**：例如“精确搜索 vs HNSW 近似搜索，在 2000 条 64 维向量、Top-10、相同数据下，延迟与召回率如何权衡？”
2. **固定变量**：数据生成方式与随机种子、数据规模、向量维度、距离算法、索引参数、查询集合、seekdb 版本、硬件与是否容器、冷/热启动。
3. **指标**：
   - 正确性：Recall@K（以精确结果为 oracle）。
   - 延迟：每次查询耗时，报告中位数、P95、P99，而不只是平均值；区分首次（冷）与预热后（热）。
   - 资源：向量内存占用（`oceanbase.V$OB_VECTOR_MEMORY` 的 `VECTOR_MEM_USED` / `VECTOR_MEM_LIMIT`）。
   - 构建成本：建索引耗时、写入后索引维护耗时。
4. **排除干扰**：课程实验里的引擎启动/关闭可能需要数秒到数十秒，计时时不要把它们混进单条查询延迟；测试期间避免其他重负载任务。

## 动手实验

```bash
cd seekdb-learning
.venv/bin/python -m seekdb_course.lab11_benchmark
```

`lab11_benchmark.py` 复用 `lab04_hnsw` 的数据生成和查询函数：

- 默认参数：`n=2000, dim=64, queries=30, k=10, seed=42`。
- 建 `bench_exact` 与 `bench_hnsw` 两张表，写入相同数据（HNSW 索引 `sync_mode=immediate`）。
- 分别对精确查询和 `APPROXIMATE` 查询计时，输出 P50/P95/P99、Recall@K、`EXPLAIN` 是否走索引/全表扫描、向量内存用量。
- `run_benchmark()` 返回结构化字典，`format_report()` 输出 Markdown 报告；测试用较小参数调用同一函数验证结构。

## 实测结果（本机，2026-12-25）

```text
## Benchmark report
platform: Linux-6.12.95+deb12-amd64-x86_64-with-glibc2.36
python: 3.12.16
engine: 5.7.25-OceanBase seekdb-v1.4.1.0
data: n=2000, dim=64, queries=30, k=10, seed=42
| config | Recall@K | p50 ms | p95 ms | p99 ms | index scan | full scan |
|---|---:|---:|---:|---:|---|---|
| exact_full_scan | 1.0000 | 1.887 | 1.939 | 3.014 | False | True |
| hnsw_approx | 0.9633 | 0.780 | 0.848 | 2.119 | True | False |
vector memory used/limit: 2378640 / 33185742848 bytes
Note: timing includes engine/client overhead and is only valid for this machine, version, dataset and parameters.
PASS: reproducible benchmark report produced with EXPLAIN and memory stats.
```

注意：延迟与内存数值每次运行都会变；Recall@K 与 `index scan` / `full scan` 标志是稳定的。

说明：这只是**本机、本次数据与参数**下的观察结果（精确查询 Recall 1.0；HNSW 查询 Recall@10 约 0.9633；延迟数值见上表，每次运行会变），不能推广为 seekdb 的通用性能结论。延迟包含客户端/驱动开销，样本只有 30 条，也没有测并发吞吐。

## 测试与验收

`test_11_benchmark_report` 用 `n=400, dim=16, queries=10, k=5` 调用 `run_benchmark()` 并断言：

- 精确查询计划含 `TABLE FULL SCAN`，近似查询含 `VECTOR INDEX SCAN`。
- HNSW Recall@K ≥ 0.8，P50 大于 0。
- 报告包含向量内存字段，`format_report()` 输出包含 `Benchmark report`。

## 证明了什么、没证明什么

- 证明了：在记录的硬件、版本、数据和参数下，这组查询的延迟/召回/内存表现；基准脚本可重复运行。
- 没证明：生产规模、混合读写负载、不同硬件、不同维度/分布下的通用性能，也不是官方认证或生产容量规划依据。

## C++ 按需补充

如果读性能分析工具输出，再了解调用栈、缓存行、向量化/SIMD 的基本概念；先能把“时间花在哪一层”说清楚，再决定要不要读实现。

## 小练习

- 把 `n` 从 2000 扩大到 10000，先预测精确与近似查询的耗时比，再实测对照。
- 把查询次数增加到 200，观察 P99 与 P50 的差距，并记录测量方法。

---

上一章：[10 · 数据分支：Fork 能隔离什么，不能隔离什么](10-branching.md) · 下一章：[12 · 关键源码导读：一条 SQL 从接口到执行器](12-source-reading.md) · 返回目录：[课程 README](../README.md)
