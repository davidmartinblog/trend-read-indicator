"""Trend Read, the same rules as tradingview/trend_read.pine, in Python.

Used to test the rules on stored daily and hourly bars and to measure how often each signal
appears and what price did afterward. Education only, not financial advice.

    python tools/trend_read.py prices.csv          # one CSV with Date, Open, High, Low, Close
    python tools/trend_read.py --selftest          # small hand-built checks

Formulas follow TradingView's built-ins: EMA seeded with the first value, ATR/RSI/ADX on
Wilder's moving average (RMA) seeded with a simple average.
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd

DEFAULTS = dict(fast=8, slow=21, long=200, stretch_atr=2.0, fade_bars=3, adx_len=14, range_adx=20.0,
                atr_len=14, sweep_len=5)


def ema(x: pd.Series, n: int) -> pd.Series:
    return x.ewm(alpha=2 / (n + 1), adjust=False).mean()


def rma(x: pd.Series, n: int) -> pd.Series:
    """Wilder's average, seeded with the simple average of the first n values (as ta.rma)."""
    v = x.to_numpy(dtype=float)
    out = np.full(len(v), np.nan)
    start = None
    for i in range(len(v)):
        if np.isnan(v[i]):
            continue
        if start is None:
            start = i
        if i - start + 1 == n:
            out[i] = np.nanmean(v[start:i + 1])
        elif i - start + 1 > n:
            out[i] = (out[i - 1] * (n - 1) + v[i]) / n
    return pd.Series(out, index=x.index)


def true_range(df: pd.DataFrame) -> pd.Series:
    pc = df.Close.shift(1)
    tr = pd.concat([df.High - df.Low, (df.High - pc).abs(), (df.Low - pc).abs()], axis=1).max(axis=1)
    tr.iloc[0] = df.High.iloc[0] - df.Low.iloc[0]
    return tr


def adx(df: pd.DataFrame, n: int) -> pd.Series:
    up = df.High.diff()
    dn = -df.Low.diff()
    plus = np.where((up > dn) & (up > 0), up, 0.0)
    minus = np.where((dn > up) & (dn > 0), dn, 0.0)
    tr = rma(true_range(df), n)
    pdi = 100 * rma(pd.Series(plus, index=df.index), n) / tr
    mdi = 100 * rma(pd.Series(minus, index=df.index), n) / tr
    dx = 100 * (pdi - mdi).abs() / (pdi + mdi).replace(0, 1)  # ta.dmi divides by 1 when the sum is 0
    return rma(dx, n)


def pivots(s: pd.Series, n: int, high: bool) -> pd.Series:
    """Value of a confirmed pivot, reported on the bar where it confirms (n bars after it), as ta.pivothigh/low.
    Here a pivot must be strictly above (below) every bar n to the left and n to the right. TradingView may
    treat equal highs or lows differently, so a tie can make a rare pivot differ between the two."""
    v = s.to_numpy(dtype=float)
    out = np.full(len(v), np.nan)
    for c in range(n, len(v) - n):
        left, right = v[c - n:c], v[c + 1:c + n + 1]
        if high and v[c] > left.max() and v[c] > right.max():
            out[c + n] = v[c]
        if not high and v[c] < left.min() and v[c] < right.min():
            out[c + n] = v[c]
    return pd.Series(out, index=s.index)


