"""Template: copy this file, change the logic, then run

    stratsignoff run examples/my_strategy.py:MyStrategy --policy examples/policy.json
"""
import math

import pandas as pd

from stratsignoff import Strategy


class MyStrategy(Strategy):
    name = "my_strategy"
    sides = ("long",)  # the checklist will not expect short positions

    def prepare(self, d: pd.DataFrame) -> pd.DataFrame:
        # Vectorised indicators. Row t may only use rows <= t (the look-ahead test checks this).
        rsi_len = 14
        delta = d["close"].diff()
        up = delta.clip(lower=0).rolling(rsi_len).mean()
        down = (-delta.clip(upper=0)).rolling(rsi_len).mean()
        rsi = 100 - 100 / (1 + up / down.replace(0, float("nan")))
        return pd.DataFrame({"rsi": rsi, "trend": d["close"].rolling(50).mean(),
                             "range": (d["high"] - d["low"]).rolling(14).mean()})

    def on_bar(self, ctx):
        i, bar = ctx.ind, ctx.bar
        if bar["halted"] or pd.isna(i["trend"]) or pd.isna(i["rsi"]):
            return
        if ctx.position == 0 and bar["close"] > i["trend"] and i["rsi"] < 35:
            qty = math.floor(ctx.equity * 0.3 / bar["close"])
            if qty:
                ctx.buy(qty, stop=bar["close"] - 2.5 * i["range"])
        elif ctx.position > 0 and (i["rsi"] > 65 or bar["close"] < i["trend"]):
            ctx.close()
