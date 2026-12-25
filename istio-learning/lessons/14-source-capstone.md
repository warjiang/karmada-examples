# 14 从配置追到源码，再回到实验

目标：形成能继续深入的代码地图，而不是背一串目录。预计 2～3 次学习。

## 学习

先读 [源码 Overview](../docs/source-overview.md)：
入口启动、资源接入、PushContext、配置生成、xDS、agent/SDS。
固定源码为 1.32.1，不把主分支位置当作该版本已验证位置。
源文件/符号检查只证明导航有效，不代表 Go 单元测试或编译成功。

## 练习

1. 用 Header 灰度实验 02 做主线，找到 `BuildHTTPRoutesForVirtualService`。
2. 找到 `TranslateRoute`，解释 match、route action、timeout/retry 最终去哪里。
3. 往前追 `ConfigUpdate` / debounce / Push；往后看 RDS generator。
4. 找 `TestBuildHTTPRoutes`，挑一个和 Header/route 相关的用例手读输入与断言。
5. 完成 [综合挑战](../notes/capstone.md)，同时保存策略、响应与源码路径。

```bash
# 先按仓库 LEARNING.md 获取固定版本源码
python3 scripts/check_materials.py --with-source
bash lab.sh test-all
bash lab.sh stop
```

`test-all` 验证分场景基线，不验证你自行编写的综合策略。
源码可以只读，不要求先下载整个 Go/Bazel 构建环境。

## 测试

1. 哪段代码接入 Kubernetes 配置，哪段生成 Envoy route？
2. 为什么配置 push 需要合并与去抖，而不直接在 watch 回调里发给所有代理？
3. 如何用三层证据证明一次路由变更，而不是只引用源码？

完成标准：完成五次源码阅读任务、综合验收矩阵并能说清未验证范围。
[答案](../docs/answers.md) · [回到路线](../ROADMAP.md)
