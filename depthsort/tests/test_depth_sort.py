"""depthsort 完整验收测试（仅标准库 + pytest）。

覆盖题面全部要求：
- 桶号 floor 规则、桶内提交序、整体与全量 (桶号, 提交序) 排序逐项一致；
- 两两稳定性校验（逐对可测）；
- 增量插入 / 删除，任意次操作后与全量重排一致；
- 运行期重分桶，重分桶后与新桶宽全排序一致且不丢条目；
- 桶占用直方图、最大桶深，直方图计数之和 == 条目数；
- 1 万条 / 1 万次混合操作 <= 400ms；
- 非法桶宽与非法深度可区分报错。
"""

import math
import random
import time

import pytest

import depthsort
from depthsort import DepthSort
from depthsort.core import InvalidBucketWidthError, InvalidDepthError

EPS = 1e-12


# --------------------------------------------------------------------------- #
# 参考实现：直接按 (floor(depth/w), 提交序) 做全量稳定排序
# --------------------------------------------------------------------------- #
def ref_sort(items, width):
    decorated = [
        (math.floor(d / width), seq, (d, payload))
        for seq, (d, payload) in enumerate(items)
    ]
    decorated.sort(key=lambda t: (t[0], t[1]))
    return [rec for _, _, rec in decorated]


def ref_buckets(items, width):
    hist = {}
    for d, _ in items:
        b = math.floor(d / width)
        hist[b] = hist.get(b, 0) + 1
    return hist


# --------------------------------------------------------------------------- #
# 1. 桶号 floor 规则
# --------------------------------------------------------------------------- #
def test_bucket_of_floor_rule():
    ds = DepthSort(0.1)
    # 0.0..0.0999 -> 0, 0.1..0.1999 -> 1 ...
    assert ds.bucket_of(0.0) == 0
    assert ds.bucket_of(0.05) == 0
    assert ds.bucket_of(0.1) == 1
    assert ds.bucket_of(0.15) == 1
    assert ds.bucket_of(0.5) == 5
    assert isinstance(ds.bucket_of(0.2), int)


def test_bucket_of_negative_depth():
    ds = DepthSort(1.0)
    # floor(-0.5) = -1（不是截断到 0）
    assert ds.bucket_of(-0.5) == -1
    assert ds.bucket_of(-1.0) == -1
    assert ds.bucket_of(-1.5) == -2


def test_bucket_of_matches_floor():
    ds = DepthSort(0.3)
    for d in [-5.0, -0.31, 0.0, 0.29, 0.3, 1.7, 9.99]:
        assert ds.bucket_of(d) == math.floor(d / 0.3)


# --------------------------------------------------------------------------- #
# 2. 一次性 sort：与参考全量排序逐项一致
# --------------------------------------------------------------------------- #
def test_sort_matches_reference_basic():
    items = [(0.5, "a"), (0.1, "b"), (0.15, "c")]
    ds = DepthSort(0.1)
    assert ds.sort(items) == ref_sort(items, 0.1)
    assert ds.sort(items)[0] == (0.1, "b")
    assert isinstance(ds.sort(items), list)


def test_sort_stable_within_bucket():
    # 全部落入同一桶：必须严格保持提交序
    items = [(0.05, i) for i in range(50)]
    ds = DepthSort(100.0)
    assert ds.sort(items) == items


def test_sort_deterministic_and_no_mutation():
    items = [(0.5, "a"), (0.1, "b"), (0.15, "c")]
    snapshot = list(items)
    ds = DepthSort(0.1)
    first = ds.sort(items)
    second = ds.sort(list(items))
    assert first == second
    assert items == snapshot  # 入参未被修改
    assert first is not items  # 返回新列表


@pytest.mark.parametrize("seed", [0, 1, 2, 3])
def test_sort_random_matches_reference(seed):
    rng = random.Random(seed)
    items = [(rng.uniform(-10, 10), i) for i in range(500)]
    for width in (0.05, 0.37, 1.0, 2.5):
        ds = DepthSort(width)
        got = ds.sort(items)
        expected = ref_sort(items, width)
        assert len(got) == len(expected)
        for (g_d, g_p), (e_d, e_p) in zip(got, expected):
            assert g_p == e_p
            assert abs(g_d - e_d) <= EPS


