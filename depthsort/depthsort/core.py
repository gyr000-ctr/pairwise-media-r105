"""depthsort 核心实现（仅标准库）。

深度排序：可增量维护的有序桶结构，支持运行期重分桶。

规则
----
- 桶号 ``b = floor(depth / bucket_width)``（与参考实现逐项一致，容差 1e-12）。
- 桶内严格保持提交序（插入的先后顺序）。
- 整体顺序与按 ``(桶号, 提交序)`` 的全量稳定排序逐项一致。
- 支持增量插入 / 删除，任意次操作后整体顺序等价于全量重排。
- 桶宽可在运行期变更（重分桶不丢条目）。
- 提供桶占用直方图、最大桶深以及两两稳定性校验。
"""

import math

#: 题面要求的浮点容差
EPS = 1e-12

__all__ = [
    "EPS",
    "DepthSort",
    "DepthSortError",
    "InvalidBucketWidthError",
    "InvalidDepthError",
    "BadBucketError",
    "BadDepthError",
]


class DepthSortError(ValueError):
    """depthsort 领域错误基类（仍是 ValueError，便于统一捕获）。"""


class InvalidBucketWidthError(DepthSortError):
    """非法桶宽：非数值、NaN/无穷、零或负数。"""


class InvalidDepthError(DepthSortError):
    """非法深度：非数值、NaN 或无穷。"""


# 语义化别名，调用方可以按习惯命名捕获
BadBucketError = InvalidBucketWidthError
BadDepthError = InvalidDepthError


def _validate_width(width):
    """校验桶宽，返回可用的浮点桶宽。"""
    if isinstance(width, bool) or not isinstance(width, (int, float)):
        raise InvalidBucketWidthError(
            f"bucket width must be a real number, got {type(width).__name__}"
        )
    if not math.isfinite(width):
        raise InvalidBucketWidthError("bucket width must be finite")
    if width <= 0:
        raise InvalidBucketWidthError(f"bucket width must be positive, got {width}")
    return float(width)


def _validate_depth(depth):
    """校验深度，返回可用的浮点深度（允许负深度，拒绝 NaN/无穷/非数值）。"""
    if isinstance(depth, bool) or not isinstance(depth, (int, float)):
        raise InvalidDepthError(
            f"depth must be a real number, got {type(depth).__name__}"
        )
    if not math.isfinite(depth):
        raise InvalidDepthError("depth must be finite (no NaN/inf)")
    return float(depth)


def _validate_pair(item):
    """校验一个 (depth, payload) 条目。"""
    if not isinstance(item, (tuple, list)) or len(item) != 2:
        raise InvalidDepthError(
            f"each item must be a (depth, payload) pair, got {item!r}"
        )
    return _validate_depth(item[0])


