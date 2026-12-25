# 09：可见性与并发——写入成功后，什么时候能被查到

> **本章状态**：已实现并验证（Linux x86_64，2026-12-25 复核：13 个实验脚本 + 23 项测试全部通过）。实验代码：`seekdb_course/lab09_visibility.py`；测试：`tests/test_chapters_04_13.py`。

## 本章目标

学完能解释：

- “事务提交成功”“普通 SELECT 能读到”“近似向量搜索能搜到”是三个不同时间点。
- 异步向量索引的最终一致语义，以及 `CALL dbms_index_manager.refresh()` 在做什么。
- 怎样用两个连接观察提交隔离。
- 怎样查询刷新状态与向量内存视图。

## 学习：提交 ≠ 索引完成

先区分三条路径：

1. **主表读写**：事务提交后，普通 `SELECT` 读取主表最新已提交数据。
2. **向量索引维护**：HNSW 系列索引有两种维护模式（V1.4.1）：
   - `sync_mode = immediate`：同步维护，提交后按近似搜索语义尽快可见。
   - `sync_mode = async`：异步维护（V1.3.0 起默认）。写入先落主表并返回，后台异步构建索引，近似搜索是**最终一致**，可见延迟一般毫秒级，随写入压力升高。
3. **显式刷新**：`CALL dbms_index_manager.refresh();` 会在租户级异步链路上等待消费进度，使调用前已提交的写入能按异步索引规则被 `APPROXIMATE` / `APPROX` 搜索检索到。高写入压力下可能长时间阻塞，常见用法是一批写入提交后调用一次，而不是每条后都调。

文档明确的其他规则（与实测一致）：

- 普通 `SELECT` 读取主表最新已提交数据，不完全等同于异步向量索引的可见性。
- `DELETE` 提交后，该行在近似搜索结果中立即不再出现。
- `UPDATE` 向量列后，新向量一般在毫秒级内可被近似检索；只修改标量列不改变向量索引。
- 新建索引未指定 `sync_mode` 时默认一般为 `async`；已有索引不会自动切换。

并发方面，本章只做最基础的观察：一个连接未提交的修改，另一个连接看不到；提交后才可见。不要把单次实验当作完整隔离级别证明。

## 动手实验

```bash
cd seekdb-learning
.venv/bin/python -m seekdb_course.lab09_visibility
```

脚本做的事：

1. 建 `vis_immediate` 与 `vis_async` 两张结构相同的堆表，分别用 `sync_mode=immediate` 和 `async` 的 HNSW 索引。
2. 各写入 50 行，提交后立刻用 `APPROXIMATE` 查询 Top-3；对 async 表调用 `CALL dbms_index_manager.refresh()` 后再查一次。
3. 用两个连接验证事务可见性：写连接 `begin()` 后插入但不提交，读连接查不到；提交后读连接查到。
4. 删除 `vis_immediate` 的一行后刷新并确认近似搜索不再返回。
5. 查询 `oceanbase.DBA_OB_CHANGE_STREAM_REFRESH_STAT` 与 `oceanbase.V$OB_VECTOR_MEMORY`。

## 实测结果（本机，2026-12-25）

```text
immediate: after commit approx ids=[1, 2, 3]
immediate: after refresh approx ids=[1, 2, 3]
async: after commit approx ids=[]
async: after refresh approx ids=[1, 2, 3]
other connection sees before/after commit: 0 1
deleted row absent from approximate search: True
refresh stat rows: 1 vector memory used/limit: 54496 33185742848
PASS: immediate/async visibility, refresh and commit isolation were verified.
```

注意：实验向量已改为互不相同（`[1.0, i*0.01, 0.0, 0.0]`），Top-3 固定为 `[1, 2, 3]`，重跑可逐行对照；`vector memory used` 每次运行会变。

这次运行中，异步表在提交后立刻做近似查询确实返回空，`refresh()` 后能查到；但**不能据此保证每次“不 refresh 就一定查不到”**——文档说可见延迟通常毫秒级，取决于写入压力。测试只断言“`refresh()` 后能查到”等稳定语义，不断言“refresh 前一定为空”。

## 测试与验收

`test_09_visibility_and_transactions` 断言：

- immediate 与 async 表在 `refresh()` 后都能通过近似查询返回行。
- 未提交事务对其他连接不可见（计数 0），提交后可见（计数 1）。
- 删除后近似搜索不再返回该行。
- `DBA_OB_CHANGE_STREAM_REFRESH_STAT` 可查询。

## 证明了什么、没证明什么

- 证明了：在当前版本与机器上，写入、提交、刷新与两类查询之间的可见性关系。
- 没证明：完整的事务隔离级别矩阵、高并发压测、崩溃恢复或跨版本升级行为。

## 小练习

- 写一个循环测量“提交到 `refresh()` 后可查”的延迟分布，记录样本数、P50/P95 与写入压力。
- 设计业务规则：用户刚写入记忆就立刻提问时，选 `immediate` 还是 `async` + `refresh()`？写下权衡。

---

上一章：[08 · Agent 记忆：长期记忆不是聊天记录的堆积](08-agent-memory.md) · 下一章：[10 · 数据分支：Fork 能隔离什么，不能隔离什么](10-branching.md) · 返回目录：[课程 README](../README.md)
