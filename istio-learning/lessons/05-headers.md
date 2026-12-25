# 05 Header 灰度与匹配顺序

目标：让灰度组稳定走 v2，同时保留 v1 兜底。预计 45 分钟。

## 学习

HTTP 路由匹配有顺序；前面的无条件规则可能遮蔽后面的细分规则。
实验 02 先匹配 `x-canary: yes`，再用无条件规则兜底到 v1。
Header 分流是治理手段，不是身份认证：调用者可自行构造 Header。

## 练习

```bash
bash lab.sh select 02
bash lab.sh request --canary
bash lab.sh request
bash lab.sh test 02
```

打开 [02 配置](../labs/02-headers.yaml)，预测把兜底规则放第一条会怎样。
要实验这个反例，先保存文件副本；修改后手工 apply，
观察两个请求，再恢复原文件并重新 `test 02`。
配置更新不要求重启应用或代理；留意异步传播时间。

## 测试

1. 灰度 Header 值不匹配时去哪里？
2. 为什么要同时测试命中、无 Header 和错误 Header？
3. 能否只靠 `x-canary` 判断可信用户？

完成标准：02 自动测试通过，并能预测顺序错误的结果。
[答案](../docs/answers.md) · [下一课](06-weights.md)
