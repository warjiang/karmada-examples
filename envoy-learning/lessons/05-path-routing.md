# 第 05 课：按路径选择服务

目标：理解匹配条件、规则顺序与路由动作。对应实验 **02**。

## 学习

打开 [路由配置](../labs/02-routing/envoy.yaml)。
`/users` 指向 users Cluster，`/orders` 指向 orders Cluster。
这里使用的是 `prefix` 前缀匹配，不是字符串完全相等。
因此 `/users/42` 和 `/users-extra` 都匹配 `/users` 前缀。
真实 API 需要严格边界时，要选择适当的路径匹配方式。

普通路由列表按顺序匹配；过早的通配前缀 `/` 会遮住后面的具体规则。
本实验没有兜底路由，以便观察未匹配场景。

## 练习

```bash
bash lab.sh start 02
curl -s 'http://127.0.0.1:18080/users/42'
curl -s 'http://127.0.0.1:18080/orders/99'
curl -i 'http://127.0.0.1:18080/missing'
curl -s 'http://127.0.0.1:18080/users-extra'
```

记录每条请求对应的状态码、实例和原始路径。
注意：匹配 `/users` 不会自动从发往后端的路径中删除 `/users`；
路径重写是独立配置，本实验没有开启。

## 测试

```bash
bash lab.sh test 02
```

自测：

1. 如果把 `prefix: /` 的规则放到列表最前面，会怎样？
2. 路径匹配是否自动意味着路径重写？

完成标准：能根据配置预测任意给定路径会去哪里。

下一课：[Host 路由](06-host-routing.md)。
