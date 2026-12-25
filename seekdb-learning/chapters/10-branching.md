# 10：数据分支——Fork 能隔离什么，不能隔离什么

> **本章状态**：已实现并验证（Linux x86_64，2026-12-25 复核：13 个实验脚本 + 23 项测试全部通过）。实验代码：`seekdb_course/lab10_branching.py`；测试：`tests/test_chapters_04_13.py`。 Fork Table / Fork Database 在早期版本中曾标注为实验特性，生产使用前请核对当前版本文档。

## 本章目标

学完能解释：

- Fork Table / Fork Database 的“快照一致性”和“读写隔离”是什么意思。
- 怎样在副本上修改，再用 `DIFF TABLE` 看差异、用 `MERGE TABLE` 合并。
- 合并策略 `FAIL` / `THEIRS` / `OURS` 各自做什么，以及 `MERGE TABLE` 不会做什么。
- Fork 和 DIFF/MERGE 的限制，特别是向量列、索引与删除语义。

## 学习：像分支一样管理数据，但不是 Git

**Fork Table**（`FORK TABLE 源表 TO 目标表`）在系统自动选取的一致性快照时刻创建源表的副本：

- 目标表逻辑上等价于源表在该时刻的数据视图。
- 之后源表与目标表相互独立，对任一方的写入不影响另一方。
- 目标表必须不存在；Fork 期间与 DDL 互斥，源表可继续 DML。
- 限制（V1.4.1 文档）：不支持内部表、临时表、触发器、外键、回收站中的表；不支持语义索引、IVF 索引、空间索引；不支持对含全局索引的分区表 Fork；源表含 HNSW 向量索引时可能带来额外内存压力。

**Fork Database**（`FORK DATABASE 源库 TO 目标库`）对库内所有用户表使用同一快照版本，保证多表关联与库内外键一致；目标库继承字符集、排序规则等属性。库级限制包括：目标库必须不存在、不支持系统库、不支持包含存储过程/包/触发器/序列/Outline 的库等。

**DIFF TABLE** 与 **MERGE TABLE**：

```sql
DIFF TABLE incoming_table AGAINST current_table;

MERGE TABLE incoming_table INTO current_table STRATEGY {FAIL | THEIRS | OURS};
```

关键语义（已实测）：

- 两张表都必须有主键，且列名、类型、顺序完全一致。
- 按主键逐行比较：主键相同但非主键值不同算冲突；只在一张表出现的行算该表独有；完全相同不出现在 DIFF 结果里。
- `DIFF TABLE` 只读；结果中同一主键的冲突会显示两行（先 `current_table`，再 `incoming_table`）。
- `MERGE TABLE` 只插入新行或处理冲突，**不会删除** `current_table` 中独有、而 `incoming_table` 中不存在的行。
- `MERGE TABLE` 在单个事务中执行，失败整体回滚；`FAIL` 策略遇到冲突报错。
- 官方文档说明用于对比或合并的表不支持向量或 UDT 列；本课程实验按文档只使用纯标量表。当前实现对参与表做全量扫描，数据量大时开销高。
- `DIFF TABLE` / `MERGE TABLE` 是 seekdb 扩展语法，不兼容 MySQL/Oracle 标准 SQL。

## 动手实验

```bash
cd seekdb-learning
.venv/bin/python -m seekdb_course.lab10_branching
```

脚本依次验证：

1. 基线表 `branch_current` 写入 `(1,Alice,80)`、`(2,Bob,90)`、`(3,Charlie,70)`，Fork 出 `branch_incoming`。
2. 在副本上改 id=1 分数为 85、删除 id=2、新增 `(4,David,95)`，确认源表不变。
3. 执行 `DIFF TABLE branch_incoming AGAINST branch_current`。
4. 分别测试 `MERGE ... STRATEGY THEIRS`、`OURS`、`FAIL`。
5. 建库 `db_src` 与表 `t1`，`FORK DATABASE db_src TO db_fork`，验证快照一致与写入隔离；再 Fork 到已存在的目标库确认报错。

## 实测结果（本机，2026-12-25）

```text
source after branch edits (must be unchanged): ((1, 'Alice', 80), (2, 'Bob', 90), (3, 'Charlie', 70))
DIFF rows: ((b'test.branch_current', 'INSERT', 1, 'Alice', 80), (b'test.branch_incoming', 'INSERT', 1, 'Alice', 85), (b'test.branch_current', 'INSERT', 2, 'Bob', 90), (b'test.branch_incoming', 'INSERT', 4, 'David', 95))
after MERGE THEIRS: ((1, 'Alice', 85), (2, 'Bob', 90), (3, 'Charlie', 70), (4, 'David', 95))
after MERGE OURS: ((1, 'Alice', 80), (2, 'Bob', 90), (3, 'Charlie', 70))
MERGE FAIL rejected conflict: OperationalError
db_fork initial: ((1, 10),) db_src after fork write: ((1, 10),)
FORK to existing database rejected: ProgrammingError
PASS: Fork/DIFF/MERGE and Fork Database isolation were verified.
```

注意 `DIFF` 的结果：

- id=1 在两张表都存在但分数不同，所以返回两行（先 current 的 80，再 incoming 的 85）。
- id=2 只在 current 中存在，返回一行。
- id=4 只在 incoming 中存在，返回一行。
- id=3 完全相同，不出现。
- `MERGE THEIRS` 后 id=2 仍然保留——删除不会通过 MERGE 同步删除。

## 测试与验收

`test_10_fork_diff_merge` 断言：

- Fork 后源表数据不变；DIFF 覆盖 id 1/2/4。
- `THEIRS` 覆盖冲突值并插入新增行、保留 current 独有行；`OURS` 保留 current 冲突值。
- `FAIL` 报错且目标表回滚为原值。
- `FORK DATABASE` 后目标库与源库写入隔离；Fork 到已存在库报错。

## 证明了什么、没证明什么

- 证明了：在当前版本下，Fork 的快照隔离语义与 DIFF/MERGE 的基本行为。
- 没证明：大规模表 Fork 的性能、并发 Fork 与 DDL 竞争、崩溃时后台 Fork 过程的恢复、含向量列参与 DIFF/MERGE 的行为（文档声明不支持，未纳入测试）。

## 小练习

- 用 Fork 设计“在副本里改标注 → 人工审核 DIFF → MERGE 回基线”的流程，列出审核字段。
- 如果业务需要把向量列纳入差异审核，你会怎么改设计？

---

上一章：[09 · 可见性与并发：写入成功后什么时候能被查到](09-visibility.md) · 下一章：[11 · 执行计划与基准：慢在哪里，怎样做公平测试](11-benchmark.md) · 返回目录：[课程 README](../README.md)
