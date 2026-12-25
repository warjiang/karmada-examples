# 排障：先分层，再找证据

## 1. Kubernetes 还没工作

先看节点 Ready、Pod 状态、事件、Service selector 和 EndpointSlice。
ImagePullBackOff 是镜像获取问题，Pending 常与资源/调度有关；
不要先去修改 VirtualService。
所有 kubectl 命令使用本项目 kubeconfig，示例见 [setup](setup.md)。

```bash
kubectl --context kind-istio-learning-lab get nodes
kubectl --context kind-istio-learning-lab -n mesh-lab get pods -o wide
kubectl --context kind-istio-learning-lab -n mesh-lab get events --sort-by=.lastTimestamp
kubectl --context kind-istio-learning-lab -n mesh-lab get endpointslices
```

## 2. 注入失败

查看 namespace 标签、Pod 创建时间、注入 annotation 和真实容器列表。
旧 Pod 不会因为后补标签自动重建。注入 webhook 不可用时，查看 istiod Ready、
Webhook 配置和 apiserver 到 webhook 的连通性。
实验 `plain` 明确禁用了注入，这是对照组，不是故障。
本版默认使用原生 Sidecar，代理可能位于 `spec.initContainers` 且
`restartPolicy: Always`；只看 `spec.containers` 会误判没有注入。
对应运行状态在 `status.initContainerStatuses`，也应纳入镜像和就绪检查。

## 3. 路由不生效

先问“请求来自哪个 Pod，经过哪个代理”。从 plain 发出的请求不经过客户端 Envoy，
不能用它验证 outbound VirtualService 路由。
然后检查 host FQDN、HTTP 端口命名、match 大小写、规则顺序、
DR subset 标签与实际 Pod 标签、proxy-config routes/clusters/endpoints。

apply 成功 ≠ istiod 已计算 ≠ 代理已 ACK ≠ 后端可用。
`proxy-status` 的 SYNCED 只能证明配置同步状态的一部分。
用 `bash lab.sh inspect` 保存证据，而不是盲目重启所有 Pod。

## 4. 504 / 503 / 403 / 没有 HTTP 响应

| 现象 | 本实验故意触发的原因 | 还需排除 |
|---|---|---|
| 504 | 04 中路由 timeout 小于后端延迟 | 外层代理/应用也可能返回 504 |
| 503 | 05 中重试预算耗尽，后端持续失败 | 没有健康 endpoint、TLS 配置不匹配 |
| 403 | 07 中 ALLOW 未匹配请求身份 | 应用自己也可能返回 403 |
| 客户端 status=0 | 06/07 的明文被 STRICT 拒绝 | DNS、连接超时、网络故障 |

测试里的 `status=0` 是客户端脚本对传输异常的表示，不是真实 HTTP 状态码。
安全测试先证明 plain 在 PERMISSIVE 基线能访问，再收紧到 STRICT，
同时证明合法网格流量正常；这样才能减少把网络断开误判成策略生效的风险。
未抓包，不把这个行为测试宣称为密码学审计。

## 5. 权重波动 / 重试没看到三次

80/20 是概率分流，不保证每五个请求正好四个 v1。
测试用 300 个样本与宽容边界，只做 smoke test。

重试实验始终路由 v1 单副本，每个请求用全新 id，后端按 id 计数。
多副本状态不共享；改变副本数会破坏“第三次成功”的测试假设。
本套 GET 可以演示重试，不能据此给非幂等支付请求开启 5xx 重试。

## 6. 环境残留与安全恢复

脚本拒绝没有归属 token 的同名集群，不会“帮你接管”未知集群。
保留失败日志，检查 `kind get clusters`、节点 annotation 和 `.state/`，
确认归属后再决定恢复/清理。不要删除默认 kubeconfig，不执行全局 prune。
集群如果已损坏到 API 不可用，自动 stop 也会保守拒绝删除，需要人工确认目标。
