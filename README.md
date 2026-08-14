# Trader-Agent2 backtest smoke test

This repository contains a minimal Python backtest script for checking that a simple strategy can execute end to end.

## Strategy

`backtest_btcusdt_1h.py` runs a long-only moving-average crossover strategy on BTCUSDT hourly candles:

- Enter long when SMA(5) crosses above SMA(12).
- Exit to cash when SMA(5) crosses below SMA(12).
- Use 100% of available cash on each entry.
- Apply a configurable per-side fee rate; the default is `0.001` or 0.1%.

## Run it

Fetch live Binance candles when the network allows access to Binance:

```bash
python3 backtest_btcusdt_1h.py --limit 500
```

Run the deterministic offline smoke test if the environment blocks exchange APIs:

```bash
python3 backtest_btcusdt_1h.py --demo --limit 500
```

Save the candles used for a reproducible run:

```bash
python3 backtest_btcusdt_1h.py --demo --limit 500 --save-csv btcusdt_1h_sample.csv
```
