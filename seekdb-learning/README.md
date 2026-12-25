# seekdb 学习实验室

目标：能解释 seekdb 在做什么，能写出一个可靠的检索应用，也能用实验判断它是否适合自己。
不要求先学完 C++。每章按「学习 → 预测结果 → 动手 → 测试 → 解释现象」推进。

课程最初验证于 2026-12-04，使用 Python 3.12.9、`pylibseekdb==1.4.1.post2`；
完整依赖和校验值见 `uv.lock`，复验记录见 [PROGRESS.md](PROGRESS.md)。
2026-12-25 在 Linux x86_64 上复验，并补齐了 04～13 章的实验与测试。
这是隔离的课程目录，不修改全局 Python，也不随仓库分发已有虚拟环境或数据库。

## 先从这里读

1. [00：一张地图看懂这套系统](chapters/00-map.md) — 15 分钟。
2. [01：环境与第一条 SQL](chapters/01-first-query.md) — 30～45 分钟，今天只做这一章也可以。
3. [完整课程路线](ROADMAP.md) — 14 章，按实验结果推进，不赶进度。

已准备的内容：

- [02：关系数据与事务](chapters/02-transactions.md)
- [03：先算对，再搜快——精确向量检索](chapters/03-exact-vectors.md)
- 04～13 章讲义：[04 HNSW/ANN](chapters/04-hnsw.md)、[05 全文检索](chapters/05-full-text.md)、[06 混合检索](chapters/06-hybrid-search.md)、[07 真实 Embedding 与 RAG](chapters/07-rag.md)、[08 Agent 记忆](chapters/08-agent-memory.md)、[09 可见性与并发](chapters/09-visibility.md)、[10 数据分支](chapters/10-branching.md)、[11 执行计划与基准](chapters/11-benchmark.md)、[12 关键源码导读](chapters/12-source-reading.md)、[13 小项目与选型](chapters/13-capstone.md)
- 04～13 章实验代码：`seekdb_course/lab04_hnsw.py` ～ `seekdb_course/lab13_capstone.py`，测试：`tests/test_chapters_04_13.py`
- [C++ 小桥：从向量距离走到真实绑定层](chapters/cpp-bridge.md)
- [练习记录](WORKBOOK.md)、[进度与验证状态](PROGRESS.md)、[资料和版本证据](SOURCES.md)

第 00 章是地图，无单独实验；01～13 章均有可运行实验与对应测试。
第 07 章使用离线确定性 Embedding 替身验证流程，不代表真实语义模型效果；
接入真实模型时保持同样的 `embed(text)` 接口即可。

## 环境准备与运行

前提：

- 安装 `uv`；课程通过 `.python-version` 选择 Python 3.12。
  缺少匹配解释器时，`uv` 可能需要联网下载。
- 已验证环境为 macOS / Apple Silicon 与 Linux x86_64；其他系统与架构尚未在本课程验证。
  安装失败时先核对固定版本是否提供适配平台的 wheel，不要直接升级依赖。
  如果 `files.pythonhosted.org` 很慢，锁文件里是绝对 URL，加镜像索引不会改道；
  可从国内 PyPI 镜像下载同名 wheel，核对 SHA256 与 `uv.lock` 一致后离线安装。
- 只有 C++ 旁路实验需要支持 C++17 的编译器；Python 实验不需要编译数据库引擎。

从 `karmada-examples` 仓库根目录执行（之后的命令都在 `seekdb-learning/` 内）：

```bash
cd seekdb-learning
uv sync --frozen --cache-dir .cache/uv
```

首次安装需要下载依赖；锁文件使用公共 PyPI 源。实验本身不依赖外部数据库或模型服务。

先运行第一课：

```bash
.venv/bin/python -m seekdb_course.lab01_hello
```

之后逐章运行，不必一次全部做完：

