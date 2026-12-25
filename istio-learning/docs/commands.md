# 命令速查

全部在 `istio-learning/` 执行；不要并发执行。

| 命令 | 行为 / 副作用 |
|---|---|
| `python3 scripts/setup_tools.py` | 下载并校验本地工具，不修改系统 PATH |
| `bash lab.sh start` | 创建独立集群、安装控制面、部署工作负载、回到 01 |
| `bash lab.sh list` | 列出 8 个场景 |
| `bash lab.sh select 02` | 重置具名安全策略及路由，再应用 02 |
| `bash lab.sh request --canary` | 从 client 应用容器发一个灰度请求 |
| `bash lab.sh request --client plain` | 从无代理容器发请求 |
| `bash lab.sh request --client intruder` | 从另一服务身份发网格请求 |
| `bash lab.sh request --path '/delay?seconds=0.5'` | 注入后端延迟 |
| `bash lab.sh test 05` | 先回基线，再应用 05，断言重试次数 |
| `bash lab.sh test-all` | 顺序跑 01～08，覆盖 results 下同名报告 |
| `bash lab.sh inspect` | 保存四类 proxy-config + proxy-status + analyze |
| `bash lab.sh status` | 查看本实验 namespace 资源 |
| `bash lab.sh stop` | 删除专用集群，保留资料/镜像/工具 |
| `python3 scripts/check_materials.py` | 课程、配置文件存在性、本地文档链接与语法；不要求源码克隆 |
| `python3 scripts/check_materials.py --with-source` | 额外验证固定源码索引；先按维护说明获取源码 |

需要原生命令时，先按 [setup](setup.md) 导出项目 kubeconfig。

```bash
kubectl --context kind-istio-learning-lab -n mesh-lab get endpointslices -l kubernetes.io/service-name=echo
kubectl --context kind-istio-learning-lab -n mesh-lab get virtualservice,destinationrule -o yaml
kubectl --context kind-istio-learning-lab -n mesh-lab get peerauthentication,authorizationpolicy -o yaml
.tools/istioctl --context kind-istio-learning-lab analyze -n mesh-lab
.tools/istioctl --context kind-istio-learning-lab proxy-status
.tools/istioctl --context kind-istio-learning-lab proxy-status --verbosity 1
```

1.32.1 默认摘要只列订阅类型；逐类 SYNCED 状态用 `--verbosity 1`，
自动检查使用 `-o json`，不依赖旧版表格格式。

手工编辑配置后用 `kubectl ... apply -f labs/02-headers.yaml`，
不要马上 `test 02` 并误认为测试保留了所有现场：它会重置到基线并重新应用该文件。
统计测试容忍随机波动，不是性能测试。
