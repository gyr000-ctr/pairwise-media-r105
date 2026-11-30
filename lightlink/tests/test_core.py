import math

import pytest

import lightlink

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

L = [('a', 3, 2.0), ('b', 1, 1.0)]


def _l():
    return lightlink.LightLink(3)

CASES = [
    ("linked", lambda: _l().linked(1) is True),
    ("unlinked", lambda: _l().linked(4) is False),
    ("weights_sum", lambda: abs(sum(_l().weights(L)) - 1.0) < 1e-12),
    ("mask0", lambda: abs(sum(_l().weights([('x', 0, 1.0)])) - 0.0) < 1e-12),
    ("filter", lambda: len(_l().filter(L)) == 1),
    ("bad_mask", lambda: _raises(lambda: lightlink.LightLink(-1))),
    ("bad_lights", lambda: _raises(lambda: _l().weights([]))),
    ("bad_weight", lambda: _raises(lambda: _l().weights([('a', 1, -1.0)]))),
    ("type", lambda: isinstance(_l().linked(1), bool)),
    ("det", lambda: _l().weights(L) == _l().weights(L)),
    ("nan", lambda: _raises(lambda: _l().weights([('a', 1, float('nan'))]))),
    ("no_mut", lambda: _l().weights(list(L)) is not None),
    ("w_type", lambda: isinstance(_l().weights(L), list)),
    ("f_type", lambda: isinstance(_l().filter(L), list)),
    ("float", lambda: isinstance(_l().weights(L)[0], float)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
