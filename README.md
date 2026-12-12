# Trend Read

By [David Martin](https://davidmartin.blog/). MIT license.

A free **TradingView** overlay that reads trend, momentum and structure on one chart, so you are not
stacking five indicators to answer one question: what is this chart doing right now?

- **Ribbon:** a fast and a slow EMA with the space between them filled. Green when the trend is up, red
  when it is down, gray when the two disagree.
- **Long EMA:** a 200-period EMA, green while price closes above it, red while below.
- **Turn dots:** a green dot when the trend turns up, a red dot when it turns down. Closed bars only, so a
  dot never appears and then vanishes.
- **Caution dots:** a yellow dot when price gets stretched far from the slow EMA, when the ribbon starts
  narrowing, or when the market starts ranging. Hover the dot to see which.
- **Sweeps:** a triangle when price pokes past the last swing high or low and closes back inside.
- **Zones:** shaded boxes at recent swing highs and lows. A zone turns gray when price closes through it.
- **Momentum candles** (off by default): green or red candles when momentum is strong, gray otherwise.
- **Timeframes table:** the trend on up to four higher timeframes, how many agree with this chart, and
  any caution right now.
- **Alerts** for each of these.

> **Education only.** This indicator describes what price has done. It is not financial advice and not a
> recommendation to trade any security. None of its marks are buy or sell signals.

## What is in this repo

| File | What it is |
|---|---|
| `tradingview/trend_read.pine` | The indicator (Pine Script v6). |
| `tools/trend_read.py` | The trend, turn, caution and sweep rules in Python, with self-tests. (Zones, candles and the table are chart-only.) |
| `tools/backtest.py` | The backtest below. Bring your own daily or hourly bars as CSV files. |

## Install on TradingView

1. Open the **Pine Editor**, paste the whole of `tradingview/trend_read.pine`, save, and click
   **Add to chart**.
2. It works on any symbol and timeframe. The table shows "n/a" for any timeframe that is not higher than your chart's.

## How each piece is computed

| Piece | Rule |
|---|---|
| Trend up | Fast EMA above slow EMA, close above slow EMA, and the fast EMA rising. Down is the mirror. Anything else is mixed. |
| Turn | The trend becomes up after it was last down (or the reverse). Mixed bars in between don't reset it. |
| Stretched | Close is more than 2 ATRs from the slow EMA. |
| Fading | The gap between the EMAs is smaller than on each of the last 3 bars while the trend holds. |
| Ranging | ADX below 20. |
| Sweep | High goes above the last confirmed swing high and the bar closes back below it (lows mirror this). Each swing is used once. |
| Zone | A box at each confirmed swing high or low, 0.3 ATR deep, kept until price closes through it. |
| Momentum candle | RSI above 60 on an up candle, or below 40 on a down candle. |
| Other timeframes | The trend on that timeframe's last **closed** bar, so the table does not repaint. |

Every number above is a setting.

## Settings

| Group | Setting | Default |
|---|---|---|
| Trend | Fast, slow and long EMA | 8, 21, 200 |
| Caution | Stretched (ATRs), fading bars, ADX length, ranging below, ATR length | 2.0, 3, 14, 20, 14 |
| Candles | Color candles, RSI length, strong up above, strong down below | off, 14, 60, 40 |
| Structure | Sweep swing size, zone swing size, zones kept per side, zone depth (ATRs) | 5, 10, 3, 0.3 |
| Table | Four timeframes, position | 15m, 1h, 4h, 1D, top right |

Each piece can be turned off on its own.

## What a backtest found

The Python version of these rules (`tools/backtest.py`) was run on daily bars from January 2010 to December 2026 for 14
large US ETFs and stocks (about 56,000 bars), and on hourly bars from January 2024 to December 2026 for 6
of them (about 29,000 bars). Each mark was measured from the next bar's open to the close 5 or 10 bars
later (daily) or 7 bars later (hourly, about one session), against the average of all bars.

**No mark separated what came next.**

- **Turn dots:** after a turn up, the average 10-day move was +0.80%, the same as any random day
  (+0.80%). Turns down were no different either.
- **Caution dots:** in an uptrend, the 10 days after a caution dot averaged +0.67% against +0.68% for
  all uptrend days.
- **Sweeps:** small differences that sit inside the noise.
- **Hourly:** the same story. Every mark was within a few hundredths of a percent of the baseline.
- **Trend state on its own:** on daily bars, days in a downtrend were followed by slightly *higher*
  average returns than days in an uptrend (+1.15% against +0.65% over 10 days), and days below the
  200 EMA likewise. That most likely reflects how sharply these names rebounded after selloffs in this
  period, not something to trade on. These daily windows overlap, so they are not independent
  samples.

So read Trend Read as a description of what price has been doing, in one place, not as a forecast. Its
marks tell you what kind of market you are looking at. They don't say what comes next.

## How it was tested

- `python tools/trend_read.py --selftest` checks the rules on hand-built price series: one clean rise and
  fall gives exactly one turn, a poke above a swing high that closes back under it is a sweep, a close
  through it is not, and the averages are seeded the way TradingView seeds them.
- The Pine file passed TradingView's editor checks with no errors.

## Known limits

- **Everything lags.** It is built from past prices. A swing is confirmed only after the bars on its right
  have closed (5 bars for sweeps and 10 for zones, by default).
- **The live bar can change** its ribbon and candle colors, and the table's "This chart", "Agree" and
  "Caution" rows, until it closes. Dots, triangles and alerts wait for the close.
- **TradingView keeps the most recent 500 caution dots** and 500 boxes on a chart.
- **Zones are drawn where a swing confirmed**, at that swing's price. They are areas price reacted to
  before, not predictions.
- **The table** skips timeframes that are not higher than your chart's, and shows "n/a" for them.

## Disclaimer

This indicator and its documents are for education only. They are not financial advice, not investment
advice and not a recommendation to trade any security. They describe what price has done, not where it
will go. Past behavior does not predict future results. Trading involves risk. Do your own research and
make your own decisions.

## License

MIT. Copyright (c) 2026 David Martin. See `LICENSE`.
