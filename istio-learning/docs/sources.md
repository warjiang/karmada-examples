# 官方阅读资料与版本依据

核对日期：2026-12-03。学习实验固定 1.32.1，不随 `latest` 自动升级。
官方网站/在线文档可能后续变化；代码解释以本地固定 commit 为准。

## 按学习阶段阅读

| 阶段 | 官方资料 |
|---|---|
| 概念 | [架构](https://istio.io/latest/docs/ops/deployment/architecture/) |
| 安装 | [kind 平台](https://istio.io/latest/docs/setup/platform-setup/kind/) |
| 流量治理 | [Traffic Management](https://istio.io/latest/docs/concepts/traffic-management/) |
| 路由 API | [VirtualService](https://istio.io/latest/docs/reference/config/networking/virtual-service/) |
| 目标 API | [DestinationRule](https://istio.io/latest/docs/reference/config/networking/destination-rule/) |
| 身份/传输 | [Security concepts](https://istio.io/latest/docs/concepts/security/) |
| 接收端 mTLS | [PeerAuthentication](https://istio.io/latest/docs/reference/config/security/peer_authentication/) |
| 授权 | [AuthorizationPolicy](https://istio.io/latest/docs/reference/config/security/authorization-policy/) |
| 排障 | [Proxy command](https://istio.io/latest/docs/ops/diagnostic-tools/proxy-cmd/) |
| 网关扩展 | [Gateway API](https://istio.io/latest/docs/tasks/traffic-management/ingress/gateway-api/) |
| Ambient 扩展 | [Ambient architecture](https://istio.io/latest/docs/ambient/architecture/) |

## 版本选择

[官方支持矩阵](https://istio.io/latest/docs/releases/supported-releases/) 在核对时列出：
1.32 支持 Kubernetes 1.33～1.37；本套选 1.34.0，处在该范围内。
同时核实官方 tag `1.32.1` 存在，并将源码固定在
`bb2b5b93fe0eb525c307b4f62fa98a01bc4dfd39`。
网页有更新时要重新评估，不能把这份记录当生产长期支持承诺。

该矩阵标注 Istio 1.32.x 对应 Envoy release/v1.40。
精确代理构建关系应继续追 `istio/proxy` 中该发布所固定的依赖，
本套没有把独立 Envoy v1.36.4 克隆误标为 Istio 数据面的完全对应代码。

## 源码与发布

- [istio/istio 1.32.1](https://github.com/istio/istio/tree/1.32.1)
- [Istio release 1.32.1](https://github.com/istio/istio/releases/tag/1.32.1)
- [kind release v0.30.0](https://github.com/kubernetes-sigs/kind/releases/tag/v0.30.0)
- [API 定义](https://github.com/istio/api)
- [Istio proxy](https://github.com/istio/proxy)
- [ztunnel](https://github.com/istio/ztunnel)
- [Kubernetes 原生 Sidecar](https://kubernetes.io/docs/concepts/workloads/pods/sidecar-containers/)

工具下载校验值固定在 `scripts/setup_tools.py`。
运行后会在本地生成 `results/tool-checksums.json` 和 `results/environment.json`；
这些运行报告不随仓库发布。

本次源码获取命令：

```bash
git clone --depth 1 --branch 1.32.1 https://github.com/istio/istio.git ../istio-source-1.32.1
```
