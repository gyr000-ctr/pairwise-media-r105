"""lightlink 核心 API（仅标准库）。

光照链接：位掩码求交 + 分组过滤 + 组内权重重归一。

- 链接判定：两个掩码按位与（&）非零即为链接，与逐位布尔求交一致。
- 分组：光源按掩码值分组；过滤保留与链接掩码同组（掩码相等）的光源，
  结果与暴力逐一筛选完全一致。掩码为 0 的光源不属于任何组，永不贡献。
- 权重：同组光源按强度成正比重归一，总和为 1；不贡献的光源权重为 0.0。
- 掩码位宽可导出：bit_width == mask.bit_length()（解析式 floor(log2(mask)) + 1，
  mask 为 0 时为 0）。
- 非法掩码抛 MaskError，非法强度抛 IntensityError，二者可区分（均为 ValueError 子类）。
"""

import math

__all__ = ["LightLink", "MaskError", "IntensityError"]


class MaskError(ValueError):
    """非法掩码（类型不是 int、为负数等）。"""


class IntensityError(ValueError):
    """非法强度（非实数、负数、NaN 或无穷）。"""


def _check_mask(mask, what="mask"):
    """校验掩码：必须为非负 int（bool 除外）。返回原值。"""
    if isinstance(mask, bool) or not isinstance(mask, int):
        raise MaskError("%s 必须是 int，得到 %r" % (what, type(mask).__name__))
    if mask < 0:
        raise MaskError("%s 必须为非负整数，得到 %r" % (what, mask))
    return mask


def _check_intensity(value):
    """校验强度：必须为有限非负实数。返回 float。"""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise IntensityError("强度必须是实数，得到 %r" % (type(value).__name__,))
    v = float(value)
    if math.isnan(v) or math.isinf(v):
        raise IntensityError("强度必须为有限值，得到 %r" % (value,))
    if v < 0.0:
        raise IntensityError("强度必须为非负，得到 %r" % (value,))
    return v


def _check_lights(lights):
    """校验光源列表非空，且每项为 (名称, 掩码, 强度) 三元组。"""
    if lights is None:
        raise ValueError("光源列表不能为 None")
    lights = list(lights)
    if not lights:
        raise ValueError("光源列表不能为空")
    for entry in lights:
        try:
            name, mask, intensity = entry
        except (TypeError, ValueError):
            raise ValueError("光源必须为 (名称, 掩码, 强度) 三元组，得到 %r" % (entry,))
        _check_mask(mask, "光源 %r 的掩码" % (name,))
        _check_intensity(intensity)
    return lights


class LightLink:
    """光照链接：以位掩码表示对象所属的光照组。"""

    __slots__ = ("_mask",)

    def __init__(self, mask):
        """构造。mask 必须为非负 int，否则抛 MaskError。"""
        self._mask = _check_mask(mask)

    @property
    def mask(self):
        """链接掩码。"""
        return self._mask

    @property
    def bit_width(self):
        """掩码位宽：mask.bit_length()，即解析式 floor(log2(mask)) + 1（mask 为 0 时为 0）。"""
        return self._mask.bit_length()

    def linked(self, m):
        """是否链接：掩码按位与非零，与逐位布尔求交一致。返回 bool。"""
        _check_mask(m)
        return bool(self._mask & m)

    def _contributing(self, lights):
        """分组过滤核心：同组（掩码相等）且掩码非 0 的光源索引。"""
        if self._mask == 0:
            return []
        return [i for i, (_, m, _) in enumerate(lights) if m == self._mask and m != 0]

    def filter(self, lights):
        """分组过滤：返回与链接同组且掩码非 0 的光源列表（保持原顺序）。"""
        lights = _check_lights(lights)
        return [lights[i] for i in self._contributing(lights)]

    def weights(self, lights):
        """每个光源的权重（与输入对齐）。

        同组多光源按强度成正比重归一，权重和为 1；
        不在组内或掩码为 0 的光源权重为 0.0。
        组内总强度为 0 时按均分处理（仍满足和为 1）。
        """
        lights = _check_lights(lights)
        idx = self._contributing(lights)
        result = [0.0] * len(lights)
        if not idx:
            return result
        intensities = [float(lights[i][2]) for i in idx]
        total = math.fsum(intensities)
        if total > 0.0:
            for i, w in zip(idx, intensities):
                result[i] = w / total
        else:
            share = 1.0 / len(idx)
            for i in idx:
                result[i] = share
        return result
