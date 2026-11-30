"""shadowpenumbra 核心 API（仅使用 Python 标准库）。

几何约定
--------
- 半径 ``radius`` 的圆形面光源与接收面平行，间距为 ``dist``。
- ``blocker_dist``（记为 h）是遮挡体到 *接收面* 的距离，满足
  ``0 <= h < dist``；遮挡体到光源的距离为 ``dist - h``。
- 由相似三角形，接收面上半影宽度的解析式为::

      w(h) = radius * h / (dist - h)

  点光源（radius = 0）时 w 恒为 0；h -> 0（遮挡体贴近接收面）时 w 单调收缩到 0。
- ``x`` 是接收面上从半影全亮外缘向本影方向度量的距离：
  ``x <= 0`` 全亮，``x >= w`` 全遮挡，半影内按光源圆盘被直线切割后的
  可见面积比例（圆冠面积 / 圆盘面积）单调过渡。
"""

import math


class Penumbra:
    """面光源半影估算器。"""

    def __init__(self, radius, dist):
        """构造面光源。

        参数
        ----
        radius: 光源半径，必须为非负有限数（点光源传 0.0）。
        dist: 光源到接收面的距离，必须为正有限数。
        """
        if not math.isfinite(radius) or radius < 0.0:
            raise ValueError(
                "非法光源半径 %r：必须为非负有限实数" % (radius,)
            )
        if not math.isfinite(dist) or dist <= 0.0:
            raise ValueError(
                "非法光源距离 %r：必须为正有限实数" % (dist,)
            )
        self.radius = float(radius)
        self.dist = float(dist)

    @staticmethod
    def _finite(value, name):
        if not math.isfinite(value):
            raise ValueError("非法%s %r：必须为有限实数" % (name, value))
        return float(value)

    def _check_blocker(self, blocker_dist):
        h = self._finite(blocker_dist, "遮挡距离")
        if h < 0.0 or h >= self.dist:
            raise ValueError(
                "非法遮挡距离 %r：必须满足 0 <= blocker_dist < dist(%r)"
                % (blocker_dist, self.dist)
            )
        return h

    def width(self, blocker_dist):
        """半影宽度（解析解）。

        w = radius * blocker_dist / (dist - blocker_dist)
        """
        h = self._check_blocker(blocker_dist)
        return self.radius * h / (self.dist - h)

    def visibility(self, x, blocker_dist):
        """接收面位置 ``x`` 处的可见度，返回 [0.0, 1.0] 内的 float。

        半影内把遮挡边缘反投影到光源圆盘上，按被遮挡圆冠面积占圆盘
        总面积的比例求可见度，随 x 单调递减；半影外分别恒为 1 / 0。
        """
        x = self._finite(x, "位置")
        h = self._check_blocker(blocker_dist)
        w = self.radius * h / (self.dist - h)

        # 点光源：硬阴影，无半影过渡。
        if w == 0.0:
            return 1.0 if x <= 0.0 else 0.0
        if x <= 0.0:
            return 1.0
        if x >= w:
            return 0.0

        # 归一化切割线位置：u=0 时切线在圆盘边缘（遮挡 0），
        # u=1 时切到对侧边缘（遮挡整个圆盘）。
        d = 1.0 - 2.0 * (x / w)
        if d > 1.0:
            d = 1.0
        elif d < -1.0:
            d = -1.0

        # 单位圆盘上圆冠面积占比：(acos(d) - d*sqrt(1-d^2)) / pi
        blocked = (math.acos(d) - d * math.sqrt(1.0 - d * d)) / math.pi
        vis = 1.0 - blocked
        if vis < 0.0:
            return 0.0
        if vis > 1.0:
            return 1.0
        return float(vis)
