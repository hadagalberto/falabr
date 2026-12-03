"""Normalization time must grow linearly with the input (plan item P2-9).

``normalize(("x" * 50 + ".") * k)`` used to be quadratic: the e-mail matcher
retried the local part from every position of a long dotted run (k=2000 took
about 15 s).  A second quadratic came from handlers that sliced the whole
remaining text for every match.  A linear scan doubles its time when the
input doubles, so a 4x larger input must take well under 16x (quadratic) —
the bound used here is 6x, best of three runs to absorb scheduler noise.
"""

from __future__ import annotations

import sys
import time
from collections.abc import Callable

import pytest

from falabr import normalize

# Same convention as test_benchmark.py: a line tracer (coverage) slows pure
# Python code by about 5x, so absolute bounds are scaled when one is active.
_TRACER_SLOWDOWN = 5
_RUNS = 3


def _slowdown() -> int:
    traced = sys.gettrace() is not None or "coverage" in sys.modules
    return _TRACER_SLOWDOWN if traced else 1


def _best_time(function: Callable[[], object]) -> float:
    best = float("inf")
    for _ in range(_RUNS):
        start = time.perf_counter()
        function()
        best = min(best, time.perf_counter() - start)
    return best


def _dotted(k: int) -> str:
    return ("x" * 50 + ".") * k


def test_dotted_run_is_linear() -> None:
    large = _best_time(lambda: normalize(_dotted(2000)))
    small = _best_time(lambda: normalize(_dotted(500)))
    assert large < 1.0 * _slowdown(), f"k=2000 took {large:.2f} s"
    assert large / max(small, 1e-3) < 6, f"ratio {large / small:.1f} (k=2000 vs k=500)"


@pytest.mark.parametrize("unit", ["1/", "1 ", "x+", "R$ 1 "])
def test_many_entities_are_linear(unit: str) -> None:
    # An 8x larger input: linear time gives about 8x, quadratic about 64x.
    # The bound of 24 sits between the two (near their geometric mean), so
    # scheduler noise on a short run cannot fail it while a quadratic scan
    # still does.  A 4x step with a bound of 6 failed once on a macOS runner
    # under coverage (ratio 6.8 for a 0.04 s baseline).
    large = _best_time(lambda: normalize(unit * 16000))
    small = _best_time(lambda: normalize(unit * 2000))
    assert large / max(small, 1e-3) < 24, f"ratio {large / small:.1f} for {unit!r}"
