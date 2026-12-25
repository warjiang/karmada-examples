# 第 14 课：理解文件系统订阅

目标：知道动态路由文件的格式与更新方式。对应实验 **12**。

## 学习

启动配置中的 `rds` 指向 `/runtime/routes.json`，并指定路由名称 `local_route`。
该文件是包含 `version_info`、`resources` 和类型信息的 DiscoveryResponse，
不是一份新的 Bootstrap 配置。

JSON 是这里选择的资源序列化形式；主配置仍是 YAML。
不要把 `resources` 里的 RouteConfiguration 放到 `static_resources.clusters`。

文件监视依赖替换事件。本项目通过一次性测试容器先写 `/runtime/routes.next`，
再原子替换 `/runtime/routes.json`，并把整个 `.runtime` 目录挂载进 Envoy。
这比只绑定一个随后被替换的文件更适合动态订阅。
在这台 Mac 上直接替换宿主机文件没有触发 Envoy 更新，所以发布动作在容器内执行。

## 练习

```bash
bash lab.sh start 12
python3 -m json.tool .runtime/routes.json
bash lab.sh switch v2
python3 -m json.tool .runtime/routes.json
curl -s 'http://127.0.0.1:18080/'
```

比较两次文件输出，找到版本字符串和 Route 指向的 Cluster。
更新可能需要短暂收敛，重复 curl 直到返回 `version: v2`。
阅读 `tests/test_lab.py` 中的 `publish_route` 和 `replace_routes`，
理解为什么用文件替换。`scripts/lab.py` 中的 `publish` 仅用于启动前初始化。

## 测试

```bash
bash lab.sh test 12
```

自测：

1. 为什么动态资源文件不应该简单复制整份 envoy.yaml？
2. `version_info` 改了是否就能证明流量已经切换？

完成标准：能说明文件内容、文件事件、Envoy 接收与业务效果四个环节。

下一课：[动态更新验证](15-dynamic-update.md)。
