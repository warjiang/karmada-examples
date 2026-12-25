# 13 Ambient：把 L4 与 L7 分层（阅读扩展）

目标：不要把 Ambient 简化成“删除 sidecar”。本课没有切换当前集群模式。

## 学习

Ambient 的节点级 ztunnel 负责安全传输、身份和 L4 能力；
需要 L7 路由/授权等能力时使用基于 Envoy 的 waypoint。
ztunnel 是独立 Rust 实现，与本仓库里的 Go 控制面分开。
Istio CNI 参与流量接入；HBONE 承载代理间隧道，不让 ztunnel 自动理解应用 HTTP 路由。

并非所有 Sidecar 配置可以原样搬到 Ambient。策略附着、waypoint 路径、
L7 能力和 API 支持需要按所用版本检查。
因此本套的 VirtualService/selector 实验不能冒充 Ambient 验证。

## 练习

打开 [源码 Overview](../docs/source-overview.md) 的 Ambient 分支，
定位 `pilot/pkg/serviceregistry/ambient`、`cni/` 和 waypoint 相关代码。
再从 [官方资料](../docs/sources.md) 阅读架构，
画出“无需 L7”和“需要 waypoint”两条示意路径，并注明是简化图。

设计未来独立实验的验收：无 sidecar 的工作负载能获得安全连通；
需要 L7 的请求确实经过 waypoint；错误身份与未匹配请求被正确拒绝。
不要给当前 namespace 随手加 ambient 标签来“混着测试”。

## 测试

1. ztunnel 是 Envoy 还是另一项目？
2. 为什么 L4 安全连通不等于已经支持 HTTP Header 灰度？
3. 仅删 sidecar 为什么不构成完整 Ambient 迁移？

完成标准：说明组件职责、仓库边界与未来验证方案。
[答案](../docs/answers.md) · [下一课](14-source-capstone.md)
