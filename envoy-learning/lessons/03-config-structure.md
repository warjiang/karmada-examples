# 第 03 课：读懂配置层级

目标：能把字段放到正确层级。对应实验 **01**。

## 学习

HCM 是 Network Filter，其内部又包含 HTTP Filters。
因此 `filter_chains[].filters` 与 `http_filters` 不是一回事。
`route_config` 定义路由，而 `http_filters` 定义处理模块。
本课程的 HTTP 过滤器链以 Router 结束。

`typed_config` 中的 `@type` 指定 Protobuf 配置类型；
字段即使名字正确，放错对象也会被 Envoy 拒绝。

阅读 [配置层级图](../docs/concepts.md#配置的包含关系)。

## 练习

1. 为实验 01 的 YAML 添加自己的注释，不改变字段值。
2. 找到 Endpoint 中的 `address: "orders-a"`，只把它改成 `"orders-b"`。
3. 在运行前预测 `instance` 将如何变化。

```bash
bash lab.sh validate 01
bash lab.sh start 01
curl -s 'http://127.0.0.1:18080/'
```

预期 `instance` 变成 `orders-b`。
随后将地址恢复为 `"orders-a"`；脚本不会自动恢复你的 YAML。

## 测试

```bash
bash lab.sh test 01
```

基准测试固定预期 orders-a，因此恢复前运行会失败，这是有意义的失败。

自测：

1. 为什么需要先校验，再做请求测试？
2. 修改宿主机映射端口与修改 Envoy Listener 端口有什么不同？

完成标准：提交一份带注释配置和“预测 → 实测 → 恢复”的记录。

下一课：[观察与排障](04-observability.md)。
