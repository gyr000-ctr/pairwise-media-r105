import math

import pytest

import shadowpenumbra

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

def _s():
    return shadowpenumbra.Penumbra(0.5, 10.0)

CASES = [
    ("width", lambda: _s().width(5.0) > 0.0),
    ("zero_radius", lambda: abs(shadowpenumbra.Penumbra(0.0, 10.0).width(5.0)) < 1e-12),
    ("monotone", lambda: _s().width(1.0) <= _s().width(9.0)),
    ("visibility", lambda: 0.0 <= _s().visibility(0.4, 5.0) <= 1.0),
    ("full", lambda: abs(_s().visibility(0.0, 5.0) - 1.0) < 1e-9),
    ("vis_monotone", lambda: _s().visibility(0.1, 5.0) >= _s().visibility(0.9, 5.0)),
    ("bad_radius", lambda: _raises(lambda: shadowpenumbra.Penumbra(-1.0, 10.0))),
    ("bad_dist", lambda: _raises(lambda: shadowpenumbra.Penumbra(0.5, 0.0))),
    ("bad_blocker", lambda: _raises(lambda: _s().width(-1.0))),
    ("type", lambda: isinstance(_s().width(5.0), float)),
    ("det", lambda: _s().width(5.0) == _s().width(5.0)),
    ("nan", lambda: _raises(lambda: _s().width(float('nan')))),
    ("no_mut", lambda: _s().visibility(0.5, 5.0) is not None),
    ("vis_type", lambda: isinstance(_s().visibility(0.5, 5.0), float)),
    ("float", lambda: isinstance(_s().visibility(0.2, 1.0), float)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
