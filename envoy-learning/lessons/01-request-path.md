# 第 01 课：一个请求经过哪里？

目标：先有整体模型，再记配置字段。对应实验 **01**。

## 学习

客户端连接 Envoy，Envoy 再连接后端，这里存在两个连接方向。
对 Envoy 而言，客户端是 Downstream，后端是 Upstream。

Listener 接收连接；HTTP Connection Manager（HCM）解析 HTTP；
HTTP 过滤器处理请求；Router 根据路由把请求送往 Cluster；
负载均衡从 Cluster 中选择一个 Endpoint。
Router 是执行转发的过滤器，Route 是配置规则，两者不要混淆。

本项目还多了一层 Docker 端口映射：
宿主机 `18080` 映射到容器 `10000`，并不是两个 Listener。

阅读 [概念速查](../docs/concepts.md) 中的第一张图。

## 练习

```bash
bash lab.sh start 01
curl -i 'http://127.0.0.1:18080/hello?name=envoy'
```

观察响应中的 `instance`、`path` 和 `request_id`。
把 `orders-a` 标在你画的链路上，再把 18080、10000、8080 放到正确位置。
第二次修改 URL 路径，观察后端收到的 `path`。

## 测试

```bash
bash lab.sh test 01
```

预期：请求到达 `orders-a`，路径和查询参数保留，能观察到请求 ID。

先回答，再看 [参考答案](../docs/answers.md#第-01-课)：

1. Downstream 是固定指浏览器吗？
2. `orders-a:8080` 是 Listener 地址还是 Endpoint 地址？

完成标准：不看图，用一分钟解释请求路径。

下一课：[最小代理](02-minimal-proxy.md)。
