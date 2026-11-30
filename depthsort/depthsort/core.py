"""depthsort 核心 API（初始未实现，仅标准库）。"""


class DepthSort:
    def __init__(self, bucket):
        """构造"""
        raise NotImplementedError

    def sort(self, items):
        """排序"""
        raise NotImplementedError

    def bucket_of(self, depth):
        """桶号"""
        raise NotImplementedError
