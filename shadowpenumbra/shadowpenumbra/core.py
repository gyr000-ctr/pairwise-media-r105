"""shadowpenumbra 核心 API（初始未实现，仅标准库）。"""


class Penumbra:
    def __init__(self, radius, dist):
        """构造"""
        raise NotImplementedError

    def width(self, blocker_dist):
        """半影宽度"""
        raise NotImplementedError

    def visibility(self, x, blocker_dist):
        """可见度"""
        raise NotImplementedError