def run(df: pd.DataFrame, p: dict | None = None) -> pd.DataFrame:
    p = {**DEFAULTS, **(p or {})}
    o = pd.DataFrame(index=df.index)
    f, s, lg = ema(df.Close, p['fast']), ema(df.Close, p['slow']), ema(df.Close, p['long'])
    a = rma(true_range(df), p['atr_len'])
    up = (f > s) & (df.Close > s) & (f > f.shift(1))
    dn = (f < s) & (df.Close < s) & (f < f.shift(1))
    state = np.where(up, 1, np.where(dn, -1, 0))
    regime = pd.Series(state, index=df.index).replace(0, np.nan).ffill().fillna(0).astype(int)
    prev = regime.shift(1).fillna(0)
    o['state'] = state
    o['regime'] = regime
    o['turn_up'] = (regime == 1) & (prev == -1)
    o['turn_down'] = (regime == -1) & (prev == 1)
    o['above_long'] = df.Close >= lg

    gap = f - s
    k = p['fade_bars']
    falling = pd.Series(True, index=df.index)
    rising = pd.Series(True, index=df.index)
    for i in range(1, k + 1):  # ta.falling(gap, k): below each of the previous k values
        falling &= gap < gap.shift(i)
        rising &= gap > gap.shift(i)
    stretched = (df.Close - s).abs() > p['stretch_atr'] * a
    fading = ((regime == 1) & (gap > 0) & falling) | ((regime == -1) & (gap < 0) & rising)
    ranging = adx(df, p['adx_len']) < p['range_adx']
    starts = lambda b: b & ~b.shift(1, fill_value=False)
    o['stretched'], o['fading'], o['ranging'] = stretched, fading, ranging
    o['caution_start'] = starts(stretched) | starts(fading) | starts(ranging)

    ph, pl = pivots(df.High, p['sweep_len'], True), pivots(df.Low, p['sweep_len'], False)
    hi, lo = np.nan, np.nan
    sh, sl = np.zeros(len(df), bool), np.zeros(len(df), bool)
    for i in range(len(df)):
        if not np.isnan(ph.iloc[i]):
            hi = ph.iloc[i]
        if not np.isnan(pl.iloc[i]):
            lo = pl.iloc[i]
        h, l, c = df.High.iloc[i], df.Low.iloc[i], df.Close.iloc[i]
        if not np.isnan(hi) and h > hi:
            sh[i] = c < hi
            hi = np.nan
        if not np.isnan(lo) and l < lo:
            sl[i] = c > lo
            lo = np.nan
    o['sweep_high'], o['sweep_low'] = sh, sl
    return o


def forward(df: pd.DataFrame, n: int) -> pd.Series:
    """Return from the next bar's open to the close n bars later, in percent (no same-bar fill)."""
    return (df.Close.shift(-n) / df.Open.shift(-1) - 1) * 100


def selftest() -> None:
    # A clean rise then a clean fall: one turn down, no turn up before a down regime exists.
    px = np.r_[np.linspace(100, 150, 60), np.linspace(150, 100, 60)]
    df = pd.DataFrame({'Open': px, 'High': px + .5, 'Low': px - .5, 'Close': px})
    o = run(df)
    assert o.turn_down.sum() == 1 and o.turn_up.sum() == 0, (o.turn_down.sum(), o.turn_up.sum())
    assert o.regime.iloc[50] == 1 and o.regime.iloc[-1] == -1
    # A sweep: swing high at 110, later a bar pokes to 111 and closes at 108.
    c = [100, 102, 104, 106, 110, 106, 104, 103, 102, 101, 100, 102, 104, 108]
    h = [x + .5 for x in c]
    h[-1] = 111
    df = pd.DataFrame({'Open': c, 'High': h, 'Low': [x - .5 for x in c], 'Close': c})
    o = run(df, dict(sweep_len=3))
    assert o.sweep_high.iloc[-1] and o.sweep_high.sum() == 1
    # Closing through the swing is a break, not a sweep.
    df.loc[df.index[-1], 'Close'] = 111
    assert run(df, dict(sweep_len=3)).sweep_high.sum() == 0
    # ta.rma seeding: first value at n-1 is the simple average.
    r = rma(pd.Series([1.0, 2, 3, 4, 5]), 3)
    assert np.isnan(r[1]) and r[2] == 2 and abs(r[3] - (2 * 2 + 4) / 3) < 1e-12
    print('selftest ok')


if __name__ == '__main__':
    if '--selftest' in sys.argv:
        selftest()
    else:
        d = pd.read_csv(sys.argv[1], parse_dates=['Date'], index_col='Date')
        out = run(d)
        print(out[['turn_up', 'turn_down', 'caution_start', 'sweep_high', 'sweep_low']].sum())