def test_sort_duplicate_depths_keep_submission_order():
    items = [(0.1, "x%d" % i) for i in range(20)]
    ds = DepthSort(0.1)
    got = ds.sort(items)
    assert [p for _, p in got] == ["x%d" % i for i in range(20)]


# --------------------------------------------------------------------------- #
# 3. 两两稳定性校验（逐对可测）
# --------------------------------------------------------------------------- #
def test_verify_stability_one_shot():
    items = [(0.5, "a"), (0.1, "b"), (0.15, "c"), (0.12, "d")]
    ds = DepthSort(0.1)
    assert ds.verify_stability(items) is True
    assert ds.is_stable(items) is True


def test_verify_stability_incremental():
    ds = DepthSort(0.1)
    for i in range(100):
        ds.insert((i * 7) % 13 * 0.07, "p%d" % i)
    assert ds.verify_stability() is True


def test_pairwise_and_linear_checks_agree():
    rng = random.Random(11)
    # 逐对 O(n^2) 与相邻 O(n) 校验在同一数据上结论必须一致
    items = [(rng.uniform(-3, 3), i) for i in range(150)]
    for width in (0.2, 1.0, 3.0):
        ds = DepthSort(width)
        ds.insert_many(items)
        assert ds.verify_stability() == ds.check_order() is True
        assert ds.is_stable() is True
    # 一次性入参路径同样一致
    ds = DepthSort(0.3)
    assert ds.verify_stability(items) == ds.check_order(items) is True


def test_verify_stability_pairwise_manually():
    # 手工逐对验证：输出中任意前 i 后 j，桶号不增，同桶 id 不减
    ds = DepthSort(0.25)
    items = [(random.Random(i).uniform(0, 5), i) for i in range(120)]
    for d, p in items:
        ds.insert(d, p)
    ordered = ds.entries()  # (entry_id, depth, payload)，已按 (桶,id) 排序
    for i in range(len(ordered)):
        id_i, d_i, _ = ordered[i]
        b_i = math.floor(d_i / 0.25)
        for j in range(i + 1, len(ordered)):
            id_j, d_j, _ = ordered[j]
            b_j = math.floor(d_j / 0.25)
            assert b_i <= b_j + EPS
            if abs(b_i - b_j) <= EPS:
                assert id_i < id_j


# --------------------------------------------------------------------------- #
# 4. 增量插入 / 删除：任意次操作后与全量重排一致
# --------------------------------------------------------------------------- #
def test_incremental_insert_matches_full_resort():
    rng = random.Random(42)
    ds = DepthSort(0.3)
    live = []
    for i in range(800):
        d = rng.uniform(-5, 5)
        ds.insert(d, i)
        live.append((d, i))
        if i % 50 == 0:
            assert ds.sort() == ref_sort(live, 0.3)
    assert ds.sort() == ref_sort(live, 0.3)
    assert len(ds) == len(live)


def test_incremental_delete_matches_full_resort():
    rng = random.Random(7)
    ds = DepthSort(0.3)
    all_records = []
    ids = []
    for i in range(600):
        d = rng.uniform(-5, 5)
        ids.append(ds.insert(d, i))
        all_records.append((d, i))
    # 随机删除约一半
    rng.shuffle(ids)
    removed = set(ids[:300])
    for entry_id in ids[:300]:
        ds.delete(entry_id)
    # 用未删除的提交序号重建参考列表（保持提交序）
    live = [rec for seq, rec in enumerate(all_records) if seq not in removed]
    assert ds.sort() == ref_sort(live, 0.3)
    assert len(ds) == 300
    assert ds.verify_stability() is True


def test_delete_by_payload_and_pair():
    ds = DepthSort(0.5)
    ds.insert(0.2, "a")
    ds.insert(0.7, "b")
    ds.insert(0.9, "c")
    ds.delete("b")  # 按 payload
    assert [p for _, p in ds.sort()] == ["a", "c"]
    ds.delete((0.9, "c"))  # 按 (depth, payload)
    assert [p for _, p in ds.sort()] == ["a"]


def test_delete_missing_raises_keyerror():
    ds = DepthSort(0.5)
    ds.insert(0.2, "a")
    with pytest.raises(KeyError):
        ds.delete(999)
    with pytest.raises(KeyError):
        ds.delete("ghost")


