# 官方阅读资料

以下为官方资料入口。实验固定为 Envoy v1.36.4；`latest` 页面可能是开发版，
查具体字段时优先在文档版本选择器中切到匹配版本。
本地配置是否被接受，以本项目固定镜像执行 `--mode validate` 的结果为准。

这里是阅读索引，不代表已经验证文档中每个特性。课程只覆盖 README 所列范围。

## 入门与请求路径

- [Life of a Request](https://www.envoyproxy.io/docs/envoy/latest/intro/life_of_a_request.html)
- [Configuration: Static](https://www.envoyproxy.io/docs/envoy/latest/start/quick-start/configuration-static.html)
- [HTTP filters](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/http/http_filters.html)
- [HTTP routing](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/http/http_routing.html)
- [Load balancing](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/load_balancing/load_balancing.html)

## 观察与故障治理

- [Admin interface](https://www.envoyproxy.io/docs/envoy/latest/start/quick-start/admin.html)
- [Access logging](https://www.envoyproxy.io/docs/envoy/latest/configuration/observability/access_log/usage.html)
- [Router filter：超时、重试与统计](https://www.envoyproxy.io/docs/envoy/latest/configuration/http/http_filters/router_filter.html)
- [Health checking](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/health_checking.html)
- [HealthCheck API：无流量探测间隔](https://www.envoyproxy.io/docs/envoy/latest/api-v3/config/core/v3/health_check.proto.html)
- [Outlier detection](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/outlier.html)
- [Circuit breaking](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/circuit_breaking.html)
- [HTTP local rate limit](https://www.envoyproxy.io/docs/envoy/latest/configuration/http/http_filters/local_rate_limit_filter.html)

## 动态配置

- [Dynamic configuration overview](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/operations/dynamic_configuration.html)
- [Subscription types](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/operations/dynamic_configuration.html#filesystem)
- [ConfigSource API](https://www.envoyproxy.io/docs/envoy/latest/api-v3/config/core/v3/config_source.proto.html)
- [xDS protocol](https://www.envoyproxy.io/docs/envoy/latest/api-docs/xds_protocol.html)
- [Official Sandboxes](https://www.envoyproxy.io/docs/envoy/latest/start/sandboxes/index.html)

## Docker 网络与端口

- [Compose networking](https://docs.docker.com/compose/how-tos/networking/)
- [Publishing ports](https://docs.docker.com/engine/network/port-publishing/)

## 阅读方法

每课只查当前实验使用的字段：先观察行为，再查字段定义，最后回到配置验证。
遇到与本课程版本不一致的示例，不要整段替换；先用临时副本和配置校验确认兼容性。
