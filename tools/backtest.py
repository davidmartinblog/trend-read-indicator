"""Backtest for Trend Read: what price did after each mark, against the average of all bars.

Education only, not financial advice. Bring your own bars: a folder of CSV files, one per symbol,
each with Date, Open, High, Low, Close columns (split-adjusted).

    python tools/backtest.py path/to/daily 10      # forward 10 bars
    python tools/backtest.py path/to/hourly 7

Each mark is measured from the NEXT bar's open to the close N bars later. The first 220 bars of each
symbol are skipped so the 200 EMA has settled. Windows overlap on consecutive bars, so the t values
overstate confidence for the trend-state rows.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from trend_read import forward, run  # noqa: E402


def load(folder):
    out = {}
    for f in sorted(Path(folder).glob('*.csv')):
        d = pd.read_csv(f, index_col=0)
        d.index = pd.to_datetime(d.index, utc=True)
        out[f.stem] = d[['Open', 'High', 'Low', 'Close']].dropna()
    return out


def study(data, n):
    rows = []
    for s, d in data.items():
        o = run(d)
        o['fwd'], o['sym'] = forward(d, n), s
        rows.append(o.iloc[220:].dropna(subset=['fwd']))
    a = pd.concat(rows)
    starts = lambda col: a[col] & ~a.groupby('sym')[col].shift(1, fill_value=False)
    every, up = pd.Series(True, index=a.index), a.regime == 1
    print(f'forward {n} bars, next-open entry, {a.sym.nunique()} symbols, {len(a)} bars')
    tests = [('all bars', every, every), ('trend up', a.state == 1, every), ('trend down', a.state == -1, every),
             ('mixed', a.state == 0, every), ('turn up', a.turn_up, every), ('turn down', a.turn_down, every),
             ('above long EMA', a.above_long, every), ('below long EMA', ~a.above_long, every),
             ('caution start, uptrend', a.caution_start & up, up), ('stretched start, uptrend', starts('stretched') & up, up),
             ('fading start, uptrend', starts('fading') & up, up), ('ranging', a.ranging, every),
             ('sweep low', a.sweep_low, every), ('sweep high', a.sweep_high, every)]
    for name, m, base in tests:
        x, b = a.fwd[m], a.fwd[base]
        se = np.sqrt(x.var() / len(x) + b.var() / len(b))
        print(f'  {name:26s} n={len(x):6d}  mean {x.mean():+6.2f}%  up {100 * (x > 0).mean():5.1f}%   '
              f'baseline {b.mean():+6.2f}%   diff {x.mean() - b.mean():+5.2f} (t {(x.mean() - b.mean()) / se:+.1f})')


if __name__ == '__main__':
    study(load(sys.argv[1]), int(sys.argv[2]))
