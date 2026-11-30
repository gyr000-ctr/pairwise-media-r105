import math

import pytest

import cubefog

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

def _c():
    return cubefog.CubeFog(64)

CASES = [
    ("trans", lambda: 0.0 < _c().transmittance(1.0, (0.0, 0.5, 0.5), (1.0, 0.5, 0.5)) < 1.0),
    ("outside", lambda: abs(_c().transmittance(1.0, (-1.0, 0.5, 0.5), (-2.0, 0.5, 0.5)) - 1.0) < 1e-12),
    ("zero_density", lambda: abs(_c().transmittance(0.0, (0.0, 0.5, 0.5), (1.0, 0.5, 0.5)) - 1.0) < 1e-12),
    ("march", lambda: 0.0 <= _c().march((0.0, 0.5, 0.5), (1.0, 0.5, 0.5)) <= 1.0),
    ("converge", lambda: abs(cubefog.CubeFog(64).march((0.0, 0.0, 0.0), (1.0, 1.0, 1.0)) - cubefog.CubeFog(256).march((0.0, 0.0, 0.0), (1.0, 1.0, 1.0))) < 0.01),
    ("bad_steps", lambda: _raises(lambda: cubefog.CubeFog(0))),
    ("bad_density", lambda: _raises(lambda: _c().transmittance(-1.0, (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)))),
    ("bad_point", lambda: _raises(lambda: _c().march((0.0, 0.0), (1.0, 1.0, 1.0)))),
    ("type", lambda: isinstance(_c().march((0.0, 0.0, 0.0), (1.0, 1.0, 1.0)), float)),
    ("det", lambda: _c().march((0.0, 0.0, 0.0), (1.0, 1.0, 1.0)) == _c().march((0.0, 0.0, 0.0), (1.0, 1.0, 1.0))),
    ("nan", lambda: _raises(lambda: _c().march((float('nan'), 0.0, 0.0), (1.0, 1.0, 1.0)))),
    ("no_mut", lambda: _c().march((0.0, 0.0, 0.0), (1.0, 1.0, 1.0)) is not None),
    ("t_type", lambda: isinstance(_c().transmittance(1.0, (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)), float)),
    ("steps", lambda: _c().steps() == 64),
    ("float", lambda: isinstance(_c().steps(), int)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
