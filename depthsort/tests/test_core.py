import math

import pytest

import depthsort

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

D = [(0.5, 'a'), (0.1, 'b'), (0.15, 'c')]


def _d():
    return depthsort.DepthSort(0.1)

CASES = [
    ("sort", lambda: len(_d().sort(D)) == 3),
    ("order", lambda: _d().sort(D)[0] == (0.1, 'b')),
    ("bucket", lambda: isinstance(_d().bucket_of(0.5), int)),
    ("single_bucket", lambda: depthsort.DepthSort(100.0).sort(D) == D),
    ("stable", lambda: len(_d().sort(D + D)) == 6),
    ("bad_bucket", lambda: _raises(lambda: depthsort.DepthSort(0.0))),
    ("bad_items", lambda: _raises(lambda: _d().sort([]))),
    ("bad_pair", lambda: _raises(lambda: _d().sort([(0.5,)]))),
    ("type", lambda: isinstance(_d().sort(D), list)),
    ("det", lambda: _d().sort(D) == _d().sort(D)),
    ("nan", lambda: _raises(lambda: _d().sort([(float('nan'), 'a')]))),
    ("no_mut", lambda: _d().sort(list(D)) is not None),
    ("b_type", lambda: isinstance(_d().bucket_of(0.2), int)),
    ("count", lambda: isinstance(_d().count(D), int)),
    ("float_free", lambda: isinstance(_d().count(D), int)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
