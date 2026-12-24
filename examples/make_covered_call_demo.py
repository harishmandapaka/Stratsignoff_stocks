"""Make the synthetic demo files for the covered-call planner.

    python examples/make_covered_call_demo.py

Writes examples/demo_prices.csv (300 daily bars of a made-up stock DEMO, last
date 2026-12-23) and examples/demo_chain.csv (call and put quotes on that date).
The data is synthetic: it is not a real stock and not real quotes. The price
path has an uptrend, a flat resistance near 102 and higher lows, and the chain
has earnings on 2027-01-13 and an ex-dividend date of 2027-01-07 (0.25).
"""
import math
import os
from datetime import date

import numpy as np
import pandas as pd

from stratsignoff.covered_call import bs_call

HERE = os.path.dirname(os.path.abspath(__file__))
AS_OF = date(2026, 12, 23)
RATE, DIVIDEND, EX_DIV, EARNINGS, EARNINGS_MOVE = 0.04, 0.25, date(2027, 1, 7), date(2027, 1, 13), 0.045


def make_prices(seed: int = 12, n: int = 300) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    t = np.arange(n)
    anchor = np.empty(n)
    a, b = 180, 220                             # uptrend | base | ascending triangle
    anchor[:a] = 72 * (94 / 72) ** (t[:a] / a)
    anchor[a:b] = 93 + 2.0 * np.sin(2 * np.pi * (t[a:b] - a) / 13)
    phase = (t[b:] - b) / 16.0                  # swings between rising lows and a flat top
    low_line = 95.0 + 4.0 * (t[b:] - b) / (n - b)
    anchor[b:] = low_line + (101.6 - low_line) * (0.5 - 0.5 * np.cos(2 * np.pi * phase))
    noise = np.zeros(n)
    for i in range(1, n):
        noise[i] = 0.5 * noise[i - 1] + rng.normal(0, 0.009)
    close = anchor * np.exp(noise)
    top = close[b:] > 101.5                     # sellers wait near 102: rises above 101.5 are damped
    close[b:][top] = 101.5 + 0.3 * (close[b:][top] - 101.5)
    open_ = np.concatenate([[close[0]], close[:-1]]) * np.exp(rng.normal(0, 0.003, n))
    high = np.maximum(open_, close) * (1 + np.abs(rng.normal(0, 0.005, n)))
    low = np.minimum(open_, close) * (1 - np.abs(rng.normal(0, 0.005, n)))
    high[b:] = np.minimum(high[b:], 102.1 + rng.uniform(0, 0.2, n - b))
    high = np.maximum(high, np.maximum(open_, close))
    volume = 1.8e6 * np.exp(rng.normal(0, 0.25, n)) * (1 + 8 * np.abs(np.diff(np.log(close), prepend=np.log(close[0]))))
    dates = pd.bdate_range(end=pd.Timestamp(AS_OF), periods=n)
    return pd.DataFrame({"date": dates.strftime("%Y-%m-%d"), "open": open_.round(2), "high": high.round(2),
                         "low": low.round(2), "close": close.round(2), "volume": volume.round(-2).astype(int)})


def make_chain(spot: float, seed: int = 11) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    expirations = [date(2026, 12, 24), date(2026, 12, 31), date(2027, 1, 8), date(2027, 1, 15), date(2027, 1, 22),
                   date(2027, 2, 19)]
    monthly = {date(2027, 1, 15), date(2027, 2, 19)}
    rows = []
    for exp in expirations:
        dte = (exp - AS_OF).days
        t = dte / 365.0
        base = 0.200 + 0.0015 * min(dte, 20)
        var = base ** 2 * t + (EARNINGS_MOVE ** 2 if exp >= EARNINGS else 0.0)
        atm = math.sqrt(var / t)
        s_eff = spot - (DIVIDEND * math.exp(-RATE * (EX_DIV - AS_OF).days / 365.0) if exp >= EX_DIV else 0.0)
        for k in np.arange(85.0, 116.0, 1.0):
            m = math.log(k / s_eff)
            iv = atm * (1 - 0.9 * m + 3.0 * m * m)
            call = bs_call(s_eff, k, t, iv, RATE)
            put = call - s_eff + k * math.exp(-RATE * t)
            oi_base = (1500 * math.exp(-((k / spot - 1.02) / 0.05) ** 2) + 40) * (2.5 if exp in monthly else 1.0)
            for kind, mid in (("C", call), ("P", put)):
                spread = max(0.02, round(0.03 * mid + 0.02, 2))
                if mid < 0.03:
                    bid, ask = 0.0, 0.03
                else:
                    bid, ask = math.floor((mid - spread / 2) * 100) / 100, math.ceil((mid + spread / 2) * 100) / 100
                oi = int(oi_base * (1.6 if k % 5 == 0 else 1.0) * rng.uniform(0.7, 1.3))
                rows.append({"expiration": exp.isoformat(), "type": kind, "strike": k, "bid": bid, "ask": ask,
                             "last": round(max(mid * rng.uniform(0.97, 1.03), 0.01), 2), "iv": round(iv, 4),
                             "open_interest": oi, "volume": int(oi * rng.uniform(0.05, 0.35))})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    prices = make_prices()
    prices.to_csv(os.path.join(HERE, "demo_prices.csv"), index=False)
    chain = make_chain(float(prices["close"].iloc[-1]))
    chain.to_csv(os.path.join(HERE, "demo_chain.csv"), index=False)
    print(f"demo_prices.csv: {len(prices)} bars, last close {prices['close'].iloc[-1]:.2f}")
    print(f"demo_chain.csv: {len(chain)} quotes")
