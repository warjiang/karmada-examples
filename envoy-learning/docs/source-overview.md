# Envoy 源码 Overview：先看懂请求，再深入实现

这是一份源码导航，不是逐行讲解。建议第一次用 30～45 分钟浏览，然后每次挑一个实验深入。
目标是回答：**配置在哪里变成对象、请求由谁处理、异步操作在哪里恢复、行为怎样被测试。**

## 0. 阅读基线与使用方式

- 源码版本：`v1.36.4`，与本项目 Docker 实验使用的版本相同。
- Git commit：`bad8280de85c25b147a90c1d9b8a8c67a13e7134`。
- 官方仓库：`https://github.com/envoyproxy/envoy`。
- 公开源码：[Envoy 固定版本](https://github.com/envoyproxy/envoy/blob/bad8280de85c25b147a90c1d9b8a8c67a13e7134/README.md)。
- 本地浅克隆是可选项，获取方法见 [维护说明](../../LEARNING.md)；本文不宣称它是最新版本。
- 以下文件、符号、测试名和测试 target 已对照这份源码核验。**本次未编译 Envoy，也未运行它的 C++ 单元测试。**

文中的源码链接打开公开仓库的固定 commit；使用搜索定位反引号里的函数名。
调用图是省略中间适配层的导航图，不是每条箭头都表示直接函数调用。
主要讨论当前实验的明文 HTTP/TCP 路径，不展开 QUIC、UDP、CONNECT 等分支。

## 1. 最重要的源码地图

| 目录 | 在这里回答什么问题？ | 第一次怎么读 |
|---|---|---|
| `api/envoy/` | 用户能配置什么字段？ | 查 `.proto` 中的类型、注释和校验约束 |
| `envoy/` | 模块之间约定什么接口？ | 看抽象类、回调和返回状态 |
| `source/exe/` | 进程怎么启动、选择运行模式？ | 只追到 Server 和 Dispatcher |
| `source/server/` | 服务生命周期、worker 怎样启动？ | 看 `server.cc`、`worker_impl.cc` |
| `source/common/` | HTTP、路由、连接池等核心实现是什么？ | 一次只追一条请求路径 |
| `source/extensions/` | 具体过滤器、LB、订阅等实现如何接入？ | 先读 `config.cc` 工厂，再读实现 |
| `test/common/`、`test/extensions/` | 边界行为怎样被证明？ | 找相关 `TEST_F` / `TEST_P` |
| `test/integration/` | 多个模块组合起来是否正确？ | 理解 fake upstream 和整体交互 |
| `bazel/`、各目录 `BUILD` | 编译和测试的依赖边界是什么？ | 需要编译时再深入 |

注意：`source/common` 并不包含所有关键算法；例如本版本的 round-robin 和文件订阅实现都在
`source/extensions`。不要直接照旧文章里的目录找文件。

最有效的阅读组合是：**配置 `.proto` → C++ 接口 → 实现 → 对应测试 → Docker 观察。**

## 2. 先区分两条路径

```text
配置路径（低频）
Bootstrap / 动态资源
  → 解析、校验、工厂与配置对象
  → Listener / Cluster / Route Provider
  → 分发到 worker 可使用的状态

请求路径（高频）
socket 事件
  → 连接与过滤器链 → HTTP 流 → 路由与选实例
  → 连接池 / 上游请求 → 响应编码与回传
```

Envoy 不会为每个请求重新读一遍 YAML。静态配置负责建立运行时对象；
动态配置通过订阅、校验和发布更新这些对象或其配置引用。

### 配置如何变成过滤器？

先打开 [HCM 工厂](https://github.com/envoyproxy/envoy/blob/bad8280de85c25b147a90c1d9b8a8c67a13e7134/source/extensions/filters/network/http_connection_manager/config.cc)，
搜索 `createFilterFactoryFromProtoAndHopByHop`：

1. 从类型化的 proto 构造配置对象。
2. 返回一个捕获配置的工厂回调。
3. 回调执行时创建 `Http::ConnectionManagerImpl`，接入连接的过滤器管理器。

再看 [Router 工厂](https://github.com/envoyproxy/envoy/blob/bad8280de85c25b147a90c1d9b8a8c67a13e7134/source/extensions/filters/http/router/config.cc)。
留意工厂注册、类型化配置与实例创建这三个环节。
**解析一次配置与为每条连接/每个流创建处理对象，不是同一件事。**

## 3. 启动与线程：不要理解成“一请求一线程”

启动导航：

```text
source/exe/main.cc : main
  → MainCommon::main
  → MainCommonBase / StrippedMainBase：初始化与运行模式选择
  → Server::InstanceBase：初始化配置、管理组件、运行
  → 初始化就绪后 startWorkers
  → WorkerImpl::threadRoutine：运行各自的 Dispatcher
```

阅读入口：

- [main_common.cc](https://github.com/envoyproxy/envoy/blob/bad8280de85c25b147a90c1d9b8a8c67a13e7134/source/exe/main_common.cc)：`MainCommonBase::run` 区分服务运行、配置校验等模式。
- [server.cc](https://github.com/envoyproxy/envoy/blob/bad8280de85c25b147a90c1d9b8a8c67a13e7134/source/server/server.cc)：`InstanceBase::initializeOrThrow`、`InstanceBase::run`、`startWorkers`。
- [worker_impl.cc](https://github.com/envoyproxy/envoy/blob/bad8280de85c25b147a90c1d9b8a8c67a13e7134/source/server/worker_impl.cc)：`addListener`、`start`、`threadRoutine`。
- [Dispatcher 接口](https://github.com/envoyproxy/envoy/blob/bad8280de85c25b147a90c1d9b8a8c67a13e7134/envoy/event/dispatcher.h)：先理解 `post`、定时器和事件循环。

建立这三个认识：

1. 主线程承担生命周期、配置等管理工作；worker 通过事件循环处理连接与请求。
2. 一个下游 TCP 连接及其复用的 HTTP 流，在连接生命周期中归一个 worker 处理。
3. 等待上游数据通常意味着注册事件/回调并让出执行机会，不是让整个 worker 阻塞。

`WorkerImpl::addListener` 用 `dispatcher_->post(...)` 把动作提交给 worker。
[thread_local_impl.cc](https://github.com/envoyproxy/envoy/blob/bad8280de85c25b147a90c1d9b8a8c67a13e7134/source/common/thread_local/thread_local_impl.cc)
里的 `runOnAllThreads` 同样通过各线程的 Dispatcher 分发工作。
这里的 `tls_` 常指 **Thread Local Storage**，不能看到 TLS 就理解成加密协议。

本地实验使用 `--concurrency 1`，有助于观察，但仍不能把整个 Envoy 进程理解成单线程。

## 4. 一次 HTTP 请求的源码旅程

```text
TCP accept
  → ActiveTcpListener / ActiveTcpSocket
  → ActiveStreamListenerBase：匹配 Filter Chain、创建连接和网络过滤器
  → HCM onData：交给 HTTP codec
  → HCM newStream / ActiveStream：建立请求流
  → ActiveStream::decodeHeaders
  → FilterManager::decodeHeaders：依次调用 HTTP decoder filters
  → Router::Filter::decodeHeaders：路由、Cluster、Host、超时/重试策略
  → UpstreamRequest：申请上游 stream，等待/接收连接池回调
  → 上游响应
  → Router / HTTP encoder filters / HCM / codec
  → 下游连接
```

### 4.1 连接建立：还没有 HTTP 路由

[active_stream_listener_base.cc](https://github.com/envoyproxy/envoy/blob/bad8280de85c25b147a90c1d9b8a8c67a13e7134/source/common/listener_manager/active_stream_listener_base.cc)
的 `newConnection` 中，可以找到：

- `findFilterChain`：根据连接属性选择网络过滤器链。
- `createServerConnection`：建立连接对象与 transport socket。
- `createNetworkFilterChain`：安装该连接的网络过滤器。

**Listener Filter、Network Filter、HTTP Filter 是不同层次。**
这里匹配 Filter Chain，不等于根据 HTTP Host/Path 选择业务路由。

### 4.2 HCM：把连接上的字节组织成 HTTP 流

[conn_manager_impl.cc](https://github.com/envoyproxy/envoy/blob/bad8280de85c25b147a90c1d9b8a8c67a13e7134/source/common/http/conn_manager_impl.cc) 只先读四个位置：

| 符号 | 先回答的问题 |
|---|---|
| `ConnectionManagerImpl::onData` | 谁把字节交给 codec 的 `dispatch`？ |
| `ConnectionManagerImpl::newStream` | 收到新 HTTP 流时创建什么对象？ |
| `ConnectionManagerImpl::ActiveStream::decodeHeaders` | 请求头如何进入处理流程？ |
| `ConnectionManagerImpl::ActiveStream::refreshCachedRoute` | 路由在哪里查询并缓存？ |

`ConnectionManagerImpl` 与 `ActiveStream` 的生命周期不同：一个面向连接，一个面向流。
尤其在 HTTP/2 中，不要把一个 TCP 连接当成一个请求。

codec 负责协议字节的解析/编码，HCM 负责流级处理的组织。
第一次不要跳进 HTTP/2 帧解析器；先追请求头就能建立主线。

### 4.3 FilterManager：最值得先理解的“暂停/恢复”

入口：[filter.h](https://github.com/envoyproxy/envoy/blob/bad8280de85c25b147a90c1d9b8a8c67a13e7134/envoy/http/filter.h)、
[filter_manager.cc](https://github.com/envoyproxy/envoy/blob/bad8280de85c25b147a90c1d9b8a8c67a13e7134/source/common/http/filter_manager.cc)。

先看 `FilterHeadersStatus` 和 `StreamDecoderFilter`，再看 `FilterManager::decodeHeaders`。
`Continue` 表示允许继续迭代；`StopIteration` 等状态要求按具体语义停止后续处理，
并可能等待回调、缓冲数据或产生本地响应。**停止迭代不等于阻塞线程，也不一定意味着请求失败。**

请求通常沿 decoder 链向 Router 前进，响应沿对应 encoder 链反向处理；
过滤器可以只实现一个方向，也可能提前发送 local reply，不是所有请求都会走完整条链。

读异步代码时固定问四个问题：

- 谁保存了状态？
- 谁持有回调？
- 谁调用继续处理？
- 流被 reset/destroy 时，定时器和等待中的操作由谁取消？

### 4.4 路由规则与 Router 过滤器不是同一个模块职责

[config_impl.cc](https://github.com/envoyproxy/envoy/blob/bad8280de85c25b147a90c1d9b8a8c67a13e7134/source/common/router/config_impl.cc) 负责路由配置与匹配，
从 `RouteMatcher::findVirtualHost`、`VirtualHostImpl::getRouteFromEntries` 入手。
对本课程的普通列表路由，可先理解为 Host 选 VirtualHost，再按配置顺序匹配 Route；
本版本还支持其他匹配机制，第一次不用展开。

[router.cc](https://github.com/envoyproxy/envoy/blob/bad8280de85c25b147a90c1d9b8a8c67a13e7134/source/common/router/router.cc) 的
`Filter::decodeHeaders` 使用路由结果执行转发决策：

1. 获取路由，处理未匹配、重定向/直接响应等分支。
2. 根据路由选择的 Cluster 名获取 `ThreadLocalCluster`。
3. 本版本普通路径通过 `cluster->chooseHost(this)` 选择 Host。
4. 进入 `continueDecodeHeaders`，继续上游池、超时/重试及请求处理。

别把“匹配 Route”“选择版本 Cluster”“在 Cluster 中选择实例 Host”混成一次选择。
实验 05 的 80/20 是版本 Cluster 的权重，并不等于单个 Cluster 内实例的 round-robin。
此外，HCM 和前置过滤器可能提前查询路由，不能认为路由第一次查询必然发生在 Router。

### 4.5 连接池与 UpstreamRequest：不等于每次都新建 TCP

重点看：

- [upstream_request.cc](https://github.com/envoyproxy/envoy/blob/bad8280de85c25b147a90c1d9b8a8c67a13e7134/source/common/router/upstream_request.cc)：
  `acceptHeadersFromRouter` 调用池的 `newStream`；`onPoolReady` 接收可用的上游对象。
- [HTTP 上游池适配](https://github.com/envoyproxy/envoy/blob/bad8280de85c25b147a90c1d9b8a8c67a13e7134/source/extensions/upstreams/http/http/upstream_request.cc)：
  `HttpConnPool::newStream` 把 Router 的通用池接口连接到 HTTP 池。
- [通用连接池](https://github.com/envoyproxy/envoy/blob/bad8280de85c25b147a90c1d9b8a8c67a13e7134/source/common/conn_pool/conn_pool_base.cc)：
  `newStreamImpl` 中观察可用连接、待处理请求和资源限制。

一次下游请求可以有多次上游尝试；一次上游尝试又可能复用已有连接。
`newStream` 不能按名字理解成“每次新建 TCP”，`onPoolReady` 也不保证总在未来异步触发；
已有资源可用时，某些回调可能内联执行。实现中特别处理了这种生命周期风险。

## 5. 把 12 个实验映射回源码

以下路径均相对于源码根目录；复制路径即可搜索。

| 实验 | 优先阅读的实现 | 应该追问 |
|---|---|---|
| 01 最小代理 | `source/common/http/conn_manager_impl.cc`、`source/common/router/router.cc` | 谁组织流，谁转发？ |
| 02 路径路由 | `source/common/router/config_impl.cc` | 无匹配如何走到 404？ |
| 03 Host 路由 | 同上，`RouteMatcher::findVirtualHost` | Host 与 Path 的匹配层级？ |
| 04 负载均衡 | `source/extensions/load_balancing_policies/round_robin/round_robin_lb.h` | 候选 Host 与轮询状态在哪里？ |
| 05 版本分流 | `source/common/router/config_impl.cc` | weighted cluster 如何成为最终路由结果？ |
| 06 超时 | `source/common/router/router.cc`，`onResponseTimeout` | 总超时定时器何时启动、何时取消？ |
| 07 重试 | `source/common/router/retry_state_impl.cc` | 哪些结果允许重试，预算如何消耗？ |
| 08 主动健康检查 | `source/extensions/health_checkers/http/health_checker_impl.cc` | 独立探测如何影响 Host 健康状态？ |
| 09 异常剔除 | `source/common/upstream/outlier_detection_impl.cc` | 业务失败怎样触发剔除、何时恢复？ |
| 10 熔断 | `source/common/upstream/resource_manager_impl.h`、`source/common/conn_pool/conn_pool_base.cc` | 哪个资源的 `canCreate()` 被拒绝？ |
| 11 本地限流 | `source/extensions/filters/http/local_ratelimit/local_ratelimit.cc` | `decodeHeaders` 怎样产生本地 429？ |
| 12 文件 RDS | `source/extensions/config_subscription/filesystem/filesystem_subscription_impl.cc`、`source/common/rds/` | 文件如何变为 worker 可读取的路由？ |

重试、健康检查、剔除、熔断、限流不是一套统一状态机。
例如本课程中的“熔断”主要是上游资源限制，不要直接套成按错误率打开/半开的断路器模型。

## 6. 动态配置：从实验 12 反向理解 xDS

```text
文件替换事件
  → FilesystemSubscriptionImpl::refresh / refreshInternal
  → 读取 DiscoveryResponse、解码资源、调用 onConfigUpdate
  → RdsRouteConfigSubscription：检查类型/数量/名称、接受路由配置
  → RdsRouteConfigProviderImpl：通过 tls_.runOnAllThreads 发布配置引用
  → worker 在新请求处理中取得路由配置
```

按顺序读：

1. [filesystem_subscription_impl.cc](https://github.com/envoyproxy/envoy/blob/bad8280de85c25b147a90c1d9b8a8c67a13e7134/source/extensions/config_subscription/filesystem/filesystem_subscription_impl.cc)：
   `start` 会先读取现有文件，后续 watcher 回调调用 `refresh`。
2. [watched_directory.cc](https://github.com/envoyproxy/envoy/blob/bad8280de85c25b147a90c1d9b8a8c67a13e7134/source/common/config/watched_directory.cc)：
   本实验配置目录 watcher，关注的是 `MovedTo` 事件。
3. [rds_route_config_subscription.cc](https://github.com/envoyproxy/envoy/blob/bad8280de85c25b147a90c1d9b8a8c67a13e7134/source/common/rds/rds_route_config_subscription.cc)：
   `onConfigUpdate` 检查资源，并区分接受与失败。
4. [rds_route_config_provider_impl.cc](https://github.com/envoyproxy/envoy/blob/bad8280de85c25b147a90c1d9b8a8c67a13e7134/source/common/rds/rds_route_config_provider_impl.cc)：
   `onConfigUpdate` 更新各线程的配置引用。
5. 回到 HCM，查 `snapped_route_config_`：理解请求持有配置快照，而不是每个步骤读取磁盘。

这也解释了之前 Mac 上遇到的问题：**文件内容变了**与**订阅者收到事件并接受更新**是两件事。
容器内发布解决的是本机文件事件触发问题；不能只看 JSON 就宣布路由已生效。
源码显示发布会经过线程分发，也不能假定所有 worker 在同一瞬间切换，或改写已在途请求的既有选择。

当前实验不是 gRPC xDS 控制平面。深入 ACK/NACK、ADS、SotW/Delta 前，先掌握这个
“传输/订阅 → 资源校验 → 配置发布 → 数据平面读取”的分层。

## 7. 从测试读行为，比从大文件头读到尾更有效

| 想理解什么 | 先读哪个测试 | 找什么 |
|---|---|---|
| 没有路由 | [router_test.cc](https://github.com/envoyproxy/envoy/blob/bad8280de85c25b147a90c1d9b8a8c67a13e7134/test/common/router/router_test.cc) | `RouteNotFound` |
| 请求超时 | 同上 | `UpstreamTimeout`、`UpstreamPerTryTimeout` |
| 过滤器本地响应 | [filter_manager_test.cc](https://github.com/envoyproxy/envoy/blob/bad8280de85c25b147a90c1d9b8a8c67a13e7134/test/common/http/filter_manager_test.cc) | `OnLocalReply` |
| round-robin | [round_robin_lb_test.cc](https://github.com/envoyproxy/envoy/blob/bad8280de85c25b147a90c1d9b8a8c67a13e7134/test/extensions/load_balancing_policies/round_robin/round_robin_lb_test.cc) | Host 集合变化与选择结果 |
| 文件订阅失败与恢复 | [filesystem_subscription_impl_test.cc](https://github.com/envoyproxy/envoy/blob/bad8280de85c25b147a90c1d9b8a8c67a13e7134/test/extensions/config_subscription/filesystem/filesystem_subscription_impl_test.cc) | `BadJsonRecovery`、`InitialFile` |

读测试分三步：准备了什么状态 → 触发哪个回调/定时器 → 断言了什么结果。
单元测试通常使用 mock，不能代替真实网络集成测试；本资料已有的 Docker 黑盒测试是另一层证据。

只读源码不需要 Bazel。将来准备好官方构建环境后，可从以下真实 target 入手：

```bash
# 在源码根目录运行；首次构建可能下载大量依赖，本次未执行
bazel test //test/common/router:router_test --test_arg=--gtest_filter=RouterTest.RouteNotFound
bazel test //test/extensions/config_subscription/filesystem:filesystem_subscription_impl_test
```

target 与测试名已核对，但这不代表当前 Mac 已具备运行这些命令的工具链。
构建前读 [DEVELOPER.md](https://github.com/envoyproxy/envoy/blob/bad8280de85c25b147a90c1d9b8a8c67a13e7134/DEVELOPER.md) 和
[bazel/README.md](https://github.com/envoyproxy/envoy/blob/bad8280de85c25b147a90c1d9b8a8c67a13e7134/bazel/README.md)，不要先尝试全仓库编译。

## 8. 五次阅读安排：继续沿用学习 → 练习 → 测试

| 次数 | 学习 | 练习 | 自测通过标准 |
|---|---|---|---|
| 1 | HCM、ActiveStream、Router | 跑实验 01，标出上述三个对象各自职责 | 解释连接和请求为何不是一一对应 |
| 2 | 路由匹配、Cluster、Host | 跑实验 02、04、05，分别找到对应源码 | 区分匹配路由、选版本、选实例 |
| 3 | FilterManager 与异步回调 | 读本地限流的 `decodeHeaders`，跑实验 11 | 解释 429 为什么不需要请求上游 |
| 4 | 上游尝试、超时与资源限制 | 跑实验 06、07、10，再读对应测试 | 解释重试次数、请求数、连接数的区别 |
| 5 | 文件订阅与线程配置发布 | 跑实验 12，串起 `refresh` 到 `tls_` 的路径 | 用文件、指标、响应三种证据证明更新 |

最短源码入门路线：**HCM → FilterManager → Router → UpstreamRequest → 文件 RDS**。
`main()` 和编译系统只做定位，不必作为第一周主要阅读对象。

每次在 [实验记录模板](../notes/template.md) 加四项：
“源码文件/符号、输入与输出、谁触发回调、对应测试”。
第一次先不展开 HTTP/3、Wasm、热重启、复杂 LB、全部 xDS 协议和内存优化。

## 9. 怎么验证本概览没有引用错版本或不存在的符号？

```bash
# 先按维护说明获取源码；从仓库根目录开始
cd envoy-learning
python3 scripts/check_source_overview.py
python3 scripts/check_materials.py
```

[源码定位清单](source-reading-map.json) 保存关键文件、符号和测试 target；
检查脚本核对本地 commit、文件及定位字符串，生成 `results/source-overview-check.json`。
它是导航一致性检查，不证明全部架构说明、不编译源码、不执行 C++ 测试。

本文的主要依据是上述固定版本源码、对应测试以及同版本仓库中的
[官方请求生命周期说明](https://github.com/envoyproxy/envoy/blob/bad8280de85c25b147a90c1d9b8a8c67a13e7134/docs/root/intro/life_of_a_request.rst)。
以后升级版本，先重新核对源码位置与实现，再迁移阅读笔记。
