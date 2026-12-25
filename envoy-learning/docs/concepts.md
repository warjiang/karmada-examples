# 概念速查：把字段放回请求路径

## 一张图

```text
宿主机 curl :18080
    └─ Docker 端口映射 → Envoy Listener :10000
          └─ Filter Chain
                └─ Network Filter：HCM
                      └─ HTTP Filters
                            ├─ 可选：本地限流等过滤器
                            └─ Router
                                  ├─ RouteConfiguration
                                  │    └─ VirtualHost：匹配 Host
                                  │          └─ Route：匹配路径等条件
                                  └─ 选中的 Cluster
                                        └─ 负载均衡选择 Endpoint
                                              └─ 连接池连接后端 :8080
```

这是概念关系图，不表示路由只会在 Router 执行到最后时才被查询；
一些前置 HTTP 过滤器也会读取路由配置。本课程不展开路由缓存和过滤器变更路由的细节。

## 核心对象

| 对象 | 记忆问题 | 本项目中的位置 |
|---|---|---|
| Downstream | 谁连接到这个 Envoy？ | 宿主机 curl 或测试容器 |
| Upstream | Envoy 主动连接谁？ | 四个后端服务 |
| Listener | 在哪里接收连接？ | `listeners[].address` |
| Filter Chain | 连接采用哪组网络处理逻辑？ | `filter_chains[].filters` |
| HCM | 谁理解 HTTP 并承载 HTTP 过滤器？ | `http_connection_manager` |
| HTTP Filter | 对 HTTP 消息做什么处理？ | HCM 中的 `http_filters` |
| VirtualHost | 请求的 Host 属于哪套路由？ | `route_config.virtual_hosts` |
| Route | 满足什么条件、执行什么动作？ | `virtual_hosts[].routes` |
| Router Filter | 谁执行上游 HTTP 转发？ | `envoy.filters.http.router` |
| Cluster | 哪个逻辑后端服务组？ | `static_resources.clusters` |
| Endpoint | 具体连接哪个实例？ | `load_assignment.endpoints` |

一个 Cluster 可以有多个 Endpoint；多个版本也可以拆成多个 Cluster。
Cluster 不是 Kubernetes 集群。Host 是 HTTP 请求头，Endpoint 地址属于网络连接目标。

## 配置的包含关系

```text
static_resources
├── listeners
│   └── filter_chains
│       └── filters
│           └── typed_config（HCM）
│               ├── route_config 或 rds
│               ├── access_log
│               └── http_filters
└── clusters
    └── load_assignment
        └── endpoints
            └── lb_endpoints
```

`typed_config` 和 `@type` 告诉 Envoy 按哪种扩展配置类型解析字段，
不应随意删掉 `@type`，也不要混用不同过滤器的字段。

## 连接不是请求

一个 TCP 连接可以承载多个 HTTP 请求。连接池会复用上游连接；
HTTP/2 还可在单个连接上复用并发流。因此连接数、请求并发数、请求速率不是同一个量。
实验采用单 worker 简化观察，不应把结果当作多线程生产环境的精确调度保证。

## 治理能力的边界

- 连接超时：建立上游连接允许耗费多久。
- 路由超时：等待完整上游响应的总预算，涵盖重试；不是每次尝试独立得到相同总预算。
- 单次尝试超时：限制某次尝试，仍受总预算约束。
- 重试：满足条件时增加尝试；并不保证成功，还会放大负载。
- 主动健康检查：发出独立探测，决定实例是否健康。
- 异常实例剔除：根据实际请求失败等信号暂时移除实例。
- 熔断：约束上游连接、待处理请求、并发请求、重试等资源。
- 本地限流：控制单个代理中的请求速率/突发量；不是集群全局配额。

重试只应用于业务确认可以安全重复的请求。不能因为一次 POST 返回 503，
就假设后端没有执行写操作。本课程用只读、可控的模拟请求。

## 静态与动态

| API | 资源 | 对应的概念 |
|---|---|---|
| LDS | Listener | 监听器和相关过滤器 |
| RDS | RouteConfiguration | HTTP 路由 |
| CDS | Cluster | 服务组 |
| EDS | ClusterLoadAssignment | Endpoint 集合 |
| SDS | Secret | 证书等秘密资源 |

Envoy 是数据平面，实际处理请求；控制平面提供配置。
第 12 个实验使用文件系统 RDS，不包含 gRPC 管理服务器，
也不演示 ADS、协议 ACK/NACK 或 EDS 更新。
`lab.sh switch` 只是一个将路由资源写入文件的发布工具，不是完整控制平面。

资料来源与深入阅读见 [官方资料](sources.md)。
