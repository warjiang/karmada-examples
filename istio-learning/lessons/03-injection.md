# 03 注入与最小网格

目标：认识代理如何进入 Pod，以及哪个进程真正执行请求。预计 60 分钟。

## 学习

Sidecar 自动注入在 Pod 创建的 admission 阶段修改 Pod 定义。
本实验在创建工作负载前给 namespace 设置 `istio-injection: enabled`。
注入不仅是“多一个容器”，还包括代理启动、网络截获和证书等配置。
已有 Pod 不会因为 namespace 标签改变自动增加容器。

client / intruder / echo-v1 / echo-v2 有 Envoy；plain 显式不注入。
代理容器通常名为 `istio-proxy`，其中 pilot-agent 管理 Envoy。
本次安装使用 Kubernetes 原生 Sidecar：`istio-proxy` 在 `initContainers` 中，
并设 `restartPolicy: Always`，因此会持续运行；不是执行一次就退出的普通 init 容器。
测试同时识别传统代理容器和这种原生 Sidecar，不能只数 `spec.containers`。

## 练习

```bash
bash lab.sh start
bash lab.sh status
bash lab.sh request
bash lab.sh request --client plain
bash lab.sh test 01
```

请求返回 JSON 中找 `version` 与 `pod`，再看 `results/01.json` 的容器清单。
注意 plain 是连通性对照，不是用来验证 outbound 路由的同等客户端。

## 测试

1. namespace 标签改变后为什么一般需要重建旧 Pod？
2. 为什么 `kubectl exec` 要指定 `-c app`？
3. plain 没代理，却能访问带代理的服务，是否说明 mTLS 没有能力生效？

完成标准：实验 01 通过，并能解释 PERMISSIVE 基线的明文行为。
[答案](../docs/answers.md) · [下一课](04-routing.md)
