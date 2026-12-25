# 02 先理解 Kubernetes 的服务发现

目标：不把 Kubernetes 的基础连通性问题误归因给 Istio。预计 60 分钟。

## 学习

Deployment 管理 Pod；Pod 有可变化的地址；
Service 用 selector 选择工作负载，EndpointSlice 保存服务后端信息。
DNS 名称给客户端稳定入口，但这不等于 Pod 地址永远不变。
Istio 从 Kubernetes 发现服务与 endpoint，再为代理生成配置。

本实验 Service `echo` 选中 `app: echo`，
v1/v2 Pod 还分别有 `version: v1/v2` 标签。
DestinationRule 的 subset 在服务候选集上按标签划分，不创建 Pod。

## 练习

按 [setup](../docs/setup.md) 启动环境并导出项目 kubeconfig。

```bash
kubectl --context kind-istio-learning-lab -n mesh-lab get pods --show-labels
kubectl --context kind-istio-learning-lab -n mesh-lab get svc echo -o yaml
kubectl --context kind-istio-learning-lab -n mesh-lab get endpointslices -l kubernetes.io/service-name=echo -o yaml
```

列出两个 endpoint 的 Pod 对应关系。找出 Service 的端口名 `http`、
服务端口 8080 和容器端口；解释端口命名为什么会帮助协议识别。
本课不修改 selector，保留可用基线。

## 测试

1. Service 能选到 v1/v2，为什么最终请求仍可只走 v1？
2. subset 写成 `version: v3` 会创建 v3 Pod 吗？
3. Mac 上无法解析 `echo.mesh-lab.svc.cluster.local` 能证明 Istio 坏了吗？

完成标准：找到 Service → EndpointSlice → Pod 标签的证据链。
[答案](../docs/answers.md) · [下一课](03-injection.md)
