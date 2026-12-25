# 由浅入深的学习路线

预计 10～14 次学习，每次 45～90 分钟；时间只作安排参考，以验收为准。
前置知识：HTTP/超时/重试、容器、Pod/Deployment/Service、Envoy Listener/Route/Cluster。
如果 Kubernetes 不熟，先完成第 02 课，不要用 Istio 解释所有连通性故障。

| 进度 | 课程 | 练习 / 实验 | 过关标准 |
|---|---|---|---|
| [ ] | [01 从 Envoy 到网格](lessons/01-envoy-to-istio.md) | 画两条路径 | 请求不经过 istiod |
| [ ] | [02 Kubernetes 基础](lessons/02-kubernetes.md) | Service / EndpointSlice | 区分 selector 与 subset |
| [ ] | [03 注入与最小网格](lessons/03-injection.md) | 01 | 解释四个代理和 plain |
| [ ] | [04 路由与版本](lessons/04-routing.md) | 01 / 02 | 分清 VS 与 DR |
| [ ] | [05 Header 灰度](lessons/05-headers.md) | 02 | 命中与兜底都正确 |
| [ ] | [06 权重分流](lessons/06-weights.md) | 03 | 用样本分布而非精确计数验收 |
| [ ] | [07 超时预算](lessons/07-timeout.md) | 04 | 快请求正常，慢请求 504 |
| [ ] | [08 重试预算](lessons/08-retries.md) | 05 | 区分请求数和上游尝试数 |
| [ ] | [09 身份与 mTLS](lessons/09-mtls.md) | 06 | 明文失败、网格内成功 |
| [ ] | [10 授权](lessons/10-authorization.md) | 07 | 身份错误返回 403 |
| [ ] | [11 配置与排障](lessons/11-observability.md) | 08 | 关联 YAML、xDS、实际请求 |
| [ ] | [12 网关与外部流量](lessons/12-gateways.md) | 阅读/设计，未部署 | 区分两套 Gateway API |
| [ ] | [13 Ambient](lessons/13-ambient.md) | 阅读/源码，未部署 | 区分 ztunnel 与 waypoint |
| [ ] | [14 源码与综合验收](lessons/14-source-capstone.md) | 01～08 + 阅读 | 从策略跟到生成代码 |

## 三次里程碑

第一阶段（01～04）：解释“服务没变，为什么流量变了”；提供 Pod 容器清单和路由证据。

第二阶段（05～10）：先预测再运行；每种治理能力提供正例、反例、回滚办法。
不要把 `kubectl apply` 成功当作流量测试通过。

第三阶段（11～14）：从一个配置变更追到 source symbol，再回到代理运行配置。
参考 [源码 Overview](docs/source-overview.md) 的五次阅读任务。

## 每节课固定节奏

1. 10～15 分钟读概念，只记录一个待验证假设。
2. 20～40 分钟操作，保存命令、响应、配置快照。
3. 先答自测题，再运行自动测试（阅读课用设计验收）。
4. 写 [复盘记录](notes/template.md)，最后再看 [参考答案](docs/answers.md)。

源码不要求一次读完；先从 Header 灰度逆向追踪 RDS，再看控制面事件链。
完成综合挑战之后再考虑搭建 Ambient 或多集群第二套实验，避免混淆验证范围。
