# shadowpenumbra

## 题面（可直接粘贴）

半影估算（光源面积 + 遮挡距离）。约束：半影宽度按光源半径与遮挡体距离解析求出且与解析式 ≤1e-9；点光源时半影为 0（≤1e-12）；可见度在半影内按面积比例单调过渡；遮挡体贴近接收面时半影收缩（单调）；1 万次求值不超过 400 ms；非法光源半径可区分报错。 工作目录为仓库内的 shadowpenumbra/。 验收：cd shadowpenumbra && python -m pytest tests -q。 实现只允许使用 Python 标准库。

## 运行方式

```bash
cd shadowpenumbra && python -m pytest tests -q
```

初始 15 failed（实现前）。仅使用 Python 标准库。

## 字段

- 所属领域：游戏、图形与多媒体
- 子方向：图形渲染
- 任务类型：Bugfix
- 语言/框架：Python 3, pytest
- 环境可复现等级：无外部依赖
