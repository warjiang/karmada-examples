# 环境准备

请先准备 Docker Desktop、kubectl 和 Python 3.12+。
实验使用项目内 `.tools/kind` v0.30.0，不依赖或升级全局 kind。
Istio CLI 同样放在本项目 `.tools/istioctl`。

## 启动

先确认 Docker Desktop 已运行。建议给 Docker 至少 6～8 GB 内存并留出数 GB 磁盘。
这只是学习规模的资源建议，不是生产容量估算。

```bash
python3 scripts/setup_tools.py
bash lab.sh start
bash lab.sh status
bash lab.sh test 01
```

准备脚本支持 macOS ARM64 与 Linux x86_64；下载固定版本官方文件并验证固定 SHA256，
不运行远程 `curl | sh`，不改 shell 配置。需要 Python 3.12+（安全 tar 解包接口）。
GitHub 较慢时可设置 `GITHUB_PROXY`（如 `https://gh-proxy.com/`）前缀下载。
其他平台请从官方 release 选对应二进制和校验和，别运行不匹配的架构文件。

`kind.yaml` 让节点 containerd 优先通过 Docker Hub 镜像站拉取镜像（上游作为回退）；
直连 docker.io 正常的环境可以删掉 `containerdConfigPatches`。

`start` 使用 `kind.yaml` 创建 `istio-learning-lab`，安装 Istio minimal profile，
部署两个 echo 版本与三个客户端。minimal profile 没有 ingress gateway。
Python 镜像固定 digest；Istio 和节点镜像固定 release tag，
运行时实际 imageID 会写入报告，不声称所有镜像都已按 digest 锁定。

首次启动过程中有下载、节点引导、CRD/Webhook 安装、代理注入。
若命令失败，不要立即删集群；先看 [排障](troubleshooting.md)。
如果失败发生在 owner 标记写入之前，脚本会拒绝自动接管残留同名集群，
请人工核对它确实是本次创建的，再处理，不能绕过归属保护。

## 不修改默认上下文的手动操作

```bash
export KUBECONFIG="$PWD/.state/kubeconfig"
kubectl --context kind-istio-learning-lab -n mesh-lab get pods
.tools/istioctl --context kind-istio-learning-lab proxy-status
```

这里的 export 只影响当前 shell，不修改 `~/.kube/config`。
脚本每次传显式 kubeconfig/context，不依赖这个 export。
Pod exec 必须指定 `-c app`，否则容易误进代理容器。
业务域名只在集群里解析，宿主机 curl 该 Service 域名不是正确测试方法。

## 结束与恢复

```bash
bash lab.sh stop
```

只删除带本项目归属 token 的专用集群、项目 kubeconfig 和 owner 文件；
保留源码、学习资料、结果、工具与 Docker 镜像缓存。
集群内手工更改不能恢复；重新 `start` 从基线重建。
没有执行 Docker prune，也没有清理你的其他容器。