```bash
.venv/bin/python -m seekdb_course.lab02_transactions
.venv/bin/python -m seekdb_course.lab03_exact_vectors
.venv/bin/python -m seekdb_course.lab04_hnsw
.venv/bin/python -m seekdb_course.lab05_fulltext
.venv/bin/python -m seekdb_course.lab06_hybrid
.venv/bin/python -m seekdb_course.lab07_rag
.venv/bin/python -m seekdb_course.lab08_memory
.venv/bin/python -m seekdb_course.lab09_visibility
.venv/bin/python -m seekdb_course.lab10_branching
.venv/bin/python -m seekdb_course.lab11_benchmark
.venv/bin/python -m seekdb_course.lab12_source_reading
.venv/bin/python -m seekdb_course.lab13_capstone
.venv/bin/python -m unittest discover -s tests -v
```

C++ 旁路实验，不依赖数据库：

```bash
mkdir -p build
clang++ -std=c++17 -Wall -Wextra -Werror cpp/01_distance.cpp -o build/01_distance
./build/01_distance
```

## 环境与安全边界

- 当前固定版本在已验证环境启动独立的 seekdb 运行时，通过本地 Unix socket 连接；
  不是将整个引擎直接放入 Python 进程的 SQLite 模式。没有配置 TCP 服务或公网访问。
- `pylibseekdb` 负责启动和关闭；`PyMySQL` 负责参数化 SQL；暂不引入高层 `pyseekdb` SDK。
- 所有数据库内容都是课程生成的合成数据，不读取你的现有业务库。
- 每次实验和整套测试使用 `.data/` 下的新目录，结束时先关连接，再关引擎。
- 数据会保留，以便看日志和复盘。重复运行会增加磁盘占用；没有后台定时任务或自动删除脚本。
- 初始启动和正常关闭可能需要数秒到数十秒；不要因暂无输出反复启动同一个命令。
- 如果受限执行环境禁止本地子进程或 Unix socket，可能出现 `seekdb_open failed: code=-1`。
  先核对环境权限；这不意味着所有 `code=-1` 都是权限问题，也不应直接使用管理员权限。
  出错时先检查本次 `.data/<实验目录>/log/seekdb.log`，不要直接重新安装或删除数据。
- 没有模型下载、API Key、外部 Embedding 请求或付费云资源。

## 公开提交前的检查

- `.data/`、`.venv/`、`.cache/`、`build/`、日志、密钥和 `.env` 文件均不属于课程源码，
  已在本目录的 `.gitignore` 中排除。不要使用 `git add -f` 将它们加入提交。
- [WORKBOOK.md](WORKBOOK.md) 是空白练习模板。个人答案可保存为被忽略的
  `WORKBOOK.local.md` 或放进 `.local/`，不要直接粘贴业务数据、内网地址或凭据。
- 分享报错时先脱敏：运行输出和引擎日志可能包含绝对路径、用户名或机器信息。
  不把原始运行日志、环境变量或连接配置放进 commit、PR 或 issue。
- 提交前用 `git diff --cached` 检查实际暂存内容；忽略规则不能替代敏感信息审查。

## 测试究竟证明什么

测试覆盖真实数据库中的 SQL、中文往返、主键、事务、正常重启后的持久化、
精确距离与排序、显式用户过滤和归档过滤、SQL 参数转义与错误维度，
以及 HNSW 近似搜索与 Recall@K、全文分词器差异、混合检索与 RRF、切片与检索流程、
记忆生命周期、异步索引可见性与提交隔离、Fork/DIFF/MERGE、基准报告结构、
固定版本证据和小项目回归。
它不证明完整隔离级别矩阵、崩溃恢复、生产权限安全或大规模性能；
第 07 章使用确定性替身 Embedding，不证明真实模型的语义质量。

特别注意：`WHERE owner = %s` 是应用显式过滤，不是数据库自动强制的行级权限。
漏写过滤仍有数据泄露风险，后续章节会单独讨论应用边界。

## 我们的学习方式

每章先回答一个问题，再写最小例子；先做正确性测试，再讨论速度。
学到 C++ 时，先看「输入、输出、资源归谁、何时释放」，再看语法细节。
遇到不熟悉的符号可以直接贴过来，我们逐行拆解，不跳到整仓库编译。
