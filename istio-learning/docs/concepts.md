# 概念地图

## 核心角色

| 概念 | 解决什么问题 | 常见误解 |
|---|---|---|
| Envoy | 根据运行配置代理请求 | 会自己理解 VirtualService YAML |
| istiod | 发现服务、翻译配置、分发 xDS、签发工作负载证书等 | 每个业务请求都经过它 |
| pilot-agent | 在代理容器里管理 Envoy 启停、bootstrap、SDS 等 | 它就是 istiod |
| Sidecar 注入 | Pod 创建时把代理配置加入 Pod | 打 namespace 标签立刻改造老 Pod |
| VirtualService | 匹配什么请求、送到哪里、超时与重试 | 创建 Service 或 Pod |
| DestinationRule | 定义目标 subset 和到目标的流量策略 | 声明 v2 就自动引流 |
| PeerAuthentication | 接收端对连接的 mTLS 要求 | 已经规定了谁有访问权限 |
| AuthorizationPolicy | 哪些身份/请求可访问选中的工作负载 | Header 名叫 user 就是可靠身份 |
| ServiceEntry | 将外部服务纳入 Istio 服务注册表 | 等于防火墙，确保所有直连都被阻断 |
| Gateway / HTTPRoute | 网关入口、附着路由 | 所有叫 Gateway 的资源都是同一种 API |

本套 Sidecar 实验里，服务身份由 ServiceAccount 派生，信任域默认 `cluster.local`。
`cluster.local/ns/mesh-lab/sa/client` 是授权 principal 表达，
证书身份常见 URI 为 `spiffe://cluster.local/ns/mesh-lab/sa/client`。
工作负载身份和最终用户 JWT 是两个维度；本套没有配置 JWT 认证。

## 配置层与运行层对照

| 学过的 Envoy 概念 | 在 Istio 中从哪里来 |
|---|---|
| LDS / Listener、HTTP Filter | 服务端口、协议识别、安全/遥测策略等 |
| RDS / Route | VirtualService 或转换后的路由配置 |
| CDS / Cluster | 服务、端口、subset、DestinationRule 流量策略 |
| EDS / Endpoint | 服务发现中的工作负载地址和元数据 |
| SDS / Secret | 代理 agent / 证书管理链路提供的密钥与证书 |

这是理解用的多对多映射，不是“一份 CRD 恰好生成一条 xDS 资源”。
不同代理的命名空间、可见性、Sidecar scope、网关角色会影响结果。
ACK 表示资源被接受，不保证服务可达或业务正确。

## 三种“配置成功”

```text
API 接受 YAML → istiod 计算 / 下发 → Envoy 接受 → 流量符合预期
```

这四步都要分别找证据。资源发现与下发是异步的；
删除策略也需要收敛，已有连接可能影响观察。
因此测试先确认基线，再轮询新行为；加固定 sleep 不能证明配置已生效。

## Sidecar 与 Ambient

Sidecar：每个接入 Pod 带自己的 Envoy，L4/L7 能力集中在代理中。

Ambient：节点级 ztunnel 提供安全传输和 L4 能力，需要 L7 时引入 waypoint；
ztunnel 是独立 Rust 项目，不是缩小的 Envoy。
HBONE 是基于 HTTP CONNECT 的隧道机制，不等于应用层 HTTP 路由。
本套仅对 Sidecar 做运行验证；Ambient 见第 13 课和官方来源。

来源入口：[官方资料](sources.md)、[本地源码概览](source-overview.md)。