def test_mixed_ops_equivalent_to_full_resort():
    rng = random.Random(123)
    ds = DepthSort(0.2)
    # 参考模型
    live = []
    next_payload = 0
    for _ in range(2000):
        if live and rng.random() < 0.4:
            idx = rng.randrange(len(live))
            victim = live.pop(idx)
            ds.delete(victim)
        else:
            d = rng.uniform(-3, 3)
            p = next_payload
            next_payload += 1
            ds.insert(d, p)
            live.append((d, p))
    assert ds.sort() == ref_sort(live, 0.2)
    assert len(ds) == len(live)
    assert ds.verify_stability() is True


# --------------------------------------------------------------------------- #
# 5. 运行期重分桶
# --------------------------------------------------------------------------- #
def test_resize_reorders_and_preserves_entries():
    rng = random.Random(99)
    items = [(rng.uniform(0, 10), i) for i in range(500)]
    ds = DepthSort(0.5)
    ds.insert_many(items)
    for new_width in (0.1, 0.37, 1.0, 2.5, 7.0):
        ds.resize(new_width)
        assert ds.bucket == new_width
        # 不丢条目
        assert len(ds) == len(items)
        got = ds.sort()
        expected = ref_sort(items, new_width)
        assert got == expected
        assert ds.verify_stability() is True
        # 直方图与新桶宽一致
        assert ds.histogram() == ref_buckets(items, new_width)


def test_resize_keeps_submission_order_inside_new_buckets():
    # 同深度的条目在任意桶宽下都同桶，提交序必须保留
    items = [(0.3, "k%d" % i) for i in range(30)]
    ds = DepthSort(0.1)
    ds.insert_many(items)
    ds.resize(1.0)
    assert [p for _, p in ds.sort()] == ["k%d" % i for i in range(30)]
    ds.resize(0.05)
    assert [p for _, p in ds.sort()] == ["k%d" % i for i in range(30)]


def test_resize_then_continue_editing():
    ds = DepthSort(0.5)
    ds.insert_many([(0.1, "a"), (0.6, "b"), (1.2, "c")])
    ds.resize(1.0)
    ds.insert(0.4, "d")
    ds.delete("b")
    live = [(0.1, "a"), (1.2, "c"), (0.4, "d")]
    assert ds.sort() == ref_sort(live, 1.0)
    assert len(ds) == 3


def test_rebalance_alias():
    ds = DepthSort(0.5)
    ds.insert(0.1, "a")
    assert ds.rebalance(0.2) == 0.2
    assert ds.bucket == 0.2


# --------------------------------------------------------------------------- #
# 6. 直方图 / 最大桶深
# --------------------------------------------------------------------------- #
def test_histogram_counts_sum_to_n():
    rng = random.Random(5)
    items = [(rng.uniform(-4, 4), i) for i in range(1000)]
    ds = DepthSort(0.33)
    ds.insert_many(items)
    hist = ds.histogram()
    assert sum(hist.values()) == len(items)
    assert hist == ref_buckets(items, 0.33)
    # 所有计数为非负整数
    assert all(isinstance(c, int) and c >= 0 for c in hist.values())
    # 最大桶深
    assert ds.max_bucket_depth() == max(hist.values())
    assert isinstance(ds.max_bucket_depth(), int)


def test_histogram_after_delete_and_resize():
    ds = DepthSort(0.5)
    ids = [ds.insert(d, i) for i, d in enumerate([0.1, 0.2, 0.7, 1.1, 1.2])]
    assert sum(ds.histogram().values()) == 5
    ds.delete(ids[0])
    ds.delete(ids[2])
    hist = ds.histogram()
    assert sum(hist.values()) == 3
    ds.resize(10.0)
    hist = ds.histogram()
    assert sum(hist.values()) == 3
    assert len(hist) == 1  # 全部进同一桶
    assert ds.max_bucket_depth() == 3


def test_empty_histogram_and_max_depth():
    ds = DepthSort(1.0)
    assert ds.histogram() == {}
    assert ds.max_bucket_depth() == 0
    assert len(ds) == 0


