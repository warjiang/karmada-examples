# 进度与验证

## 已交付的课程内容

- 已准备：14 章路线、00～03 章讲义、04～13 章实验与测试、C++ 入门与绑定层导读。
- 已创建：13 组 Python 实验（`lab01`～`lab13`）、23 项自动化测试、独立 C++ 距离示例。
- 固定依赖：pylibseekdb 1.4.1.post2、PyMySQL 1.2.4；使用 `uv.lock` 重建环境。
- 第 07 章使用离线确定性 Embedding 替身验证流程，不依赖外部模型或 API Key。
- 个人学习进度请另行填写练习记录；实验预先验证通过不代表读者已经学完。

## 最初验证：2026-12-04

验证环境：macOS / Apple Silicon，Python 3.12.9。

- 已验证：第 01 章真实数据库中文写入与查询。
- 已验证：第 02 章部分更新回滚、完整更新提交。
- 已验证：第 03 章精确向量距离与排序，结果 ID 为 `[1, 2, 4]`。
- 已验证：整理后的 13 项自动化测试全部通过，正常重启测试独立管理自己的实例。
- 已验证：C++ 使用 C++17、`-Wall -Wextra -Werror` 编译成功；距离、自距离、错误维度检查通过。
- 已验证：Python 源码编译检查通过；测试结束后未发现该课程目录相关的引擎进程。

成功实例报告：

```text
5.7.25-OceanBase seekdb-v1.4.1.0
```

最终完整测试命令与摘要：

```text
.venv/bin/python -m unittest discover -s tests -v
Ran 13 tests in 6.014s
OK
```

该时间包含测试环境生命周期，只是本次运行耗时，不是数据库查询性能指标。
测试包含：正常重启持久化、目录范围保护、归档过滤、中文往返、提交后新连接读回、
主键冲突、Python 对照的精确距离/排序、用户过滤、SQL 参数转义、回滚、
SELECT 1、空结果、错误维度。

## 仓库迁移复验：2026-12-25

在独立 Git worktree 的 `seekdb-learning/` 中新建虚拟环境和实验数据目录，
未复制之前的数据库、日志、缓存或虚拟环境。使用 Python 3.12.9 和相同锁文件，
未升级依赖。复验平台仍为 macOS / Apple Silicon。

- `uv sync --frozen --cache-dir .cache/uv`：成功安装固定依赖。
- 第 01 章：中文写入和读回断言通过，版本返回 `seekdb-v1.4.1.0`。
- 第 02 章：回滚后 `(100, 50)`、提交后 `(70, 80)`，断言通过。
- 第 03 章：Top-3 为 `[1, 2, 4]`，距离与 Python 对照一致。
- `python -m unittest discover -s tests -v`：13 项通过，本次总耗时 5.510 秒。
- C++17、`-Wall -Wextra -Werror`：编译通过；正常距离、自距离、错误维度检查通过。
- Python 源码编译检查通过；课程相对文档链接及生成物忽略规则检查通过。

真实引擎实验在允许本地子进程和 Unix socket 的环境完成。
上述测试耗时包含实例生命周期，不能作为查询性能指标。
公开记录仅保留脱敏结论，不附原始运行日志。

## 04～13 章实现与验证：2026-12-25

验证环境：Linux x86_64，Python 3.12.16，`pylibseekdb==1.4.1.post2`、`PyMySQL==1.2.4`，引擎 `5.7.25-OceanBase seekdb-v1.4.1.0`。

- `lab04_hnsw`：HNSW 索引 + `APPROXIMATE` 走 `VECTOR INDEX SCAN`，精确查询走 `TABLE FULL SCAN`；2000 条 64 维数据、30 条查询下 `Recall@10=0.9633`；过滤条件不泄漏其他用户/归档记录。
- `lab05_fulltext`：SPACE 不切分连续中文、IK/NGRAM 可命中中文；同义词（取消/撤销）不命中；`TEXT RETRIEVAL SCAN` 确认全文索引生效。本机构建不支持 `PARSER JIEBA`，实验使用 SPACE/NGRAM/IK。
- `lab06_hybrid`：`DBMS_HYBRID_SEARCH.SEARCH` / `GET_SQL` 可用；RRF 权重变化改变分数；标量过滤需同时放进 `query.bool.filter` 与 `knn.filter`，否则另一分支可能返回不符合过滤条件的行。
- `lab07_rag`：离线确定性 Embedding 替身跑通切片→写入→检索→引用；维度不匹配报错。仅验证流程，不代表真实模型语义效果。
- `lab08_memory`：归属/项目/过期过滤、重复写入去重、更新、归档、删除均通过断言。
- `lab09_visibility`：异步索引写入后立即近似查询可能为空，`CALL dbms_index_manager.refresh()` 后可查到；未提交数据对其他连接不可见，提交后可见；删除后近似搜索不再返回。
- `lab10_branching`：Fork Table 隔离、DIFF 冲突/独有行、MERGE THEIRS/OURS、FAIL 报错并回滚、Fork Database 快照隔离均通过。
- `lab11_benchmark`：固定数据/参数输出 P50/P95/P99、Recall@K、向量内存；本次示例 exact p50≈1.94ms（Recall 1.0），HNSW p50≈0.83ms（Recall 0.9633），仅代表本机本次配置。
- `lab12_source_reading`：`BUILD-INFO.json` 的 bindings/seekdb commit 与 `SOURCES.md` 一致；确认当前路径为 pylibseekdb 管生命周期 + PyMySQL 执行 SQL。
- `lab13_capstone`：小项目 ingest/search/update/forget、跨用户隔离、维度报错回归通过。
- 全量测试：`.venv/bin/python -m unittest discover -s tests -v` → 23 项全部通过（约 7.5s）。

### 复核与修正（2026-12-25）

- 在全新目录重建环境后重跑：13 个实验脚本退出码均为 0，并连跑两遍逐行比对输出；`.venv/bin/python -m unittest discover -s tests -v` 23 项全部通过。
- `lab09_visibility` 原先 50 行向量完全相同，距离并列导致 Top-3 命中 id 每次不同；已改为互不相同向量（`[1.0, i*0.01, 0.0, 0.0]`），Top-3 稳定为 `[1, 2, 3]`。
- `lab11_benchmark` 的延迟与内存数值每次运行会变（示例：exact p50≈1.9ms、Recall 1.0；HNSW p50≈0.8ms、Recall@10 0.9633）；Recall 与执行计划标志稳定。
- `lab04_hnsw` 原先用两张表、不同索引级 `ef_search` 做参数对比，实测两者结果完全相同：索引级 `ef_search` 会写进 DDL 但不改变检索结果。已改为单表 + `SET SESSION ob_hnsw_ef_search = 1 / 8 / 64 / 200` 驱动对比（Recall@10 依次为 0.5667 / 0.5667 / 0.9633 / 0.9967），并新增断言：两组会话设置下召回率严格递增、索引级 `ef_search` 不同的两张表返回的 Top-K id 列表完全相同。讲义与测试已同步，23 项测试仍全部通过。

## 运行与记录边界

- 受限执行环境曾因本地进程或 Unix socket 权限导致启动失败；
  在允许这些操作的环境重跑成功。`code=-1` 本身不能唯一定位原因。
- 数据目录会保留，多次运行会增加磁盘占用；本课程没有自动清理脚本。
- 原始日志、数据库文件、个人路径与环境信息不随课程发布。
- 后续只需按章运行，不必为了开始第一课把所有测试重复执行很多遍。

这是一份可复现实验的记录，不是生产认证，也不是大规模性能测试报告。