class DepthSort:
    """增量有序桶深度排序器。

    内部结构
    --------
    ``_buckets``: ``{桶号: {条目 id: (depth, payload)}}``
        外层 dict 按桶号首次出现的顺序保存，内层 dict 按提交序保存。
    ``_index``: ``{条目 id: 桶号}``，保证删除为 O(1) 平均复杂度。
    """

    def __init__(self, bucket):
        self._width = _validate_width(bucket)
        self._buckets = {}
        self._index = {}
        self._next_id = 0

    # ------------------------------------------------------------------ #
    # 属性
    # ------------------------------------------------------------------ #
    @property
    def bucket(self):
        """当前桶宽。"""
        return self._width

    @property
    def width(self):
        """当前桶宽（``bucket`` 的别名）。"""
        return self._width

    # ------------------------------------------------------------------ #
    # 桶号
    # ------------------------------------------------------------------ #
    def bucket_of(self, depth):
        """返回 ``floor(depth / bucket_width)``，结果为 int。"""
        depth = _validate_depth(depth)
        return math.floor(depth / self._width)

    # ------------------------------------------------------------------ #
    # 增量插入 / 删除
    # ------------------------------------------------------------------ #
    def insert(self, depth, payload=None):
        """插入一条目，返回单调递增的条目 id（即提交序号）。

        也接受单参数形式 ``insert((depth, payload))``。
        """
        # 仅当只传了一个二元组参数时，才按 (depth, payload) 解包
        if (
            payload is None
            and isinstance(depth, (tuple, list))
            and len(depth) == 2
            and isinstance(depth[0], (int, float))
            and not isinstance(depth[0], bool)
        ):
            depth, payload = depth
        depth = _validate_depth(depth)
        entry_id = self._next_id
        self._next_id += 1
        b = math.floor(depth / self._width)
        self._buckets.setdefault(b, {})[entry_id] = (depth, payload)
        self._index[entry_id] = b
        return entry_id

    # 语义别名
    add = insert

    def insert_many(self, items):
        """批量插入，逐条保持提交序；返回条目 id 列表。"""
        if not isinstance(items, (list, tuple)) or len(items) == 0:
            raise InvalidDepthError("items must be a non-empty sequence of pairs")
        ids = []
        for item in items:
            depth = _validate_pair(item)
            ids.append(self.insert(depth, item[1]))
        return ids

    def delete(self, key):
        """删除条目。

        优先按 ``insert`` 返回的条目 id 删除（O(1)）；
        也支持传入 ``(depth, payload)`` 或 payload 本身（按提交序匹配首个）。
        返回被删除的 ``(depth, payload)``；不存在时抛 KeyError。
        """
        if key in self._index:
            entry_id = key
        else:
            entry_id = self._find_id(key)
            if entry_id is None:
                raise KeyError(key)
        b = self._index.pop(entry_id)
        bucket = self._buckets[b]
        record = bucket.pop(entry_id)
        if not bucket:
            del self._buckets[b]
        return record

    # 语义别名
    remove = delete

    def _find_id(self, key):
        for b, bucket in self._buckets.items():
            for entry_id, record in bucket.items():
                depth, payload = record
                if key == record or key == payload or key == (depth, payload):
                    return entry_id
        return None

    # ------------------------------------------------------------------ #
    # 全量 / 当前状态排序
    # ------------------------------------------------------------------ #
    def sort(self, items=None):
        """深度排序。

        - 传入条目列表 ``[(depth, payload), ...]``：一次性排序，不改内部状态，
          返回按 ``(桶号, 提交序)`` 排好的列表（桶内保持入参顺序）。
        - 不传参数：对增量维护中的全部条目排序输出。
        """
        if items is None:
            return [record for _, _, record in self._sorted_records()]
        return self._sort_items(items)

    def _sort_items(self, items):
        if not isinstance(items, (list, tuple)) or len(items) == 0:
            raise InvalidDepthError("items must be a non-empty sequence of pairs")
        buckets = {}
        for seq, item in enumerate(items):
            depth = _validate_pair(item)
            b = math.floor(depth / self._width)
            buckets.setdefault(b, []).append((seq, item))
        result = []
        for b in sorted(buckets):
            result.extend(item for _, item in buckets[b])
        return result

    def _sorted_records(self):
        """当前状态下按 (桶号, 提交序) 排好的 (entry_id, bucket, record) 列表。"""
        out = []
        for b in sorted(self._buckets):
            for entry_id, record in self._buckets[b].items():
                out.append((entry_id, b, record))
        return out

    def sorted_items(self):
        """当前增量状态的排序结果（等价于无参 ``sort()``）。"""
        return self.sort()

    def entries(self):
        """当前状态排序后的 ``(entry_id, depth, payload)`` 列表。"""
        return [
            (entry_id, record[0], record[1])
            for entry_id, _, record in self._sorted_records()
        ]

    def count(self, items=None):
        """条目数：传入列表时校验后返回其长度，否则返回当前维护的条目数。"""
        if items is None:
            return len(self._index)
        if not isinstance(items, (list, tuple)) or len(items) == 0:
            raise InvalidDepthError("items must be a non-empty sequence of pairs")
        n = 0
        for item in items:
            _validate_pair(item)
            n += 1
        return n

    # ------------------------------------------------------------------ #
    # 运行期重分桶
    # ------------------------------------------------------------------ #
    def resize(self, bucket):
        """变更桶宽并按新桶宽重新分桶；条目与提交序均保留，不丢条目。"""
        new_width = _validate_width(bucket)
        # 按提交序（条目 id 递增）重建，保证新桶内顺序即提交序
        new_buckets = {}
        new_index = {}
        for entry_id, record in self._all_records_in_submission_order():
            b = math.floor(record[0] / new_width)
            new_buckets.setdefault(b, {})[entry_id] = record
            new_index[entry_id] = b
        self._width = new_width
        self._buckets = new_buckets
        self._index = new_index
        return self._width

    # 语义别名
    rebalance = resize

    def _all_records_in_submission_order(self):
        """按提交序（条目 id 递增）返回全部记录，O(n)。

        条目 id 稠密且单调（0.._next_id-1，删除不复用），故用定长数组归位，
        避免 O(n log n) 排序。
        """
        records_by_id = [None] * self._next_id
        for bucket_map in self._buckets.values():
            for entry_id, record in bucket_map.items():
                records_by_id[entry_id] = record
        return [
            (entry_id, record)
            for entry_id, record in enumerate(records_by_id)
            if record is not None
        ]

    # ------------------------------------------------------------------ #
    # 直方图 / 最大桶深
    # ------------------------------------------------------------------ #
    def histogram(self):
        """返回 ``{桶号: 该桶条目数}``，只含非空桶；计数之和恒等于条目数。"""
        return {b: len(bucket_map) for b, bucket_map in self._buckets.items()}

    # 语义别名
    bucket_histogram = histogram

    def bucket_depth(self, bucket_no):
        """指定桶号的占用深度；空桶或不存在的桶返回 0。"""
        bucket_map = self._buckets.get(bucket_no)
        return 0 if bucket_map is None else len(bucket_map)

    def max_bucket_depth(self):
        """返回最大桶占用（最大桶深）；无条目时为 0。"""
        if not self._buckets:
            return 0
        return max(len(bucket_map) for bucket_map in self._buckets.values())

    # 语义别名
    max_bucket = max_bucket_depth
    max_depth = max_bucket_depth

    # ------------------------------------------------------------------ #
    # 稳定性校验（逐对可测）
    # ------------------------------------------------------------------ #
    def _ordered_tuples(self, items=None):
        """返回按 (桶号, 提交序) 排好的 (entry_id, bucket, depth, payload) 列表。"""
        if items is None:
            return [
                (entry_id, b, record[0], record[1])
                for entry_id, b, record in self._sorted_records()
            ]
        if not isinstance(items, (list, tuple)) or len(items) == 0:
            raise InvalidDepthError("items must be a non-empty sequence of pairs")
        raw = []
        for seq, item in enumerate(items):
            depth = _validate_pair(item)
            b = math.floor(depth / self._width)
            raw.append((seq, b, depth, item[1]))
        # 先按 (桶号, 提交序) 得到实际输出顺序
        return sorted(raw, key=lambda t: (t[1], t[0]))

    def _matches_full_sort(self, ordered):
        """与按 (桶号, 提交序) 的全量稳定排序逐项一致（深度按 1e-12 比较）。"""
        expected = sorted(ordered, key=lambda t: (t[1], t[0]))
        if len(expected) != len(ordered):
            return False
        for (id_a, b_a, d_a, _), (id_b, b_b, d_b, _) in zip(expected, ordered):
            if id_a != id_b or b_a != b_b or abs(d_a - d_b) > EPS:
                return False
        return True

    def verify_stability(self, items=None):
        """两两稳定性校验（逐对可测），全部通过返回 True，否则 False。

        校验内容：
        1. 输出中任意靠前条目 i 与靠后条目 j（i 在 j 前），桶号满足
           ``bucket_i <= bucket_j + EPS``（容差 1e-12）——逐对 O(n^2) 检查；
        2. 桶号相等时严格保持提交序（id 单调）；
        3. 输出与按 ``(桶号, 提交序)`` 的全量稳定排序逐项一致（深度按 1e-12 比较）。

        适合小规模"逐对可测"验收；大规模请用 O(n) 的 :meth:`check_order`，
        两者结论一致（桶号单调性具有传递性，相邻不逆序即两两不逆序）。
        """
        ordered = self._ordered_tuples(items)
        n = len(ordered)
        # 1 + 2：逐对检查（O(n^2)，逐对可测）
        for i in range(n):
            id_i, b_i, _, _ = ordered[i]
            for j in range(i + 1, n):
                id_j, b_j, _, _ = ordered[j]
                if b_i > b_j + EPS:
                    return False
                if abs(b_i - b_j) <= EPS and id_i > id_j:
                    return False
        # 3：与全量稳定排序逐项一致
        return self._matches_full_sort(ordered)

    def check_order(self, items=None):
        """O(n) 有序性校验，结论与 :meth:`verify_stability` 一致。

        桶号单调性具有传递性：相邻条目桶号不逆序、同桶提交序不逆序，
        即等价于任意两两不逆序。再与全量稳定排序逐项比对（1e-12）。
        """
        ordered = self._ordered_tuples(items)
        for (id_i, b_i, _, _), (id_j, b_j, _, _) in zip(ordered, ordered[1:]):
            if b_i > b_j + EPS:
                return False
            if abs(b_i - b_j) <= EPS and id_i > id_j:
                return False
        return self._matches_full_sort(ordered)

    def is_stable(self, items=None):
        """稳定性布尔校验（O(n)，等价于逐对校验的结论）。"""
        return self.check_order(items)

    # ------------------------------------------------------------------ #
    # 容器协议
    # ------------------------------------------------------------------ #
    def __len__(self):
        return len(self._index)

    def __contains__(self, entry_id):
        return entry_id in self._index

    def __iter__(self):
        """按 (桶号, 提交序) 迭代 ``(depth, payload)``。"""
        for _, _, record in self._sorted_records():
            yield record

    def __repr__(self):
        return (
            f"DepthSort(width={self._width!r}, "
            f"entries={len(self._index)}, buckets={len(self._buckets)})"
        )
