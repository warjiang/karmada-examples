# 12：关键源码导读——一条 SQL 从接口到执行器

> **本章状态**：已实现并验证（Linux x86_64，2026-12-25 复核：13 个实验脚本 + 23 项测试全部通过）。实验代码：`seekdb_course/lab12_source_reading.py`；测试：`tests/test_chapters_04_13.py`。 源码阅读本身是学习任务，脚本验证的是固定版本证据、运行时 API 与两条路径的区分。

## 本章目标

学完能画出并解释：

- 本课程实际使用的两条路径：`pylibseekdb` 管生命周期、`PyMySQL` 执行 SQL。
- 从 Python 调用到本地 seekdb 引擎的大致调用链。
- 读关键函数时的固定问题清单：输入、输出、可能怎样失败、资源归谁、何时释放。
- 哪些结论来自读过的源码，哪些只是高层推测。

## 学习：先固定版本，再画调用链

根据 `seekdb-learning/SOURCES.md` 与实测读取的 `.venv/lib/python3.12/site-packages/pylibseekdb/BUILD-INFO.json`：

```text
pylibseekdb 1.4.1.post2
bindings_commit: 0d1cd473db05b37f51496116ca4b7187545f5eb6
seekdb_commit:  ab58f3d233bc77481ef409cef7c42abc59326902
engine_version: 1.4.1.0

https://github.com/oceanbase/seekdb-bindings/blob/0d1cd473db05b37f51496116ca4b7187545f5eb6/python/src/bindings.cpp
https://github.com/oceanbase/seekdb-bindings/blob/0d1cd473db05b37f51496116ca4b7187545f5eb6/lib/include/seekdb/seekdb.h
https://github.com/oceanbase/seekdb/tree/ab58f3d233bc77481ef409cef7c42abc59326902
```

本课程的两条路径（与第 00 章、C++ 小桥呼应）：

```text
课程当前路径：
  Python 实验
    ├─ pylibseekdb.open()/close() ── C/C++ 绑定 ── 管理本地 seekdb 运行时
    └─ PyMySQL ── 本地 Unix socket / MySQL 协议 ── seekdb 引擎

原生接口可选路径：
  instance.connect() → C++ Connection / Cursor → C 驱动 → 本地 seekdb
```

注意：`Cursor::execute` 是原生接口路径的阅读入口，**不是**当前课程 PyMySQL 查询的必经函数。做源码导读时始终标明“真实执行路径”和“对照学习路径”。

建议按这个顺序读（每次只读当前问题需要的一段）：

1. **绑定层对象与生命周期**：`SeekdbInstance`、`InstanceState`、`Connection`、`Cursor` 如何持有资源、如何释放；`~Connection()`、禁止拷贝、`std::shared_ptr`、`std::move` 分别在解决什么问题。
2. **C 接口与错误返回**：C API 返回码怎样转成 C++ / Python 错误；不要假设整个引擎都使用异常。
3. **SQL 进入引擎之后**：解析、优化、执行计划、算子（表扫描、排序、向量索引/全文索引检索）的大致分层。只跟踪一条具体 SQL，不试图一次读完整个仓库。
4. **向量与全文索引实现**：HNSW 参数与索引维护、全文分词与倒排结构；需要时再进入 VSAG 或索引实现细节。

## 动手实验

```bash
cd seekdb-learning
.venv/bin/python -m seekdb_course.lab12_source_reading
```

脚本做的事：

1. 定位已安装 `pylibseekdb` 的 `BUILD-INFO.json`，核对 `bindings_commit`、`seekdb_commit`、`engine_version`。
2. 检查 `SOURCES.md` 中确实包含同样的固定版本信息。
3. 检查 `pylibseekdb` 暴露了 `open`、`close`、`SeekdbInstance`、`Connection`、`Cursor`、`connection_options`。
4. 启动一个隔离实验，读取引擎版本和 `connection_options()` 的键，确认当前路径是本地 Unix socket（`unix_socket` + `user`）。
5. 打印两条调用链，提醒区分 PyMySQL 路径与原生 `Cursor::execute` 路径。

## 实测结果（本机，2026-12-25）

```text
Pinned package evidence:
  bindings_commit: 0d1cd473db05b37f51496116ca4b7187545f5eb6
  seekdb_commit: ab58f3d233bc77481ef409cef7c42abc59326902
  engine_version: 1.4.1.0
Package version: 1.4.1.post2
Engine platform: {'arch': 'x86_64', 'build_config': 'O2,line_tables_only,package', 'glibc': '2.28', 'os': 'linux', 'required_glibc': '2.28'}
pylibseekdb attributes checked: open, close, SeekdbInstance, Connection, Cursor, connection_options
Current course path:
  Python lab
    |- pylibseekdb.open()/close() -> C/C++ binding -> manages local seekdb runtime
    |- PyMySQL -> local Unix socket / MySQL protocol -> seekdb engine

Optional native path (for source reading only):
  instance.connect() -> C++ Connection / Cursor -> C driver -> local seekdb
Runtime engine version: 5.7.25-OceanBase seekdb-v1.4.1.0
connection_options keys: ['unix_socket', 'user']
PASS: pinned evidence, SOURCES.md, runtime API and both query paths were checked.
```

## 测试与验收

`test_12_source_evidence` 断言：

- 已安装包的 `bindings_commit`、`seekdb_commit` 与预期一致。
- `SOURCES.md` 包含同样的 commit 字符串。
- `pylibseekdb` 暴露预期对象/函数。

源码阅读部分请自行完成并记录：

- 不看资料画出两条查询路径，并指出 `Cursor::execute` 属于哪一条。
- 解释 `~Connection()`、`Connection(const Connection&) = delete`、`std::shared_ptr`、`std::move` 各自解决什么问题（允许类比 Python，但注明差异）。
- 区分“已读源码确认”与“根据文档/行为推测”。

## 证明了什么、没证明什么

- 证明了：安装包与 `SOURCES.md` 的固定版本一致；运行时确实通过本地 socket 连接；API 暴露与文档一致。
- 没证明：未读过的源码模块、其他版本的行为、性能与并发细节。

## C++ 按需补充

按读到什么补什么：模板参数只讲当前实例化形式；互斥锁与作用域锁结合具体资源讲；内存管理、对象池与高性能结构等遇到具体查询问题再进入。

## 小练习

- 选一个函数，用“输入是什么？输出是什么？可能怎样失败？资源归谁？何时释放？”五个问题写一页笔记。
- 对比 `PyMySQL` 路径与原生 `Cursor::execute` 路径在错误处理上的差异，列出还需要查源码确认的问题。

---

上一章：[11 · 执行计划与基准：慢在哪里，怎样做公平测试](11-benchmark.md) · 下一章：[13 · 小项目与选型：seekdb 是否适合你的场景](13-capstone.md) · 返回目录：[课程 README](../README.md)
