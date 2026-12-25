# 资料与版本证据

核对日期：2026-12-04。技术结论优先看匹配版本的包、源码和官方文档；
不把浮动的 develop 分支当成已经安装的稳定版本。

## 1. 安装包与 API

```text
https://pypi.org/project/pylibseekdb/
https://pypi.org/pypi/pylibseekdb/json
```

通过官方 PyPI JSON 确认并安装 `1.4.1.post2`，最初验证所用 wheel：

```text
pylibseekdb-1.4.1.post2-cp312-abi3-macosx_15_0_arm64.whl
SHA256: e5ec4f9af9dfde3616093545ec4f145a45002e20bd5ee6b52d4f19a4dff005f1
PyPI upload: 2026-11-26T03:23:24.504196Z
```

包说明描述了独立本地运行时、`SeekdbInstance` 生命周期、Unix socket、
PyMySQL 连接参数与升级的逻辑导出/导入方式。
版本变更后应重新核对接口，不要直接用新 wheel 打开旧版本数据目录。

## 2. 安装包自带的版本证据

```text
.venv/lib/python3.12/site-packages/pylibseekdb/BUILD-INFO.json
bindings_commit: 0d1cd473db05b37f51496116ca4b7187545f5eb6
seekdb_commit: ab58f3d233bc77481ef409cef7c42abc59326902
engine_version: 1.4.1.0
```

固定版本源码入口：

```text
https://github.com/oceanbase/seekdb-bindings/blob/0d1cd473db05b37f51496116ca4b7187545f5eb6/python/src/bindings.cpp
https://github.com/oceanbase/seekdb-bindings/blob/0d1cd473db05b37f51496116ca4b7187545f5eb6/lib/include/seekdb/seekdb.h
https://github.com/oceanbase/seekdb/tree/ab58f3d233bc77481ef409cef7c42abc59326902
```

课程编写时已阅读 `bindings.cpp`；没有下载、完整阅读或编译 seekdb 引擎仓库。
课程的 C++ 距离函数是独立教学示例，不能当作上述源码的摘录。

## 3. 后续查询官方文档的入口

```text
https://docs.seekdb.ai/
https://docs.seekdb.ai/seekdb/zh-CN/changelog/
https://docs.seekdb.ai/seekdb/zh-CN/vector-index-overview/
https://github.com/oceanbase/pyseekdb
```

后续章节涉及异步向量索引、分支合并、实验特性时，会重新查对应版本再写测试。
目前没有声称那些章节已经验证。
