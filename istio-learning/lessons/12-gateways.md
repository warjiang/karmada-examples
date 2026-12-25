# 12 网关与外部服务（阅读扩展）

目标：理解 ingress/egress 和两套 Gateway API 的边界。本课未部署网关。

## 学习

本套实验是网格内东西向流量，不涉及公网入口。
Ingress gateway 处理进入网格的流量；egress gateway 可以集中出站流量，
但仅创建一个对象并不能保证所有流量都被强制经过它，还需要路由与网络边界。

Istio API 的 `networking.istio.io/Gateway` 通常配合 VirtualService；
Kubernetes Gateway API 的 `gateway.networking.k8s.io/Gateway` 配合
GatewayClass、HTTPRoute 等，涉及控制器和 CRD。名字相同不代表可互换。
ServiceEntry 把外部服务纳入注册表，也不是完整防火墙。

## 练习

不 apply 到当前集群。在 [官方入口](../docs/sources.md) 查 Gateway API 文档，
写一个设计草图：
外部请求 → Gateway listener → HTTPRoute → Service → Pod。
再为 Istio API 画出 Gateway + VirtualService 版本，标出 apiGroup。

写出真正运行前的检查清单：CRD、GatewayClass controller、代理 Deployment、
Service 暴露方式、DNS/TLS、端口映射与资源清理范围。

## 测试

1. 仅装 minimal profile 就有公网 ingress 吗？
2. YAML kind 都是 Gateway，为什么仍可能是不同资源？
3. ServiceEntry 能否独立阻止所有绕过代理的外连？

完成标准：设计文档明确架构和未验证项，不写“已跑通”。
[答案](../docs/answers.md) · [下一课](13-ambient.md)
