# 01：从启动到第一条 SQL

目标：跑通真实数据库，知道每一步在创建或释放什么资源。今天不学 HNSW，也不编译引擎。

## 1. 学习：六步，而不是一段魔法

1. `open_lab("lab01")`：在课程目录创建隔离数据目录，启动本地运行时。
2. `db.connection()`：打开指向 `test` 数据库的连接。
3. `connection.cursor()`：获得执行 SQL 的游标。
4. `CREATE TABLE`：定义表的列与主键。
5. `INSERT` / `SELECT`：写入与读回数据。
6. 离开 `with`：按游标、连接、实例的顺序释放资源。

`with` 是 Python 的上下文管理机制。这里用它保证即使代码报错，也会执行关闭逻辑；
不要把所有 `with` 都理解为“自动提交事务”，本课程在连接上显式设置了 `autocommit=True`。

## 2. 上手：先预测输出

打开 [lab01_hello.py](../seekdb_course/lab01_hello.py)，先不用钻进 `runtime.py`。
你预计 `SELECT id, title ...` 会返回几行？每行有几列？

先按 [README 的环境准备步骤](../README.md#环境准备与运行)安装依赖。
在仓库根目录打开终端后执行；如果已经位于 `seekdb-learning/`，不要重复 `cd`：

```bash
cd seekdb-learning
.venv/bin/python -m seekdb_course.lab01_hello
```

成功时你会看到：

```text
Python binding: pylibseekdb 1.4.1.post2
Data directory: .../.data/lab01-随机后缀
Engine version and database: ('5.7.25-OceanBase seekdb-v1.4.1.0', 'test')
Query result: ((1, '我的第一条 seekdb 笔记'),)
PASS: Chinese text round-trips correctly.
Connection and local runtime have been closed.
```

`5.7.25-...` 是版本字符串中的兼容标识，不要据此认为正在运行 MySQL 5.7 进程。
固定版本验证输出含 `seekdb-v1.4.1.0`；Python 发行包的 `post2` 是包装层的版本标记。

## 3. 拆解最重要的 SQL

```sql
CREATE TABLE first_notes (
    id INT PRIMARY KEY,
    title VARCHAR(200) NOT NULL
);
```

- `id`：整数标识；主键要求每行唯一，且不可为 NULL。
- `title`：标题，不能缺失为 SQL NULL。
- 表结构不是普通 Python 列表：约束由数据库执行。

脚本把值交给 `%s` 参数：

```python
cursor.execute(
    "INSERT INTO first_notes (id, title) VALUES (%s, %s)",
    (1, "我的第一条 seekdb 笔记"),
)
```

这是 PyMySQL 的参数接口，不是让你使用 Python 的 `%` 或 f-string 拼 SQL。
参数代表值，不代表表名和列名。PyMySQL 会进行适当的转义；
这不等同于声称这里使用了服务端预编译协议。

## 4. 测试：成功不是“没有红字”

脚本不仅打印，还验证返回的行与预期完全一致。不一致会抛错并非零退出。
进一步运行一个明确的数据库测试：

```bash
.venv/bin/python -m unittest tests.test_basics.SeekdbBasicsTests.test_chinese_text_roundtrip -v
```

测试会单独创建一份合成数据，不触碰刚才的实验目录。

## 5. 小练习

1. 把插入标题改成自己的学习目标，同时修改紧随其后的预期结果，重新运行。
2. 在同一次运行中，用相同主键再插入一行。先预测是覆盖、增加，还是报错。
   观察错误后撤回这次练习改动，保留基础示例可重复运行。
3. 如果只是重新运行原脚本，为什么不会因上次的主键 1 而报错？

第 3 题很重要：每次运行使用新的隔离数据目录，不是数据库自动丢弃重复主键。
若要测试真正的“重开旧数据”，必须显式重开同一目录，后续测试已有该场景。

## 本章验收

请用自己的话回答：

1. 实例、连接、游标有什么区别？
2. 为什么关闭连接不等于删除数据？
3. `cursor.execute(sql, parameters)` 为什么比拼接用户输入更合适？

答完就可以进入事务章节。无需先理解 Python/C++ 绑定内部。
