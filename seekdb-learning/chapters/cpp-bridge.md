# C++ 小桥：每次只补理解当前代码所需的知识

## 第一座桥：读懂一个距离函数

文件：[cpp/01_distance.cpp](../cpp/01_distance.cpp)。这是我们编写的教学示例，
不是从 seekdb 源码复制来的算法实现，也不代表真实引擎未使用 SIMD 或其他优化。

先只看函数签名：

```cpp
double l2_distance(const std::vector<float>& a, const std::vector<float>& b)
```

从左向右拆：

| 写法 | 在这里的含义 | 先怎么理解 |
|---|---|---|
| `double` | 返回双精度浮点数 | 最终给出一个距离 |
| `std::vector<float>` | 标准库的可变长度浮点数组类型 | 类似装数值的列表，但元素类型固定 |
| `&` | 这里是引用参数 | 使用调用者的数据，不复制整个数组 |
| `const` | 不允许经这个参数修改数组 | 只读地借用 |
| `a` / `b` | 两个形参名字 | 要比较的两个向量 |

注意：`std::vector` 是 C++ 的容器，不是数据库索引，更不是自动生成的语义表示。
在其他位置 `&` 还可能是取地址或位运算符，必须结合语法上下文，不能一律译成引用。

函数体先检查两个数组长度，再循环累加每一维差值的平方，最后开方。
`std::size_t` 用来表示大小/下标；`a.size()` 返回元素数量；
`static_cast<double>` 明确把分量转换为 double 后计算。
输入 float 的精度不会因为转成 double 就恢复，所以仍需要误差容限。

运行：

```bash
mkdir -p build
clang++ -std=c++17 -Wall -Wextra -Werror cpp/01_distance.cpp -o build/01_distance
./build/01_distance
```

预期距离约 `0.141421`，并通过正常距离、自距离和维度错误三个检查。
`-Werror` 会把编译器警告视为错误；这里不需要 CMake 或引擎依赖。

小练习：去掉签名里的 `&` 会发生什么？通常还能算对，但会按值传入并复制数组。
这说明“结果正确”和“资源代价合理”是两个问题。

## 第二座桥：读真实绑定层，而不是一下跳进整个引擎

已核对当前 wheel 的 `BUILD-INFO.json`，Python 绑定对应：

```text
repository: oceanbase/seekdb-bindings
commit: 0d1cd473db05b37f51496116ca4b7187545f5eb6
file: python/src/bindings.cpp
```

这个固定版本使用 nanobind 暴露 C++ 对象。先读以下对象即可，暂时不跟踪所有调用：

- `InstanceState`：持有 C 接口的运行时句柄，构造时打开，析构时处理释放。
- `Connection`：持有连接句柄，并用共享所有权保留实例状态。
- `Cursor`：保留连接并管理结果集，执行 SQL 后把行转换为 Python 对象。
- `SeekdbInstance`：向 Python 暴露运行时、连接参数和关闭方法。

真实代码中有这样两行：

```cpp
~Connection() { reset(); }
Connection(const Connection &) = delete;
```

逐行理解：

1. `~Connection()` 是析构函数。对象生命周期结束时，它负责释放持有的资源。
2. `reset()` 是这个类里定义的清理逻辑，不是“重启数据库”。
3. 第二行禁止拷贝构造。连接并不是可随意复制的普通数字；
   如果随意复制裸资源句柄，可能出现多个对象试图释放同一资源的问题。

这引出 RAII：把资源的获取、持有和释放与对象生命周期绑定。
可以类比 Python `with` 的目标，但不能认为两种语言的所有生命周期机制完全相同。

`std::shared_ptr` 表示共享所有权；引用计数让资源在还有合法持有者时不被提前释放。
它不意味着对象内部操作天然线程安全，也不负责数据库事务。
`std::move` 允许转移对象管理的资源，不等同于复制整块数据；
具体怎么转移由类型的移动构造/赋值实现决定。

## 不要把两条查询路径混起来

本课程：

```text
pylibseekdb 管生命周期；PyMySQL 经 socket 执行 SQL
```

原生接口可选路径：

```text
instance.connect() → C++ Connection / Cursor → C 驱动 → 本地 seekdb
```

所以 `Cursor::execute` 是后续理解绑定层的阅读入口，但不是我们当前 PyMySQL 查询的
必经函数。做源码导读时会明确标明哪些是真实执行路径，哪些是对照学习。

## 第三、四座桥：到对应章节再讲

- C API 返回码怎样转成 C++、Python 的错误；不要假设整个数据库核心都使用异常。
- 模板参数与实例化只讲正在读到的形式，不先做模板元编程训练。
- 互斥锁、作用域锁和 GIL 的边界，结合具体资源解释。
- 原生引擎内存管理、对象池和高性能结构，等有查询问题再进入。

阅读源码时，每个关键函数我们按同一套问题拆解：
输入是什么？输出是什么？可能怎样失败？内存/句柄属于谁？什么时候释放？
