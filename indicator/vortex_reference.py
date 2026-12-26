"""Reference sums for VortexIndicatorTests, over Series.Bars from the test project.

Usage: python3 vortex_reference.py path/to/tests/Bytex.Indicators.Tests/Support/Series.cs

Prices have two decimals, so everything is computed in int64 cents and the sums are exact.
Prints (sum +VM, sum -VM, sum TR) for each bar from index `period` on.
"""
import re
import sys

import numpy as np

text = open(sys.argv[1], encoding="utf-8").read().split("Ohlcv[] Bars =", 1)[1].split("];", 1)[0]
rows = re.findall(r"new\(([^)]*)\)", text)
cents = np.array([[int(f.strip().rstrip("m").replace(".", "")) for f in r.split(",")[1:4]] for r in rows], dtype=np.int64)
assert all(re.fullmatch(r"\d+\.\d\dm", f.strip()) for r in rows for f in r.split(",")[1:4])
high, low, close = cents.T

plus = np.abs(high[1:] - low[:-1])
minus = np.abs(low[1:] - high[:-1])
true_range = np.maximum(high[1:], close[:-1]) - np.minimum(low[1:], close[:-1])

print(f"// numpy {np.__version__}, {len(rows)} bars")
for period in (5, 14):
    sums = [np.lib.stride_tricks.sliding_window_view(x, period).sum(axis=1) for x in (plus, minus, true_range)]
    print(f"// period {period}")
    print("\n".join(", ".join(f"({p}, {m}, {t})" for p, m, t in chunk) + ","
                    for chunk in np.array_split(np.stack(sums, axis=1), -(-len(sums[0]) // 6))))
