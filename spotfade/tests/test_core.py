import math

import pytest

import spotfade

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

def _s():
    return spotfade.SpotFade(0.9, 0.7, 10.0)

CASES = [
    ("inner", lambda: abs(_s().cone(1.0) - 1.0) < 1e-9),
    ("outer", lambda: abs(_s().cone(0.5)) < 1e-12),
    ("range", lambda: 0.0 <= _s().cone(0.8) <= 1.0),
    ("atten", lambda: _s().attenuate(0.8, 1.0) >= _s().attenuate(0.8, 9.0)),
    ("smooth", lambda: abs(_s().cone(0.80001) - _s().cone(0.8)) < 0.01),
    ("bad_outer", lambda: _raises(lambda: spotfade.SpotFade(0.5, 0.9, 10.0))),
    ("bad_range", lambda: _raises(lambda: spotfade.SpotFade(0.9, 0.7, 0.0))),
    ("bad_cos", lambda: _raises(lambda: _s().cone(2.0))),
    ("type", lambda: isinstance(_s().cone(0.8), float)),
    ("det", lambda: _s().cone(0.8) == _s().cone(0.8)),
    ("nan", lambda: _raises(lambda: _s().cone(float('nan')))),
    ("no_mut", lambda: _s().attenuate(0.8, 1.0) is not None),
    ("att_type", lambda: isinstance(_s().attenuate(0.8, 1.0), float)),
    ("zero_dist", lambda: isinstance(_s().attenuate(0.8, 0.0), float)),
    ("float", lambda: isinstance(_s().attenuate(0.85, 2.0), float)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
