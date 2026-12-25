# 综合挑战（手工作业，未自动实现）

业务需求：普通流量走 v1，带 `x-canary: yes` 的请求走 v2；
慢请求最多占用 300ms；只允许 client 的 GET 访问；明文客户端必须失败。

## 交付

在 `notes/` 保存自己的策略副本与记录，不覆盖基线。
明确是否允许重试；若允许，解释总 timeout、perTryTimeout 和次数之间的关系。
先 `select 01`，再显式使用项目 kubeconfig apply 自己的策略。
不要使用 `test-all` 检验组合策略，因为它会逐场景重置。

## 验收矩阵

| 来源/请求 | 期望 |
|---|---|
| client 普通 GET | v1 / 200 |
| client 灰度 GET | v2 / 200 |
| client 延迟 0.5 秒 | 504 |
| intruder GET（包括伪造 Header） | 403 |
| plain GET | 无正常 HTTP 200 |

每项至少保存一份实际响应，路由保存五次以上样本。
拿出 RDS 目标 cluster、CDS subset 与安全策略生成代码入口作为解释证据。
最后 `select 01` 回滚，证明 client 和 plain 都恢复可用。
关闭实验用 `stop`，只保留材料和报告。
