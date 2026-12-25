# Istio 源码 Overview：从配置意图到代理行为

固定版本：`1.32.1`，commit `bb2b5b93fe0eb525c307b4f62fa98a01bc4dfd39`。
链接指向 [Istio 固定 commit](https://github.com/istio/istio/tree/bb2b5b93fe0eb525c307b4f62fa98a01bc4dfd39)。
本地克隆及可选源码校验见 [维护说明](../../LEARNING.md)。
本文为该标签的阅读导航，不是逐行讲解，也不是主分支的通用目录表。

阅读方式：点进本地文件，搜索给出的符号；配套
[阅读索引](source-reading-map.json) 由检查脚本核对文件、符号、commit 和源码干净状态。
未编译 Istio、未执行上游 Go 单元测试。运行验证仅针对发布镜像，见 [结果](../results/README.md)。

## 1. 先划定项目边界

| 仓库 / 目录 | 负责什么 | 先不要混淆 |
|---|---|---|
| `istio/istio` 的 `pilot/` | istiod 控制面、代理配置计算等 | pilot 是历史命名，不代表必须独立部署一个 Pilot 服务 |
| `istio/istio` 的 `pkg/istio-agent` | 代理侧 agent、xDS 代理与 Envoy 生命周期 | 不是每个 Pod 都跑一个 istiod |
| `istio/api` | 用户 API 的协议定义 | protobuf 定义不等于控制器实现 |
| `istio/proxy` | Istio 使用的 Envoy 构建/扩展相关内容 | 不等同于直接使用上游任意 Envoy 镜像 |
| `envoyproxy/envoy` | C++ 请求处理、网络、HTTP filter、连接池等 | Istio Go 仓库不包含完整 Envoy 转发实现 |
| `istio/ztunnel` | Ambient 的 Rust 数据面组件 | 不是 Envoy 的一个 Go package |

本次只克隆 `istio/istio`；其他仓库在 [来源](sources.md) 给出入口，
没有声称已对外部仓库源码做本地符号校验。
前一套 [Envoy Overview](../../envoy-learning/docs/source-overview.md) 可帮助理解转发，
但它固定的是另一个版本，不能当作本套 Istio 代理的精确源码版本。

## 2. 最重要的两条路径

```text
配置路径（异步，不处理每个业务请求）
Kubernetes CRD / Service / EndpointSlice
    → 配置接入 / 服务发现
    → 内部模型、PushContext / endpoint 索引
    → 配置生成器
    → xDS stream → 代理接受 / ACK

业务路径（Sidecar 模式的简化图）
client 应用 → 本地 Envoy → 目标 Envoy → echo 应用
                  ↑ 读取已生成的运行配置 ↑
```

不能把“kubectl apply → 请求改道”当成一个同步函数调用。
其中有 watch、事件合并、快照、缓存、推送作用域、网络传输与代理接收。
endpoint 更新有专门优化，不是每次都重算整份世界状态。
主线背景先读官方仓库的 [Istiod 架构文档](https://github.com/istio/istio/blob/bb2b5b93fe0eb525c307b4f62fa98a01bc4dfd39/architecture/networking/pilot.md)。

## 3. 入口：istiod 怎样装配各模块

按顺序看：

1. [pilot-discovery/main.go](https://github.com/istio/istio/blob/bb2b5b93fe0eb525c307b4f62fa98a01bc4dfd39/pilot/cmd/pilot-discovery/main.go)：程序入口。
2. [app/cmd.go](https://github.com/istio/istio/blob/bb2b5b93fe0eb525c307b4f62fa98a01bc4dfd39/pilot/cmd/pilot-discovery/app/cmd.go)：
   `NewRootCommand`，找到 `bootstrap.NewServer(serverArgs)`。
3. [bootstrap/server.go](https://github.com/istio/istio/blob/bb2b5b93fe0eb525c307b4f62fa98a01bc4dfd39/pilot/pkg/bootstrap/server.go)：
   `NewServer` 创建 Environment、服务发现聚合器、DiscoveryServer、ConfigGenerator，
   初始化 Kubernetes client、mesh 配置、CA、controllers 与 generators。
4. [configcontroller.go](https://github.com/istio/istio/blob/bb2b5b93fe0eb525c307b4f62fa98a01bc4dfd39/pilot/pkg/bootstrap/configcontroller.go) 的
   `initConfigController` 和
   [servicecontroller.go](https://github.com/istio/istio/blob/bb2b5b93fe0eb525c307b4f62fa98a01bc4dfd39/pilot/pkg/bootstrap/servicecontroller.go) 的
   `initServiceControllers`：分别看两类输入如何接入。

第一遍只记“谁持有谁，谁注册谁”，不要展开每个可选开关。
问题：为什么要等待缓存同步后再服务代理？
提示：若刚连上的代理收到由空缓存构造的配置，可能丢失可用目标；
在 xDS `Stream` 的 readiness 检查附近可读到相关保护。

## 4. 输入：CRD 与服务发现不是同一个抽象

配置入口看
[crdclient/client.go](https://github.com/istio/istio/blob/bb2b5b93fe0eb525c307b4f62fa98a01bc4dfd39/pilot/pkg/config/kube/crdclient/client.go)：
`NewForSchemas`、`KrtCollection`、`RegisterEventHandler`。
它为 Istio 资源提供配置视图与事件；该版本已使用 krt 相关集合抽象，
不要只套用旧文章里的某个 informer 结构。

服务入口看
[Kubernetes controller](https://github.com/istio/istio/blob/bb2b5b93fe0eb525c307b4f62fa98a01bc4dfd39/pilot/pkg/serviceregistry/kube/controller/controller.go)：
`NewController`、`onServiceEvent`；
再看 [endpointslice.go](https://github.com/istio/istio/blob/bb2b5b93fe0eb525c307b4f62fa98a01bc4dfd39/pilot/pkg/serviceregistry/kube/controller/endpointslice.go)。
这里把 Kubernetes 服务/工作负载信息转成 Istio 服务模型和 endpoint 更新。

阅读任务：在实验 02 只改 Header 规则，与扩缩 echo Pod 相比，
哪些输入发生变化？为什么后者可以有 endpoint 专门的更新路径？
不要把两者都称为“重新生成完整 Envoy YAML”。

## 5. 中间态与调度：PushContext / ConfigUpdate

[model/push_context.go](https://github.com/istio/istio/blob/bb2b5b93fe0eb525c307b4f62fa98a01bc4dfd39/pilot/pkg/model/push_context.go)：
`PushContext`、`InitContext`。
把它先理解为某次生成所依赖的快照/索引集合；
它不是给 Envoy 直接序列化的一份 YAML，也不是 Kubernetes 原始对象的简单镜像。

[xds/discovery.go](https://github.com/istio/istio/blob/bb2b5b93fe0eb525c307b4f62fa98a01bc4dfd39/pilot/pkg/xds/discovery.go)：

- `ConfigUpdate` 把更新送入 push channel。
- `handleUpdates` 使用 `debounce` 合并更新与控制触发时机。
- `Push` 根据请求选择更新/复用上下文，再进入推送流程。

这是理解最终一致性的入口，也是解释实验为什么要轮询收敛的源码依据。
实际工作还涉及每代理的作用域、依赖关系和缓存，本文只给主干，不承诺每次事件都走同一分支。

## 6. 输出：VirtualService 怎样变成 Envoy Route

这是最适合你从 Envoy 接到 Istio 的第一条深入路线：

```text
RdsGenerator.Generate
  → ConfigGenerator.BuildHTTPRoutes
    → buildSidecarOutboundHTTPRouteConfig / BuildSidecarOutboundVirtualHosts
      → BuildSidecarVirtualHostWrapper（构建 VirtualHost 的中间层）
        → … → BuildHTTPRoutesForVirtualService
          → TranslateRoute / TranslateRouteMatch
            → Envoy Route / RouteAction 等 protobuf 对象
```

对应文件：

| 位置 | 搜索符号 | 要回答的问题 |
|---|---|---|
| [xds/rds.go](https://github.com/istio/istio/blob/bb2b5b93fe0eb525c307b4f62fa98a01bc4dfd39/pilot/pkg/xds/rds.go) | `RdsGenerator`、`RdsNeedsPush`、`Generate` | 何时需要重新生成 RDS？ |
| [core/httproute.go](https://github.com/istio/istio/blob/bb2b5b93fe0eb525c307b4f62fa98a01bc4dfd39/pilot/pkg/networking/core/httproute.go) | `BuildHTTPRoutes` | 按哪个代理、哪些路由名生成？ |
| [core/route/route.go](https://github.com/istio/istio/blob/bb2b5b93fe0eb525c307b4f62fa98a01bc4dfd39/pilot/pkg/networking/core/route/route.go) | `BuildHTTPRoutesForVirtualService` | 为什么规则顺序、catch-all 重要？ |
| 同上 | `TranslateRouteMatch` | Header 匹配如何变成代理匹配条件？ |
| 同上 | `TranslateRoute`、`applyHTTPRouteDestination` | 目标、权重、超时与重试落在哪里？ |
| [core/cluster.go](https://github.com/istio/istio/blob/bb2b5b93fe0eb525c307b4f62fa98a01bc4dfd39/pilot/pkg/networking/core/cluster.go) | `BuildClusters` | subset 对应的上游 cluster 从哪里来？ |
| [core/listener.go](https://github.com/istio/istio/blob/bb2b5b93fe0eb525c307b4f62fa98a01bc4dfd39/pilot/pkg/networking/core/listener.go) | `BuildListeners` | 接收与协议处理入口如何生成？ |

一个重要细节：`TranslateRoute` 允许构造路由时目标 cluster 尚未解析成功；
因此“能生成路由”本身不保证转发成功。结合实验的 cluster/endpoints 一起检查。
这里讲的是本实验 Sidecar 的路由主线，不假定 waypoint 的路由也全部经独立 RDS 下发。

## 7. 分发：xDS 是长连接协议，不是写一次文件

[xds/ads.go](https://github.com/istio/istio/blob/bb2b5b93fe0eb525c307b4f62fa98a01bc4dfd39/pilot/pkg/xds/ads.go)：
`StreamAggregatedResources` → `Stream`，以及 `pushConnection`。
阅读时关注代理身份认证、ready 检查、请求/推送事件，以及 watched resources。

`DeltaAggregatedResources` 实际调用
[delta.go](https://github.com/istio/istio/blob/bb2b5b93fe0eb525c307b4f62fa98a01bc4dfd39/pilot/pkg/xds/delta.go) 的 `StreamDeltas`。
本标签 `ads.go` 此函数上方还保留“not implemented”的旧注释，
但函数体已经有实现入口；**读源码要交叉核对函数体与测试，不能只摘注释下结论**。

版本/nonce/ACK 用来协调配置状态，而不是业务事务提交。
实测 `proxy-status` 的默认显示已变成订阅类型摘要，
需要 `--verbosity 1` 或 JSON 看逐类状态；见
[CLI proxystatus](https://github.com/istio/istio/blob/bb2b5b93fe0eb525c307b4f62fa98a01bc4dfd39/istioctl/pkg/proxystatus/proxystatus.go)。
我们的测试读取 JSON，确认四个代理的 CDS/EDS/LDS/RDS 均为 SYNCED。

## 8. 注入、agent 与证书：不要混成一个进程

注入看 [pkg/kube/inject/webhook.go](https://github.com/istio/istio/blob/bb2b5b93fe0eb525c307b4f62fa98a01bc4dfd39/pkg/kube/inject/webhook.go)：
`NewWebhook`、`injectPod`、`createPatch`。这里是改 Pod admission 对象，
不是负责转发业务包的循环。

实测代理使用原生 Sidecar，即 `initContainers` 下的 `istio-proxy` 配
`restartPolicy: Always`。检验注入不能只数普通 containers；第一次测试就发现并修正了这个假设。

代理启动看
[pilot-agent/app/cmd.go](https://github.com/istio/istio/blob/bb2b5b93fe0eb525c307b4f62fa98a01bc4dfd39/pilot/cmd/pilot-agent/app/cmd.go)，
再进入 [pkg/istio-agent/agent.go](https://github.com/istio/istio/blob/bb2b5b93fe0eb525c307b4f62fa98a01bc4dfd39/pkg/istio-agent/agent.go) 的
`NewAgent`、`Run`、`initSdsServer`、`initializeEnvoyAgent`。
agent 组织 SDS、xDS proxy、Envoy 生命周期，具体行为有配置分支。

顺着证书继续读：

- [xds_proxy.go](https://github.com/istio/istio/blob/bb2b5b93fe0eb525c307b4f62fa98a01bc4dfd39/pkg/istio-agent/xds_proxy.go)：`initXdsProxy`，
  区分代理本地与控制面连接。
- [secretcache.go](https://github.com/istio/istio/blob/bb2b5b93fe0eb525c307b4f62fa98a01bc4dfd39/security/pkg/nodeagent/cache/secretcache.go)：
  `SecretManagerClient`、`GenerateSecret`、`generateNewSecret`。
- [sdsservice.go](https://github.com/istio/istio/blob/bb2b5b93fe0eb525c307b4f62fa98a01bc4dfd39/security/pkg/nodeagent/sds/sdsservice.go)：`StreamSecrets`，
  认识给代理供应 secret 的协议入口。

不要把 SDS secret 打印到报告；我们的观察只导出 listeners/routes/clusters/endpoints。
本套测了 mTLS 行为，没模拟证书过期、轮换、CA 换根和失效恢复。

## 9. 安全策略如何进入数据面

认证入口：
[authn/policy_applier.go](https://github.com/istio/istio/blob/bb2b5b93fe0eb525c307b4f62fa98a01bc4dfd39/pilot/pkg/security/authn/policy_applier.go) 的
`ComposePeerAuthentication`、`InboundMTLSSettings`，
对应实验 06 的接收端要求。

授权入口：
[authz/builder/builder.go](https://github.com/istio/istio/blob/bb2b5b93fe0eb525c307b4f62fa98a01bc4dfd39/pilot/pkg/security/authz/builder/builder.go) 的
`Builder`、`BuildHTTP`、`BuildTCP`，
观察策略转换为代理过滤器/规则的过程，对应实验 07。
过滤器在代理侧执行，并不是每次请求同步调用 istiod 判断“允不允许”。

练习：为什么 intruder 在 06 能访问，而在 07 得到 403？
分别用一处配置、一个源码符号、一份响应回答，不能只写“开启了安全”。

## 10. Gateway 与 Ambient 的分支入口（未运行）

Gateway API 转换看
[gateway/conversion.go](https://github.com/istio/istio/blob/bb2b5b93fe0eb525c307b4f62fa98a01bc4dfd39/pilot/pkg/config/kube/gateway/conversion.go) 的
`convertHTTPRoute`。它是从另一种用户资源模型进入配置体系的线索，
不意味着 Kubernetes Gateway 与 Istio Gateway 两个对象完全一样。

Ambient 看：

- [ambient/ambientindex.go](https://github.com/istio/istio/blob/bb2b5b93fe0eb525c307b4f62fa98a01bc4dfd39/pilot/pkg/serviceregistry/ambient/ambientindex.go)：
  `New`、`AddressInformation`，以及同目录 workloads/services/waypoints。
- [listener_waypoint.go](https://github.com/istio/istio/blob/bb2b5b93fe0eb525c307b4f62fa98a01bc4dfd39/pilot/pkg/networking/core/listener_waypoint.go)：
  `buildWaypointInbound`、`buildWaypointInboundConnectTerminate`。
- [cni/pkg/nodeagent/ztunnelserver.go](https://github.com/istio/istio/blob/bb2b5b93fe0eb525c307b4f62fa98a01bc4dfd39/cni/pkg/nodeagent/ztunnelserver.go)：
  CNI node agent 与 ztunnel 的交互入口；不是 ztunnel 的 Rust 转发实现。

源码导航不等于 Ambient 测试；本次未部署 CNI/ztunnel/waypoint 组合。

## 11. 实验 → 实现 → 上游测试

| 实验 | 主阅读入口 | 上游测试起点 |
|---|---|---|
| 01 注入 | inject webhook / agent | 先对照实际 Pod spec，另看 inject 目录测试 |
| 02 Header、03 权重、04 超时、05 重试 | core/route/route.go | [route_test.go](https://github.com/istio/istio/blob/bb2b5b93fe0eb525c307b4f62fa98a01bc4dfd39/pilot/pkg/networking/core/route/route_test.go)：`TestBuildHTTPRoutes` |
| 06 mTLS | authn/policy_applier.go | [policy_applier_test.go](https://github.com/istio/istio/blob/bb2b5b93fe0eb525c307b4f62fa98a01bc4dfd39/pilot/pkg/security/authn/policy_applier_test.go)：`TestInboundMTLSSettings`、`TestComposePeerAuthentication` |
| 07 授权 | authz/builder/builder.go | [builder_test.go](https://github.com/istio/istio/blob/bb2b5b93fe0eb525c307b4f62fa98a01bc4dfd39/pilot/pkg/security/authz/builder/builder_test.go)：`TestGenerator_GenerateHTTP` |
| 08 xDS | ads.go / rds.go / CLI | [ads_test.go](https://github.com/istio/istio/blob/bb2b5b93fe0eb525c307b4f62fa98a01bc4dfd39/pilot/pkg/xds/ads_test.go)：`TestVersionNonce`、`TestEnvoyRDSUpdatedRouteRequest` |

CLI 配置输出入口另看
[proxyconfig.go](https://github.com/istio/istio/blob/bb2b5b93fe0eb525c307b4f62fa98a01bc4dfd39/istioctl/pkg/proxyconfig/proxyconfig.go)。
上游测试的职责比我们的黑盒测试更细；表里只是阅读起点，不保证一个测试覆盖整个实验。

## 12. 五次源码学习闭环

| 次数 | 学习 | 练习 | 自测 / 交付 |
|---|---|---|---|
| A | main / bootstrap / 两种输入 | 画模块装配关系 | 不看文档指出 istiod 不在业务路径 |
| B | RDS → route 生成 | 对照实验 02 的 Header 与代理配置 | 解释 catch-all 遮蔽，并找测试输入 |
| C | PushContext / debounce / xDS | 追一次 VS 修改的异步事件链 | 解释 apply、ACK、流量三者差别 |
| D | authn / authz / SDS | 对比 06 和 07 的策略与响应 | 区分身份、传输与访问许可 |
| E | Ambient / Gateway 分支 | 画出不同数据面责任边界 | 列出第二套实验要验证的内容 |

每次沿 [笔记模板](../notes/template.md) 记录“读到了什么、验证了什么、还不知道什么”。

可选的后续上游测试（本次未执行）：

```bash
cd ../istio-source-1.32.1
go test ./pilot/pkg/networking/core/route -run '^TestBuildHTTPRoutes$' -count=1
go test ./pilot/pkg/security/authn -run '^TestInboundMTLSSettings$' -count=1
```

执行前检查本标签 [go.mod](https://github.com/istio/istio/blob/bb2b5b93fe0eb525c307b4f62fa98a01bc4dfd39/go.mod) 与仓库构建说明；
本标签声明 `go 1.27.1`，依赖下载/编译可能较大。
不要把这些“后续命令”误写进已通过的验证清单。
