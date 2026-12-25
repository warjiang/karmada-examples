# 资料与版本证据

核对日期：2026-12-04。技术结论优先看匹配版本的包、源码和官方文档；
不把浮动的 develop 分支当成已经安装的稳定版本。

## 1. 安装包与 API

```text
https://pypi.org/project/pylibseekdb/
https://pypi.org/pypi/pylibseekdb/json
```

通过官方 PyPI JSON 确认并安装 `1.4.1.post2`，最初验证所用 wheel：

```text
pylibseekdb-1.4.1.post2-cp312-abi3-macosx_15_0_arm64.whl
SHA256: e5ec4f9af9dfde3616093545ec4f145a45002e20bd5ee6b52d4f19a4dff005f1
PyPI upload: 2026-11-26T03:23:24.504196Z
```

包说明描述了独立本地运行时、`SeekdbInstance` 生命周期、Unix socket、
PyMySQL 连接参数与升级的逻辑导出/导入方式。
版本变更后应重新核对接口，不要直接用新 wheel 打开旧版本数据目录。

## 2. 安装包自带的版本证据

```text
.venv/lib/python3.12/site-packages/pylibseekdb/BUILD-INFO.json
bindings_commit: 0d1cd473db05b37f51496116ca4b7187545f5eb6
seekdb_commit: ab58f3d233bc77481ef409cef7c42abc59326902
engine_version: 1.4.1.0
```

固定版本源码入口：

```text
https://github.com/oceanbase/seekdb-bindings/blob/0d1cd473db05b37f51496116ca4b7187545f5eb6/python/src/bindings.cpp
https://github.com/oceanbase/seekdb-bindings/blob/0d1cd473db05b37f51496116ca4b7187545f5eb6/lib/include/seekdb/seekdb.h
https://github.com/oceanbase/seekdb/tree/ab58f3d233bc77481ef409cef7c42abc59326902
```

课程编写时已阅读 `bindings.cpp`；没有下载、完整阅读或编译 seekdb 引擎仓库。
课程的 C++ 距离函数是独立教学示例，不能当作上述源码的摘录。

## 3. 后续查询官方文档的入口

```text
https://docs.seekdb.ai/
https://docs.seekdb.ai/seekdb/zh-CN/changelog/
https://docs.seekdb.ai/seekdb/zh-CN/vector-index-overview/
https://github.com/oceanbase/pyseekdb
```

后续章节涉及异步向量索引、分支合并、实验特性时，会重新查对应版本再写测试。
目前没有声称那些章节已经验证。

## 4. 04～13 章实验依据（2026-12-25）

04～13 章实验与测试实现时，核对了 docs.seekdb.ai 的 V1.4.1 中文文档（页面顶部标注「版本：V1.4.1」），主要入口：

```text
https://docs.seekdb.ai/seekdb/zh-CN/vector-index-overview/
https://docs.seekdb.ai/seekdb/zh-CN/hnsw-index/
https://docs.seekdb.ai/seekdb/zh-CN/vector-similarity-search/
https://docs.seekdb.ai/seekdb/zh-CN/full-text-search/
https://docs.seekdb.ai/seekdb/zh-CN/hybrid-search/
https://docs.seekdb.ai/seekdb/zh-CN/fork-database-overview/
https://docs.seekdb.ai/seekdb/zh-CN/fork-table-overview/
https://docs.seekdb.ai/seekdb/zh-CN/diff-and-merge-table-overview/
https://docs.seekdb.ai/seekdb/zh-CN/dbms-index-manager-refresh/
https://docs.seekdb.ai/seekdb/zh-CN/vector-index-memory-management/
https://docs.seekdb.ai/seekdb/zh-CN/ai-embed-function/
https://docs.seekdb.ai/seekdb/zh-CN/ai-rerank/
```

实测记录（Linux x86_64、本仓库锁文件依赖）：

- 全文分词器 `SPACE`、`BENG`、`NGRAM`、`IK` 可用；本机 V1.4.1 构建指定 `PARSER JIEBA` 会报 `Function JIEBA is not defined`，因此实验使用 `SPACE` / `NGRAM` / `IK`。
- `DBMS_HYBRID_SEARCH.SEARCH` / `GET_SQL`、`FORK TABLE` / `FORK DATABASE`、`DIFF TABLE` / `MERGE TABLE`、`CALL dbms_index_manager.refresh()`、`oceanbase.V$OB_VECTOR_MEMORY`、`oceanbase.DBA_OB_CHANGE_STREAM_REFRESH_STAT` 均在上述版本实测可用。
- 第 07 章为避免依赖外部模型与凭据，使用离线确定性 Embedding 替身（`seekdb_course/embedding.py`）验证切片、写入、检索和引用流程；未调用 `AI_EMBED` / `AI_RERANK`，不声称真实模型语义质量。
- 索引级 `ef_search`：V1.4.1 文档（hnsw-index）把它列为建索引参数，默认 64；本机实测它会写进 DDL（`SHOW CREATE TABLE` 可见 `EF_SEARCH = 1`）但**不改变检索结果**——`ef_search=1` 与 `200` 的两张表在同一会话设置下 Top-K id 完全相同。真正生效的是会话变量 `ob_hnsw_ef_search`（默认 64，设为 `0` 报 1231）：2000×64 维、30 条查询下 Recall@10 依次为 0.5667 / 0.5667 / 0.9633 / 0.9967（ef = 1 / 8 / 64 / 200）。`/*+ SET_VAR(ob_hnsw_ef_search=N) */` 未改变召回率，未能复现文档描述的查询级参数。换版本或换索引类型需重新实测。

