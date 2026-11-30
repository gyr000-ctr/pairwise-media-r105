# cubefog

## 题面（可直接粘贴）

立方体纹理雾（方向密度 + 距离积分）。约束：透过率按射线步进在立方体内积分且与均匀密度解析解 ≤1e-6；步长减半时误差单调下降；射线不穿过立方体时透过率为 1（≤1e-12）；方向密度非负；10 万次不超过 700 ms；非法步数可区分报错。 工作目录为仓库内的 cubefog/。 验收：cd cubefog && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd cubefog && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：图形渲染
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
