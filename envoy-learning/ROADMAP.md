# 学习路线与进度

建议每次 60～90 分钟，每周 4 次；也可以每天完成一课。
加速学习的方法是减少无目的阅读，不是省略实验。
每课按「15 分钟理解 → 30 分钟实验 → 15 分钟测试复盘」进行。

开始前至少能区分 IP/端口、HTTP Host/Path、请求/连接；不需要先学 Kubernetes。

## 16 课安排

| 完成 | 周次 | 课程 | 实验 | 要交付的结果 |
|---|---|---|---|---|
| [ ] | 1 | [01 请求路径](lessons/01-request-path.md) | 01 | 自己画的请求链路 |
| [ ] | 1 | [02 最小代理](lessons/02-minimal-proxy.md) | 01 | 第一个 200 响应和配置对应关系 |
| [ ] | 1 | [03 配置层级](lessons/03-config-structure.md) | 01 | 带注释配置、一次修改前后对比 |
| [ ] | 1 | [04 观察与排障](lessons/04-observability.md) | 01、02 | 一个有日志证据的 404 分析 |
| [ ] | 2 | [05 路径路由](lessons/05-path-routing.md) | 02 | 三个路径的结果表 |
| [ ] | 2 | [06 Host 路由](lessons/06-host-routing.md) | 03 | Host 与 Path 分工说明 |
| [ ] | 2 | [07 负载均衡](lessons/07-load-balancing.md) | 04 | 两个实例的请求计数 |
| [ ] | 2 | [08 版本分流](lessons/08-weighted-routing.md) | 05 | 400 次采样及比例解释 |
| [ ] | 3 | [09 超时](lessons/09-timeouts.md) | 06 | 耗时、504 和超时指标 |
| [ ] | 3 | [10 重试](lessons/10-retries.md) | 07 | 请求次数与重试次数对应关系 |
| [ ] | 3 | [11 健康与剔除](lessons/11-health-and-outliers.md) | 08、09 | 两种机制的对照实验 |
| [ ] | 3 | [12 熔断与限流](lessons/12-circuit-and-rate-limit.md) | 10、11 | 503/429 的证据差异 |
| [ ] | 4 | [13 xDS 模型](lessons/13-xds-model.md) | 12 | 静态字段与 xDS 资源映射 |
| [ ] | 4 | [14 文件订阅](lessons/14-filesystem-rds.md) | 12 | 解释动态文件如何进入 Envoy |
| [ ] | 4 | [15 动态更新验证](lessons/15-dynamic-update.md) | 12 | v1→v2→v1，无重启证据 |
| [ ] | 4 | [16 综合验收](lessons/16-capstone.md) | 全部 | 回归报告 + 独立讲解 |

注意：课程编号不总等于实验编号。`bash lab.sh start 11` 是限流实验，不是第 11 课。

## 阶段门槛

- 第一周：能把一次请求对应到 Listener、HCM、Route、Cluster、Endpoint。
- 第二周：能区分服务选择、版本选择和实例选择。
- 第三周：能用日志/统计证明保护策略生效，解释策略代价。
- 第四周：能区分启动配置与动态资源，证明规则更新后确实生效。

每课只有在完成手动练习、自动测试以及口头自测后，才勾选完成。
历史基线的自动测试已通过；你仍需要在自己的环境复现，不代表已经掌握。

## 最短有效路径

如果只想先建立整体感觉，按 **01 → 02 → 04 → 05 → 07 → 09 → 15** 阅读课程，
再补其余课程。不要在理解静态配置之前自行实现控制平面。

## 后续拓展（本资料没有自动验证）

源码阅读先从 [Envoy 源码 Overview](docs/source-overview.md) 开始。
其中提供五次“学习 → 练习 → 测试”安排，以及与现有实验对应的源码入口；
它的静态导航检查不等于 C++ 编译或单元测试通过。

- TLS/mTLS 与 SDS。
- gRPC xDS 管理服务器、ADS、ACK/NACK、资源依赖和更新失败。
- Envoy Gateway / Kubernetes Gateway API。
- Istio Sidecar 模式与 Envoy 的关系。
- HTTP/2、gRPC、连接池、线程模型和生产性能测试。

这些是完成本地实验后的方向，不是本课程的前置要求。
