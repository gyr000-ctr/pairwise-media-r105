"""cubefog 核心 API（仅标准库）。

立方体裁剪空间为 [0, 1]^3。射线以参数形式 p(t) = a + t*d（d = b - a）
给出，先用 slab 法求射线与立方体的相交参数区间 [t0, t1]，再在该区间内
做数值积分：

- 均匀密度（非负实数）：Beer-Lambert 解析解 T = exp(-density * L)，
  L 为射线在立方体内的几何长度；
- 方向密度（可调用对象，返回路径点处的非负密度）：中点矩形法步进积分
  tau = sum density(p_i) * ds，T = exp(-tau)。

射线不穿过立方体时积分区间为空，透过率恒为 1。
"""

import math

# 模块级绑定，热点循环里减少全局/属性查找开销。
_isnan = math.isnan
_sqrt = math.sqrt
_exp = math.exp
_NEG_INF = float("-inf")
_POS_INF = float("inf")


def _check_point(p):
    """校验三维点：结构错误抛 ValueError，含 NaN 抛 ValueError。"""
    try:
        x = p[0]
        y = p[1]
        z = p[2]
    except (TypeError, IndexError, KeyError):
        raise ValueError("point must be a 3-component sequence")
    # 长度不为 3（含二维点等）一律视为非法点。
    try:
        if len(p) != 3:
            raise ValueError("point must have exactly 3 components")
    except TypeError:
        raise ValueError("point must be a 3-component sequence")
    if _isnan(x) or _isnan(y) or _isnan(z):
        raise ValueError("point components must not be NaN")
    return x, y, z


def _cube_interval(ax, ay, az, dx, dy, dz):
    """Slab 法求射线与 [0,1]^3 的相交参数区间。

    返回 (t0, t1)；不相交（含射线整体在立方体外侧）返回 None。
    调用前已保证各分量均非 NaN。
    """
    t0 = _NEG_INF
    t1 = _POS_INF

    if dx == 0.0:
        if ax < 0.0 or ax > 1.0:
            return None
    else:
        lo = -ax / dx
        hi = (1.0 - ax) / dx
        if lo > hi:
            lo, hi = hi, lo
        if lo > t0:
            t0 = lo
        if hi < t1:
            t1 = hi

    if dy == 0.0:
        if ay < 0.0 or ay > 1.0:
            return None
    else:
        lo = -ay / dy
        hi = (1.0 - ay) / dy
        if lo > hi:
            lo, hi = hi, lo
        if lo > t0:
            t0 = lo
        if hi < t1:
            t1 = hi

    if dz == 0.0:
        if az < 0.0 or az > 1.0:
            return None
    else:
        lo = -az / dz
        hi = (1.0 - az) / dz
        if lo > hi:
            lo, hi = hi, lo
        if lo > t0:
            t0 = lo
        if hi < t1:
            t1 = hi

    if t0 > t1 or t1 <= 0.0:
        return None
    if t0 < 0.0:
        t0 = 0.0
    return t0, t1


class CubeFog:
    """立方体纹理雾：方向密度 + 距离积分。"""

    def __init__(self, steps):
        # bool 是 int 的子类，单独排除，语义上不是合法步数。
        if isinstance(steps, bool) or not isinstance(steps, int):
            raise TypeError("steps must be an integer")
        if steps <= 0:
            raise ValueError("steps must be a positive integer")
        self._steps = steps

    def steps(self):
        """返回步进次数（整数）。"""
        return self._steps

    def transmittance(self, density, a, b):
        """射线 a -> b 的透过率。

        density 为非负实数时走均匀密度解析解；为可调用对象时按方向密度
        步进积分。密度为负或采样值为负/NaN 时抛 ValueError。
        """
        ax, ay, az = _check_point(a)
        bx, by, bz = _check_point(b)
        dx = bx - ax
        dy = by - ay
        dz = bz - az

        if isinstance(density, bool):
            raise TypeError("density must be a non-negative number or callable")
        if callable(density):
            return self._march(density, ax, ay, az, dx, dy, dz, False)
        if not isinstance(density, (int, float)):
            raise TypeError("density must be a non-negative number or callable")
        if density < 0.0 or _isnan(density):
            raise ValueError("density must be non-negative")

        # 零长度射线没有穿行距离。
        if dx == 0.0 and dy == 0.0 and dz == 0.0:
            return 1.0

        interval = _cube_interval(ax, ay, az, dx, dy, dz)
        if interval is None:
            return 1.0
        t0, t1 = interval
        length = _sqrt(dx * dx + dy * dy + dz * dz)
        # 均匀密度解析解 T = exp(-density * L)。
        return _exp(-float(density) * length * (t1 - t0))

    def march(self, a, b):
        """按内置方向密度场在立方体内步进积分，返回透过率。"""
        ax, ay, az = _check_point(a)
        bx, by, bz = _check_point(b)
        dx = bx - ax
        dy = by - ay
        dz = bz - az
        return self._march(_default_density, ax, ay, az, dx, dy, dz, True)

    def _march(self, density, ax, ay, az, dx, dy, dz, trusted):
        # 零长度射线：无积分路径。
        if dx == 0.0 and dy == 0.0 and dz == 0.0:
            return 1.0

        interval = _cube_interval(ax, ay, az, dx, dy, dz)
        if interval is None:
            return 1.0
        t0, t1 = interval

        n = self._steps
        h = (t1 - t0) / n
        ds = _sqrt(dx * dx + dy * dy + dz * dz) * h
        # 首个中点位置，随后以增量推进（每步省去三次乘法）。
        t = t0 + 0.5 * h
        x = ax + t * dx
        y = ay + t * dy
        z = az + t * dz
        hdx = h * dx
        hdy = h * dy
        hdz = h * dz

        tau = 0.0
        if trusted:
            # 内置密度场保证非负有界，热循环内不做逐点校验。
            for _ in range(n):
                tau += density(x, y, z) * ds
                x += hdx
                y += hdy
                z += hdz
        else:
            isnan = _isnan
            for _ in range(n):
                v = density(x, y, z)
                if v < 0.0 or isnan(v):
                    raise ValueError("directional density must be non-negative")
                tau += v * ds
                x += hdx
                y += hdy
                z += hdz
        return _exp(-tau)


def _default_density(x, y, z):
    """内置方向密度场：光滑、非负、有界（最大值 1，在 (1,1,1) 处）。

    rho(x, y, z) = (x^2 + y^2 + z^2) / 3，在 [0,1]^3 内取值范围 [0, 1]。
    """
    return (x * x + y * y + z * z) * (1.0 / 3.0)
