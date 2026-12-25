# 学习资料维护说明

从 [Envoy](envoy-learning/README.md) 到 [Istio](istio-learning/README.md)，
每课都包含学习、练习、自测与完成标准。实验限定在本地专用环境，不能直接用于生产。

## 不启动容器的资料检查

在仓库根目录执行，Python 3.10+：

```bash
python3 envoy-learning/scripts/check_materials.py
python3 istio-learning/scripts/check_materials.py
bash -n envoy-learning/lab.sh istio-learning/lab.sh
```

这些检查只覆盖课程结构、配置文件存在性、文档链接与 Python 语法，
不等于流量实验、YAML 语义验证或上游构建。
两套 `results/README.md` 保存迁移前的历史验证摘要；原始报告不随仓库发布。
新运行产生的报告仅留本地，默认被 Git 忽略。

## 可选：源码导航验证

Overview 的链接指向公开 GitHub 仓库的固定 commit，不依赖本机克隆。
若要搜索源码或验证符号，在仓库根目录执行：

```bash
git clone --depth 1 --branch v1.36.4 https://github.com/envoyproxy/envoy.git envoy-source-v1.36.4
git clone --depth 1 --branch 1.32.1 https://github.com/istio/istio.git istio-source-1.32.1
python3 envoy-learning/scripts/check_source_overview.py
python3 istio-learning/scripts/check_materials.py --with-source
```

克隆目录已忽略，不随 PR 提交。检查脚本核对实际 commit 与源码定位清单，
标签不匹配或工作树有改动会失败，不会自动覆盖源码。
已有克隆可通过 `--source-dir /path/to/checkout` 指定；相对路径按当前工作目录解析。
Istio 指定 `--source-dir` 时也会启用源码检查。
这些检查不编译项目，也不运行 C++ / Go 单元测试。

## 公开发布边界

- 只提交课程、实验配置、测试代码、公开版本锁定和人工整理的验证摘要。
- `.env.example` 只包含公开镜像 digest 与本地教学端口；复制得到的 `.env` 不提交。
- 不提交 `results/` 中的原始输出、`.state/`、`.runtime/`、`.tools/`、
  kubeconfig、证书/私钥、代理配置或工具缓存。
- 不提交企业内部域名/IP、内部仓库地址、个人目录、机器标识或访问凭据。
- `127.0.0.1`、`0.0.0.0`、Docker 服务名以及示例
  `echo.mesh-lab.svc.cluster.local` 是实验配置，不是实际企业基础设施。
- 发布前检查暂存区差异；不要用 `git add -f` 绕过上述忽略规则。
  忽略规则不是脱敏器，若需要公开新报告，应先人工提取最小必要摘要。

本文范围是这两套新增学习资料，不代表对仓库既有目录或 Git 历史完成安全审计。
