"""spotfade 核心 API（仅标准库）。

聚光衰减由两部分相乘得到：

1. 锥衰减 ``cone(cosang)``：以视线与光轴夹角的余弦为输入，内锥以内恒为
   1，外锥以外恒为 0，内外锥之间使用 GLSL 风格的平滑窗
   ``smoothstep(t) = t*t*(3 - 2*t)`` 过渡。该窗在两端的一阶导均为 0，
   因此整体关于 ``cosang`` 为 C1 连续，且窗值与解析多项式完全一致。
2. 距离窗 ``_distance(dist)``：``max(0, 1 - dist/range)``，随距离单调
   不增，在最大距离处恰好为 0。

两者均为非负、单调不增函数，其乘积（``attenuate``）同样单调不增。
"""

import math

__all__ = [
    "SpotFade",
    "SpotFadeError",
    "ConeAngleError",
    "RangeError",
]


class SpotFadeError(ValueError):
    """spotfade 参数错误的基类（仍是 ValueError）。"""


class ConeAngleError(SpotFadeError):
    """非法锥角（内/外锥余弦取值或次序非法）。"""


class RangeError(SpotFadeError):
    """非法距离（最大距离或求值距离非法）。"""


def _finite(value):
    """有限实数判定：NaN/Inf 均视为非法。"""
    return isinstance(value, (int, float)) and math.isfinite(value)


def _smoothstep(t):
    """GLSL smoothstep 解析窗：t*t*(3 - 2*t)，调用方保证 0 <= t <= 1。"""
    return t * t * (3.0 - 2.0 * t)


class SpotFade:
    def __init__(self, inner, outer, range_m):
        """构造聚光衰减器。

        参数
        ----
        inner: 内锥半角余弦，夹角小于内锥时衰减为 1。
        outer: 外锥半角余弦，夹角大于外锥时衰减为 0。
        range_m: 光照最大距离（米），必须为正有限值。

        锥角余弦须满足 ``1 >= inner > outer >= -1``；锥角与距离非法时
        分别抛出 :class:`ConeAngleError` 与 :class:`RangeError`
        （均为 :class:`ValueError` 子类），可区分捕获。
        """
        if not _finite(inner) or not _finite(outer):
            raise ConeAngleError(
                "inner/outer cone cosine must be finite numbers"
            )
        if not (-1.0 <= inner <= 1.0) or not (-1.0 <= outer <= 1.0):
            raise ConeAngleError(
                "inner/outer cone cosine must lie within [-1, 1]"
            )
        if not (inner > outer):
            raise ConeAngleError(
                "inner cone cosine must be strictly greater than outer"
            )

        if not _finite(range_m) or range_m <= 0.0:
            raise RangeError("range must be a positive finite number")

        self.inner = float(inner)
        self.outer = float(outer)
        self.range_m = float(range_m)
        # 预算倒数，热路径上避免一次除法。
        self._inv_width = 1.0 / (self.inner - self.outer)
        self._inv_range = 1.0 / self.range_m

    def cone(self, cosang):
        """锥衰减，取值 [0, 1]，关于 cosang 单调不增且 C1 连续。"""
        if not _finite(cosang):
            raise ConeAngleError("cosang must be a finite number")
        if cosang > 1.0 or cosang < -1.0:
            raise ConeAngleError("cosang must lie within [-1, 1]")

        if cosang >= self.inner:
            # 内锥以内：恒为 1（边界处解析窗亦为 1）。
            return 1.0
        if cosang <= self.outer:
            # 外锥以外：恒为 0（边界处解析窗亦为 0）。
            return 0.0

        t = (cosang - self.outer) * self._inv_width
        return _smoothstep(t)

    def _distance(self, dist):
        """距离窗：线性衰减到最大距离处为 0，之后钳为 0。"""
        if not _finite(dist) or dist < 0.0:
            raise RangeError("dist must be a non-negative finite number")
        if dist >= self.range_m:
            return 0.0
        return 1.0 - dist * self._inv_range

    def attenuate(self, cosang, dist):
        """总衰减 = 锥衰减 × 距离窗，取值 [0, 1]。"""
        # 分别复用两个子方法的参数校验，错误类型保持可区分。
        return self.cone(cosang) * self._distance(dist)