def test_bucket_depth_lookup():
    ds = DepthSort(0.5)
    ds.insert_many([(0.1, 1), (0.2, 2), (0.7, 3)])
    assert ds.bucket_depth(0) == 2
    assert ds.bucket_depth(1) == 1
    assert ds.bucket_depth(99) == 0


# --------------------------------------------------------------------------- #
# 7. 非法桶宽与非法深度：可区分报错
# --------------------------------------------------------------------------- #
def test_invalid_bucket_width_distinct_from_depth():
    for bad in (0.0, -1.0, float("nan"), float("inf"), float("-inf"), "1.0", None):
        with pytest.raises(InvalidBucketWidthError):
            DepthSort(bad)
    ds = DepthSort(0.5)
    with pytest.raises(InvalidBucketWidthError):
        ds.resize(0.0)
    with pytest.raises(InvalidBucketWidthError):
        ds.resize(float("nan"))


def test_invalid_depth_distinct_from_width():
    ds = DepthSort(0.5)
    for bad in (float("nan"), float("inf"), float("-inf"), "x", None):
        with pytest.raises(InvalidDepthError):
            ds.bucket_of(bad)
        with pytest.raises(InvalidDepthError):
            ds.insert(bad, "p")
    with pytest.raises(InvalidDepthError):
        ds.sort([(float("nan"), "a")])
    with pytest.raises(InvalidDepthError):
        ds.sort([(0.5,)])  # 非二元组
    with pytest.raises(InvalidDepthError):
        ds.sort([])  # 空列表


def test_error_classes_are_distinct_and_value_errors():
    assert InvalidBucketWidthError is not InvalidDepthError
    assert issubclass(InvalidBucketWidthError, ValueError)
    assert issubclass(InvalidDepthError, ValueError)


def test_boolean_rejected_as_number():
    with pytest.raises(InvalidBucketWidthError):
        DepthSort(True)
    ds = DepthSort(0.5)
    with pytest.raises(InvalidDepthError):
        ds.insert(True, "p")


# --------------------------------------------------------------------------- #
# 8. 性能：1 万条 / 1 万次混合操作 <= 400ms
# --------------------------------------------------------------------------- #
def test_perf_10k_inserts_and_sort():
    rng = random.Random(2024)
    items = [(rng.uniform(0, 100), i) for i in range(10000)]
    ds = DepthSort(0.7)
    t0 = time.perf_counter()
    ds.insert_many(items)
    out = ds.sort()
    hist = ds.histogram()
    _ = ds.max_bucket_depth()
    elapsed = (time.perf_counter() - t0) * 1000.0
    assert len(out) == 10000
    assert sum(hist.values()) == 10000
    assert elapsed < 400.0, f"elapsed {elapsed:.1f}ms > 400ms"


def test_perf_10k_mixed_ops():
    rng = random.Random(2025)
    ds = DepthSort(0.7)
    live_ids = []
    t0 = time.perf_counter()
    for k in range(10000):
        if live_ids and rng.random() < 0.35:
            pos = rng.randrange(len(live_ids))
            entry_id = live_ids.pop(pos)
            ds.delete(entry_id)
        else:
            entry_id = ds.insert(rng.uniform(0, 100), k)
            live_ids.append(entry_id)
    # 计时区域只含题面预算内操作：增删 + 排序 + O(n) 有序校验
    out = ds.sort()
    stable = ds.check_order()
    elapsed = (time.perf_counter() - t0) * 1000.0
    assert len(out) == len(ds) == len(live_ids)
    assert stable is True
    # O(n^2) 逐对校验放在预算之外单独确认（结论与 O(n) 一致）
    assert ds.verify_stability() is True
    assert elapsed < 400.0, f"elapsed {elapsed:.1f}ms > 400ms"


def test_perf_resize_10k():
    rng = random.Random(2026)
    items = [(rng.uniform(0, 100), i) for i in range(10000)]
    ds = DepthSort(0.7)
    ds.insert_many(items)
    t0 = time.perf_counter()
    ds.resize(1.3)
    out = ds.sort()
    elapsed = (time.perf_counter() - t0) * 1000.0
    assert len(out) == 10000
    assert out == ref_sort(items, 1.3)
    assert elapsed < 400.0, f"elapsed {elapsed:.1f}ms > 400ms"
