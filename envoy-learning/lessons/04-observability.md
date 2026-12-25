# 第 04 课：用证据排障

目标：学会看响应、访问日志、实际配置和统计。对应实验 **01、02**。

## 学习

响应只告诉你外部表现。访问日志提供 `code`、`flags`、`details`、
`cluster`、`upstream`、`duration_ms` 等定位线索。
`/config_dump` 显示正在使用的配置；`/stats` 提供计数；`/clusters` 展示上游状态。

仅看到 404，不能判断是 Envoy 没匹配到路由还是后端返回了 404。
通过是否选择了上游、响应详情等线索才能进一步区分。

## 练习

```bash
bash lab.sh start 02
curl -i 'http://127.0.0.1:18080/orders'
curl -i 'http://127.0.0.1:18080/missing'
bash lab.sh logs
curl -s 'http://127.0.0.1:19000/config_dump' | python3 -m json.tool
curl -s 'http://127.0.0.1:19000/stats?filter=ingress_http'
```

比较两个请求的状态、`flags`、`details` 和 `upstream`。
预期 `/missing` 不匹配路由并返回 404，可在日志中看到 `NR` 与 `route_not_found`。

## 测试

```bash
bash lab.sh test 02
```

自测：

1. 本地 YAML 与 config_dump 不一致时，哪个说明当前运行状态？
2. 为什么管理端口不能直接暴露到公网？

完成标准：写出一份带日志证据的 404 分析。

下一课：[路径路由](05-path-routing.md)。
