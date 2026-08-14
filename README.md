# Trader-Agent2 NNFX TradingView Strategy

This repository now delivers a complete TradingView **strategy** script for testing a No Nonsense Forex-style BTC/USDT 1-hour system.

## Deliverable

- `nnfx_btcusdt_1h_strategy.pine` is a copy-paste-ready Pine Script v5 strategy.
- Add it to TradingView's Pine Editor on a BTCUSDT, BTCUSD perpetual, or BTCUSD spot chart.
- Use a 1-hour chart for the intended test.

## Implemented NNFX Framework

The strategy uses a classic NNFX structure:

1. **Baseline**: selectable ALMA/HMA/EMA/SMA/RMA/WMA/VWMA. Default is ALMA(100), which is smooth enough for BTC 1H but still responsive.
2. **Confirmation**: SSL Channel direction confirms the baseline. SSL is simple, non-repainting, and works well as a trend confirmation layer.
3. **Volume / Volatility filter**: default ATR expansion filter. CMF and combined ATR + CMF modes are also available.
4. **Entry**: bar-close only, no lookahead, one position at a time.
5. **Stop-loss**: ATR-based fixed stop at entry using default 1.8x ATR.
6. **Exits**: opposite baseline cross, SSL flip, optional fixed R target, and optional ATR trailing after a selected R threshold.
7. **Risk**: position size is calculated from current `strategy.equity`, configured risk %, stop distance, and `syminfo.pointvalue`.
8. **Risk filters**: max trades per day, max consecutive losses, daily/weekly equity loss pause, session filter, and optional higher-timeframe bias.
9. **Dashboard**: toggleable table with ATR, stop distance, position side, daily/weekly P/L, consecutive losses, trades today, drawdown, and pause reason.
10. **Alerts**: alert conditions and dynamic `alert()` calls for entries, exits, stops, targets, pauses, resumes, and loss-limit events.

## Suggested Defaults for BTC/USDT 1H

These are conservative starting values intended for a first TradingView backtest, not financial advice:

- Baseline: `ALMA`, length `100`, offset `0.85`, sigma `6`
- Confirmation: `SSL Channel`, length `20`
- Volume/volatility filter: `ATR Expansion`
- ATR length: `14`
- ATR stop multiplier: `1.8`
- Risk per trade: `1%`
- Take profit: enabled at `2R`
- ATR trailing: enabled after `1R`, trailing at `1.5x ATR`
- Max trades per day: `6`
- Max consecutive losses: `3`
- Max daily loss: `3%`
- Max weekly loss: `6%`
- Commission default in script declaration: `0.05%`
- Slippage default in script declaration: `2` ticks

## TradingView Notes

TradingView requires commission and slippage to be set in the `strategy()` declaration or in the Strategy Properties UI. The script includes realistic defaults directly in `strategy()`:

```pine
commission_type=strategy.commission.percent,
commission_value=0.05,
slippage=2
```

If your exchange fee tier differs, update those values in the script header or TradingView Strategy Properties.

## What to Watch in Paper Trading

- BTC trades 24/7; daily and weekly loss limits reset using exchange chart time.
- ATR-based sizing can become large when volatility compresses, so the script includes a max notional exposure cap.
- Short performance may differ materially between spot and perpetual symbols because spot backtests can simulate shorts but real execution may require margin/perps.
- Optimize one module at a time: baseline length/type first, then SSL length, then volatility filter, then exit rules.
- Avoid overfitting to a single exchange feed. Validate on BTCUSDT perpetual, BTCUSD perpetual, and major spot feeds.
