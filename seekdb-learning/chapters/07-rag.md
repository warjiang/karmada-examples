# 07：真实 Embedding 与 RAG——模型、切片与生成各自影响什么

> **本章状态**：已实现并验证（Linux x86_64，2026-12-25 复核：13 个实验脚本 + 23 项测试全部通过）。实验代码：`seekdb_course/lab07_rag.py`；测试：`tests/test_chapters_04_13.py`。 但使用**离线确定性 Embedding 替身**验证流程，未调用外部模型或库内 AI 函数。

## 本章目标

学完能解释：

- 一段文本怎样变成向量，维度、距离算法、切片大小分别影响什么。
- RAG 流程里“检索”和“生成”是两件事，怎样分别评测。
- 为什么本课程的离线实验不能证明真实模型的语义质量。
- seekdb 库内 `AI_EMBED` / `AI_RERANK` 与“应用侧调用模型再写入向量”两种做法的区别。

## 学习：从文本到向量，再到回答

前几章用手工向量验证了“距离与排序是对的”。真实场景里，向量来自 Embedding 模型：

```text
原始文档 → 切片(chunk) → Embedding 模型 → 向量写入 seekdb
用户问题 → Embedding 模型 → 向量检索 Top-K → （可选）Rerank → 生成模型回答
```

几个容易混淆的点：

- **Embedding 模型**负责把文本变成向量；seekdb 负责存储、检索和（可选的）库内 AI 函数调用。
- **切片**决定检索粒度：切得太碎会丢上下文，切得太大则一条结果里混入无关内容，且可能超出模型输入限制。
- **维度必须匹配**：`VECTOR(dim)` 的维度要和模型输出一致；不同模型的向量不能混在同一个向量列里比较。
- **距离算法要匹配**：很多 Embedding 模型训练时使用余弦相似度，索引和查询应使用与模型匹配的距离算法（`cosine` / `l2` / `inner_product`），并实际验证排序。
- **生成模型**根据检索到的证据写回答；回答流畅不代表检索正确。

seekdb 库内方式（V1.4.1 文档）：先通过 `DBMS_AI_SERVICE` 注册模型与模型端点（需要网络和凭据），再用 `AI_EMBED(model_key, input[, dim])` 生成向量、用 `AI_RERANK(model_key, query, documents[, document_key])` 做二次排序。本课程未调用它们（避免依赖外部服务与凭据），因此**本章只验证应用侧流水线，不声称 AI_EMBED / AI_RERANK 已在本机验证**。

本课程的离线替身在 `seekdb_course/embedding.py`：

- `DeterministicEmbedder(dim=16)`：把文本切成英文/数字词元和单个汉字，用 SHA256 哈希到固定维度并归一化。
- 它只是**确定性替身**，让“切片 → 写入 → 检索 → 引用”全流程无需网络即可复现；它不具备语义理解能力。
- 接入真实模型时保持同样的 `embed(text) -> list[float]` 接口，替换实现并调整 `VECTOR(dim)` 即可。

## 动手实验

```bash
cd seekdb-learning
.venv/bin/python -m seekdb_course.lab07_rag
```

脚本做的事：

1. 准备 5 段短文档（向量检索、事务回滚、全文检索、混合检索、可见性）。
2. 用 `chunk_text(text, size, overlap)` 对文档切片，对比两种策略：`size=40, overlap=10`（小切片有重叠）与 `size=100, overlap=0`（大切片无重叠）。
3. 用 `DeterministicEmbedder` 生成 16 维向量写入 `rag_small` / `rag_large` 表。
4. 用 5 条带标注的问题检索 Top-3，计算命中率 Recall@3。
5. 用 `extractive_answer()` 生成带 `citations` 的抽取式回答（生成模型的替身，不调用 LLM）。
6. 检查二维查询向量会被 `VECTOR(16)` 拒绝。

## 实测结果（本机，2026-12-25）

```text
Using DeterministicEmbedder (offline stand-in, NOT a semantic model).
rag_small: chunks=11, Recall@3=0.60
  q='向量检索 距离 排序' expected=1 got=[1, 1, 1] hit=True
  q='事务 回滚 提交' expected=2 got=[2, 2, 1] hit=True
  q='错误码 E1024 分词器' expected=3 got=[1, 4, 5] hit=False
  q='混合检索 RRF 融合' expected=4 got=[4, 1, 4] hit=True
  q='异步 索引 refresh 可见性' expected=5 got=[1, 4, 4] hit=False
rag_large: chunks=5, Recall@3=0.80
  q='向量检索 距离 排序' expected=1 got=[1, 4, 3] hit=True
  q='事务 回滚 提交' expected=2 got=[2, 1, 4] hit=True
  q='错误码 E1024 分词器' expected=3 got=[4, 1, 3] hit=True
  q='混合检索 RRF 融合' expected=4 got=[4, 1, 3] hit=True
  q='异步 索引 refresh 可见性' expected=5 got=[4, 1, 2] hit=False
cited doc ids: [1]
dimension mismatch rejected: OperationalError
PASS: chunking, embedding, retrieval, citations and dimension checks ran offline.
```

观察：切片策略和替身 Embedding 都会影响命中结果；`rag_small` 的召回率更低并不说明“小切片一定差”，只说明在当前替身和问题集下不同切片的检索结果不同。真实模型下必须重新评测。

## 测试与验收

`test_07_rag_pipeline_offline` 断言：

- 切片写入后行数 ≥ 文档数。
- `rag_large` 策略下 Recall@3 ≥ 0.6。
- 检索结果能生成带 `citations` 的回答。
- 维度不匹配的查询向量被数据库拒绝。

## 证明了什么、没证明什么

- 证明了：切片、向量写入、距离检索、引用生成这条流水线可离线重复运行；维度校验生效。
- 没证明：真实 Embedding 模型的语义质量、生成模型回答的忠实度、库内 AI 函数的行为、生产 RAG 效果。

## 小练习

- 把 `DeterministicEmbedder` 换成真实模型（本地或远程），保持接口不变，重新跑同一份问题集对比 Recall@3。
- 给 `extractive_answer` 增加一条规则：证据不足时拒答，而不是硬拼字符串。

---

上一章：[06 · 混合检索：怎样融合关键词与向量结果](06-hybrid-search.md) · 下一章：[08 · Agent 记忆：长期记忆不是聊天记录的堆积](08-agent-memory.md) · 返回目录：[课程 README](../README.md)
