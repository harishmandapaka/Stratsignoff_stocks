"""Look-ahead bias test.

Indicator values at bar t must not change when every bar after t is removed.
The test recomputes ``prepare`` on truncated history and compares row t with
the full-history value. This catches ``shift(-1)``, centred windows,
full-sample normalisation and similar leaks. (The idea mirrors freqtrade's
lookahead-analysis; this is an independent, framework-agnostic implementation.)
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List

import numpy as np
import pandas as pd

from .strategy import Strategy


@dataclass
class LookaheadResult:
    ok: bool
    checked_bars: List[int]
    leaky_columns: List[str] = field(default_factory=list)
    first_bad_bar: int = -1

    def summary(self) -> str:
        if self.ok:
            return f"no look-ahead bias found in {len(self.checked_bars)} checkpoints"
        return f"look-ahead bias in {', '.join(self.leaky_columns)} (first at bar {self.first_bad_bar})"


def check_lookahead(strategy: Strategy, data: pd.DataFrame, checkpoints: int = 25,
                    warmup: int = 30, rtol: float = 1e-9) -> LookaheadResult:
    data = data.reset_index(drop=True)
    full = strategy.prepare(data).reset_index(drop=True)
    if full.shape[1] == 0:
        return LookaheadResult(True, [])
    n = len(data)
    pts = sorted(set(np.linspace(warmup, n - 2, num=min(checkpoints, max(1, n - warmup - 1)), dtype=int)))
    leaky, first_bad = set(), -1
    for t in pts:
        part = strategy.prepare(data.iloc[: t + 1]).reset_index(drop=True)
        for col in full.columns:
            a, b = full[col].iloc[t], part[col].iloc[t] if col in part else np.nan
            both_nan = pd.isna(a) and pd.isna(b)
            same = both_nan or (not pd.isna(a) and not pd.isna(b) and np.isclose(a, b, rtol=rtol, atol=1e-12))
            if not same:
                leaky.add(col)
                first_bad = t if first_bad < 0 else min(first_bad, t)
    return LookaheadResult(not leaky, [int(p) for p in pts], sorted(leaky), int(first_bad))
