"""spotfade 核心 API（初始未实现，仅标准库）。"""


class SpotFade:
    def __init__(self, inner, outer, range_m):
        """构造"""
        raise NotImplementedError

    def cone(self, cosang):
        """锥衰减"""
        raise NotImplementedError

    def attenuate(self, cosang, dist):
        """总衰减"""
        raise NotImplementedError
