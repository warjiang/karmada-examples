# 05：全文检索——关键词为什么不能被向量完全替代

> **本章状态**：已实现并验证（Linux x86_64，2026-12-25 复核：13 个实验脚本 + 23 项测试全部通过）。实验代码：`seekdb_course/lab05_fulltext.py`；测试：`tests/test_chapters_04_13.py`。

## 本章目标

学完能解释：

- 全文索引解决什么问题，和向量检索的分工是什么。
- 中文、英文、型号、错误码、短词在全文检索里分别会遇到什么坑。
- 分词器（tokenizer）如何决定“能不能搜到”。
- 怎样用 `EXPLAIN` 确认查询走了全文索引。

## 学习：词法匹配和语义相似是两件事

向量检索擅长“意思相近”，但对精确字符串不敏感：型号 `A1-2024`、错误码 `E1024`、人名或专有名词，经过 Embedding 后可能和别的词靠得很近，也可能被完全忽略。

全文检索走的是另一条路：先把文本切成词元（token），建立倒排索引，再按关键词匹配并计算相关性分数。

seekdb V1.4.1 全文索引要点：

- 只能建在 `CHAR`、`VARCHAR`、`TEXT` 列上；当前版本只支持局部（`LOCAL`）全文索引，不支持 `UNIQUE`。
- 默认分词器是 **Space**：按空格和标点切分，连续中文会被当成一个整体词元。中文检索通常需要显式选择 `IK`、`NGRAM` 等分词器。
- 官方文档列出 Space / Basic English (BENG) / IK / NGRAM / JIEBA；**本机 V1.4.1 构建实测 `PARSER JIEBA` 报 `Function JIEBA is not defined`**，所以本课程实验使用 `SPACE`、`NGRAM`、`IK`。换环境时请先实测确认分词器是否可用。
- 查询使用 `MATCH(列) AGAINST('查询词')`：

```sql
SELECT id, MATCH(body) AGAINST('seekdb database') AS score
FROM docs_ik
WHERE MATCH(body) AGAINST('seekdb database')
ORDER BY score DESC, id;
```

- 相关性分数只在同一次查询内部用于排序，不要跨查询、跨分词器直接比较绝对值。
- `EXPLAIN` 中若走了全文索引，可以看到 `TEXT RETRIEVAL SCAN`（已实测）。

## 动手实验

```bash
cd seekdb-learning
.venv/bin/python -m seekdb_course.lab05_fulltext
```

脚本建三张表（`docs_space` / `docs_ngram` / `docs_ik`），写入同一组中英文混合语料，然后对 8 条查询分别记录命中的 ID：

| ID | 语料 |
|---|---|
| 1 | 向量检索与事务回滚，先算对再搜快 |
| 2 | seekdb database vector search and transaction rollback |
| 3 | 型号 A1-2024 支持批量导入，详见文档 |
| 4 | 错误码 E1024 表示连接超时，请重试 |
| 5 | 短词 AI 与向量检索 |
| 6 | 回滚事务可以撤销未提交的修改 |

## 实测结果（本机，2026-12-25）

| 查询 | SPACE | NGRAM | IK |
|---|---|---|---|
| 向量检索 | `[]` | `[1, 5]` | `[1, 5]` |
| 回滚 | `[]` | `[1, 6]` | `[1, 6]` |
| A1-2024 | `[3]` | `[3, 4]` | `[3]` |
| E1024 | `[4]` | `[3, 4]` | `[4]` |
| seekdb database | `[2]` | `[2]` | `[2]` |
| AI | `[]` | `[5]` | `[5]` |
| 撤销 | `[]` | `[6]` | `[6]` |
| 取消（同义词） | `[]` | `[]` | `[]` |

可以观察到的边界：

- **SPACE 不切分连续中文**：中文查询全部落空，需要换 IK/NGRAM。
- **NGRAM 会有误命中**：查 `A1-2024` 或 `E1024` 时，3-gram 片段会匹配到包含相似数字片段的另一条记录（`[3, 4]`）。
- **全文检索不做同义扩展**：语料里是“撤销”，查“取消”三种分词器都返回空；这正是第 06 章混合检索要补的洞。
- 短词 `AI` 在 SPACE 下不命中，在 IK/NGRAM 下可命中。

## 测试与验收

`test_05_fulltext_tokenizers` 断言：

- SPACE 下中文查询为空，IK 下“向量检索”命中 `[1, 5]`。
- IK 下“取消”为空（证明不做同义扩展）。
- SPACE 下英文查询命中 `[2]`；NGRAM/IK 下短词 `AI` 命中 `[5]`；IK 下 `E1024` 命中 `[4]`。
- `EXPLAIN` 输出含 `TEXT RETRIEVAL SCAN`。

## 证明了什么、没证明什么

- 证明了：在当前分词器和语料下，关键词匹配的命中边界与分词器差异。
- 没证明：大规模文本的检索性能、中文分词质量、相关度算法的普适性。

## 小练习

- 增加一条含“取消”的语料，观察同义改写仍然搜不到，为第 06 章准备对照查询。
- 把 NGRAM 的 `ngram_token_size` 改成其他值，重新测试 `A1-2024` / `E1024` 的误命中是否变化。

---

上一章：[04 · HNSW/ANN：近似搜索的代价](04-hnsw.md) · 下一章：[06 · 混合检索：怎样融合关键词与向量结果](06-hybrid-search.md) · 返回目录：[课程 README](../README.md)
