"""lightlink 核心 API（初始未实现，仅标准库）。"""


class LightLink:
    def __init__(self, mask):
        """构造"""
        raise NotImplementedError

    def linked(self, m):
        """是否链接"""
        raise NotImplementedError

    def weights(self, lights):
        """权重"""
        raise NotImplementedError
