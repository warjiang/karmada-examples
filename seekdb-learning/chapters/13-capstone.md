# 13：小项目与选型——seekdb 是否适合你的场景

> **本章状态**：已实现并验证（Linux x86_64，2026-12-25 复核：13 个实验脚本 + 23 项测试全部通过）。实验代码：`seekdb_course/lab13_capstone.py`；测试：`tests/test_chapters_04_13.py`。 这是把前面章节串起来的综合练习。

## 本章目标

学完能交付：

- 一个带过滤、更新、删除/过期和回归测试的小型知识/记忆服务。
- 一份基于证据的选型记录：在哪些条件下选 seekdb，在哪些条件下不选。
- 一套可重复运行的验证与基准方法，而不是口头结论。

## 学习：把“能跑”升级为“可验证”

前面的章节分别练了：

| 章节 | 能力 |
|---|---|
| 00～03 | 地图、SQL 基础、事务、精确向量检索 |
| 04～06 | HNSW 近似检索、全文检索、混合检索 |
| 07～08 | 切片 / Embedding 流水线、Agent 记忆生命周期 |
| 09～11 | 可见性、数据分支、执行计划与基准 |
| 12 | 固定版本源码导读 |

小项目把这些能力组合成一个“可回归”的服务。本章的 `KnowledgeService` 实现（`seekdb_course/lab13_capstone.py`）包含：

- **schema**：`owner`、`project_id`、`doc_id`、`chunk_no`、`body`、`embedding VECTOR(16)`、`archived`、`updated_at`。
- **ingest**：按 `chunk_text(size=80, overlap=20)` 切片，用离线确定性 Embedding 替身生成向量并写入。
- **search**：按 `owner` + `project_id` + `archived = FALSE` 过滤，再按 `l2_distance` 排序取 Top-K。
- **update_document**：把旧版本 chunk 归档，再写入新版本（同一 `doc_id` 的新内容）。
- **forget**：物理删除指定文档的 chunk。
- **count**：按用户统计行数。

## 动手实验

```bash
cd seekdb-learning
.venv/bin/python -m seekdb_course.lab13_capstone
```

脚本的回归场景：

1. alice/proj-a 写入文档 1、2；bob 写入文档 3；alice/proj-b 写入文档 4。
2. 查询 alice/proj-a 的“向量检索 HNSW”，确认结果不包含 bob 的文档。
3. 更新文档 1 为“更新后的内容：只讲事务回滚”，确认旧内容（含 HNSW）不再被检索到，新内容可检索。
4. 遗忘文档 2，确认检索不到。
5. 检查维度不匹配的查询向量会报错。

## 实测结果（本机，2026-12-25）

```text
alice/proj-a hits: [(1, 0), (2, 0)]
dimension mismatch rejected: OperationalError
alice rows: 3 bob rows: 1
PASS: capstone ingest/search/update/forget/isolation regression checks passed.
Selection memo template: compare seekdb vs baseline on features, ops, memory, latency, recall, ecosystem, limits.
```

注意：这里使用的仍是离线确定性 Embedding 替身（见第 07 章），验证的是服务流程与回归测试，不代表真实语义检索质量；替换成真实模型后需要用同一套测试重新验证。

## 选型记录模板

对照基线（例如 PostgreSQL + pgvector）时，至少记录：

- **功能匹配度**：是否需要全文 + 向量 + 混合检索、Fork/DIFF/MERGE、库内 AI 函数。
- **运维与部署**：本地独立运行时 vs 服务端部署、备份恢复、升级路径。
- **资源与性能**：内存占用（HNSW 常驻内存）、延迟与召回、构建成本（参考第 11 章方法）。
- **生态与限制**：MySQL 兼容性边界、扩展语法（如 `APPROXIMATE`、`DBMS_HYBRID_SEARCH`、`FORK TABLE`、`DIFF/MERGE TABLE`）、实验特性风险。
- **结论与适用条件**：写清楚“在我们的数据规模、查询模式和运维能力下，采用/不采用，因为……”，并列出尚未验证的事项。

## 测试与验收

`test_13_capstone_service` 断言：

- 查询结果只包含当前用户/项目；bob 的记录不出现。
- 更新后旧内容不再被检索到，新内容可检索。
- 遗忘后文档不再被检索到。
- 维度不匹配被数据库拒绝。

## 证明了什么、没证明什么

- 证明了：你的项目在明确条件下可用、可回归、可测量。
- 没证明：它是生产级系统。上线前还需要权限与安全审计、监控告警、备份恢复演练、容量规划与长期维护计划；也未验证真实 Embedding 模型效果与库内 AI 函数。

## 结课自检

1. 我能否用自己的话解释 seekdb 和 Embedding 模型、生成模型、应用各自负责什么？
2. 我能否先写预测，再用实验验证，并说清结果证明了什么、没证明什么？
3. 我能否在遇到问题时先看日志与执行计划，而不是直接重装或删数据？
4. 我是否知道哪些功能当前版本还是实验特性，生产使用前要再核对文档？

如果都能回答，恭喜完成这条 14 章学习路线。接下来可以回到真实业务里，用同样的“问题 → 预测 → 实验 → 测试 → 结论 → 未验证边界”节奏继续迭代。

---

上一章：[12 · 关键源码导读：一条 SQL 从接口到执行器](12-source-reading.md) · 下一章：[C++ 小桥：从距离函数到绑定层](cpp-bridge.md) · 返回目录：[课程 README](../README.md)
