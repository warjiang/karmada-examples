# Istio 学习实验室

接着 [Envoy 学习实验室](../envoy-learning/README.md) 继续：
从「自己写代理配置」走向「由控制面为一组服务生成配置」。
采用同样的 **学习 → 练习 → 测试 → 复盘**，包含 14 节中文课、8 个实验场景、
自动化流量断言与固定版本源码概览。

## 从这里开始

1. 打开 [ROADMAP：学习路线](ROADMAP.md)，先读第 01～03 课。
2. 按 [准备环境](docs/setup.md) 启动独立 kind 集群。
3. 每课先手动观察，再测试；最后对照 [答案](docs/answers.md) 复盘。
4. 入门后读 [源码 Overview](docs/source-overview.md)，不要一开始就编译整个项目。

```bash
# 从 karmada-examples 仓库根目录开始
cd istio-learning
python3 scripts/setup_tools.py
bash lab.sh start
bash lab.sh request
bash lab.sh test 01
bash lab.sh stop
```

后面的命令均在本目录执行。`start` 需要 Docker 正在运行、可访问镜像仓库；
首次下载会较慢。`test` 不自动创建集群，先 `start`。

## 学习目录

| 路径 | 用途 |
|---|---|
| [ROADMAP.md](ROADMAP.md) | 顺序、阶段验收、课程链接 |
| [lessons/](lessons/) | 14 课，每课都有练习和自测 |
| [docs/concepts.md](docs/concepts.md) | Envoy 与 Istio 的概念对照 |
| [docs/commands.md](docs/commands.md) | 操作速查及副作用 |
| [docs/troubleshooting.md](docs/troubleshooting.md) | 由现象到证据的排查顺序 |
| [docs/source-overview.md](docs/source-overview.md) | 真正源码路径、符号、阅读任务 |
| [labs/](labs/) | 7 份可编辑策略；第 08 实验读取运行配置 |
| [backend/server.py](backend/server.py) | 可延迟、可指定失败次数的后端 |
| [tests/test_lab.py](tests/test_lab.py) | 真实代理路径上的测试，不是 mock |
| [notes/](notes/) | 记录模板、综合挑战 |
| [results/README.md](results/README.md) | 实测范围、结果及未验证边界 |

## 实验拓扑与隔离

```text
Mac Docker Desktop
└── kind: istio-learning-lab（单节点，专用 kubeconfig）
    ├── istio-system: istiod
    └── mesh-lab
        ├── client   + Envoy ─┐
        ├── intruder + Envoy ─┼→ echo Service → echo-v1 / echo-v2（各带 Envoy）
        └── plain（无代理）───┘
```

只使用 `.state/kubeconfig` 和固定 context `kind-istio-learning-lab`；
不切换你的默认 context，不操作已有集群，不改变 Docker Desktop 配置。
API Server 绑定本机回环，业务 Service 是 ClusterIP，不发布公网端口。
kind 的节点容器有特权，Sidecar 初始化需要网络权限，这是本地学习环境，不是安全沙箱。

`start` 新建集群、安装 CRD/控制面及实验 namespace，可能下载数 GB 镜像；
`select` / `test` 会重置本实验三个具名策略（不是全 namespace 清空）。
`stop` 验证归属 token 后删除整个专用集群，集群内临时工作全部丢弃，资料/报告/镜像保留。
不要把自己的应用放进这个一次性集群。不要并发运行多个实验命令。

## 版本与边界

固定 Istio `1.32.1`，源码 commit `bb2b5b93fe0eb525c307b4f62fa98a01bc4dfd39`；
kind `v0.30.0`、Kubernetes 节点 `v1.34.0`。选择的是可复现组合，不承诺永远最新。
官方支持矩阵的核对日期为 2026-12-03，生产使用需重新检查安全更新。

Istio 的代理是它自己的发布构建，**不能用前一套实验的 Envoy v1.36.4 镜像替换**。
本实验使用 Sidecar + minimal profile；未安装网关、Prometheus/Kiali 或 Ambient。
Gateway、Ambient、多集群、生产证书生命周期是阅读扩展，不冒充已跑通的实验。
历史验证摘要见 [结果说明](results/README.md)；原始报告不随仓库发布，
重新运行产生的证据仅留本地并被 Git 忽略。
无需源码克隆即可阅读 Overview；可选源码校验见 [维护说明](../LEARNING.md)。
