# 08：Agent 记忆——长期记忆不是聊天记录的堆积

> **本章状态**：已实现并验证（Linux x86_64，2026-12-25 复核：13 个实验脚本 + 23 项测试全部通过）。实验代码：`seekdb_course/lab08_memory.py`；测试：`tests/test_chapters_04_13.py`。

## 本章目标

学完能解释：

- 长期记忆和“把聊天记录全存进去”有什么区别。
- 用户/项目隔离、写入、更新、过期、遗忘分别需要什么机制。
- 为什么过滤必须在应用层显式写，不能假设数据库自动做行级权限。

## 学习：记忆是带生命周期和归属的数据

一个可用的 Agent 记忆通常至少要回答这些问题：

| 问题 | 需要的数据或机制 |
|---|---|
| 这是谁的记忆？ | `owner` / `project_id` 等归属列，并在每次查询显式过滤 |
| 记什么、什么时候记？ | 写入策略：抽取事实、偏好、任务状态；避免把所有对话原文塞进去 |
| 旧信息怎么更新？ | 用主键或业务键更新；或写入新版本并归档旧版本 |
| 什么时候失效？ | `expires_at`、`archived` 或软删除标记；过期记录不参与检索 |
| 怎样真正忘掉？ | 删除/归档流程 + 验证查询不可见；必要时清理向量索引 |
| 重复或冲突怎么办？ | 去重键、冲突检测、人工/规则裁决 |

seekdb 提供关系表、`VECTOR` 列、HNSW 索引、事务；它不会替你决定“什么该记、什么该忘”，也不会因为你忘了写 `WHERE owner = %s` 就自动阻止串用户。

本实验的表结构（`create_memory_table`）：

```sql
CREATE TABLE memories (
    id INT PRIMARY KEY,
    owner VARCHAR(64) NOT NULL,
    project_id VARCHAR(64) NOT NULL,
    kind VARCHAR(32) NOT NULL,
    content TEXT NOT NULL,
    embedding VECTOR(16),
    importance INT NOT NULL DEFAULT 0,
    dedupe_key VARCHAR(64) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    expires_at TIMESTAMP NULL,
    archived BOOLEAN NOT NULL DEFAULT FALSE,
    UNIQUE KEY uk_memories_dedupe (dedupe_key)
) ORGANIZATION = HEAP;
```

- `dedupe_key = sha256(owner|project|kind|content)`，用 `INSERT ... ON DUPLICATE KEY UPDATE` 让重复写入更新原记录而不是新增一行。
- 检索条件固定带 `owner`、`project_id`、`archived = FALSE`、`(expires_at IS NULL OR expires_at > now)`。
- 本章使用精确距离排序（数据量小），便于把注意力放在生命周期而不是 ANN 参数上。

## 动手实验

```bash
cd seekdb-learning
.venv/bin/python -m seekdb_course.lab08_memory
```

脚本用 `DeterministicEmbedder`（见第 07 章）生成向量，写入两个用户、两个项目、含过期时间和重复内容的 5 条记忆，然后依次验证：检索过滤、重复写入、更新内容、归档、物理删除，以及故意去掉 `owner` 过滤时会发生什么。

## 实测结果（本机，2026-12-25）

```text
alice/proj-a hits: [(1, 'preference'), (2, 'fact')]
row count after duplicate write: 5
after update: [(1, '我现在改喝拿铁了'), (2, '我的项目使用 seekdb 做向量检索')]
remaining ids and archived flags: ((1, 0), (2, 1), (3, 0), (5, 0))
rows visible without owner filter (application responsibility): 3
PASS: ownership, update, expiry, archive, delete and dedupe were verified.
```

- 查询 alice/proj-a 时，bob 的记忆（3）、另一个项目的记忆（4）、过期记忆（5）都没有出现。
- 重复写入同一内容后总行数仍是 5，说明去重键生效。
- 更新 id=1 后能检索到新内容“拿铁”。
- 归档 id=2 后 `archived=1` 且不再出现在检索结果；物理删除 id=4 后该行不存在。
- 去掉 `owner` 过滤会看到 3 条记录——这就是应用层过滤责任的反面示例。

## 测试与验收

`test_08_memory_lifecycle` 断言：

- 检索结果只包含当前用户/项目、未归档、未过期的记忆。
- 重复写入不增加行数。
- 更新后的内容可检索；归档与删除后不可检索/不存在。

## 证明了什么、没证明什么

- 证明了：在当前 schema 与查询逻辑下，归属、更新、过期、归档、删除与去重行为符合预期。
- 没证明：并发写入下的冲突解决、长期运行后的存储增长、真实对话里“什么值得记”的抽取策略效果。

## 小练习

- 把“更新同一行”改成“追加新版本 + 归档旧版本”，比较可追溯性和查询复杂度。
- 给 `importance` 加一个加权排序规则，观察它和距离如何共同影响结果。

---

上一章：[07 · 真实 Embedding 与 RAG](07-rag.md) · 下一章：[09 · 可见性与并发：写入成功后什么时候能被查到](09-visibility.md) · 返回目录：[课程 README](../README.md)
