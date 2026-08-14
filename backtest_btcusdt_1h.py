#!/usr/bin/env python3
"""Tiny BTCUSDT 1h backtest used to smoke-test strategy execution.

Strategy: long-only SMA crossover on hourly candles.
- Enter when SMA(5) crosses above SMA(12).
- Exit when SMA(5) crosses below SMA(12).
- Uses all available cash per entry, no leverage, and configurable fee.
- Downloads recent public Binance BTCUSDT 1h candles by default.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import random
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import mean

BINANCE_KLINES_URL = "https://api.binance.com/api/v3/klines"


@dataclass(frozen=True)
class Candle:
    open_time: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float


@dataclass(frozen=True)
class Trade:
    entry_time: datetime
    exit_time: datetime
    entry: float
    exit: float
    pnl: float
    pnl_pct: float


def parse_binance_row(row: list[object]) -> Candle:
    return Candle(
        open_time=datetime.fromtimestamp(int(row[0]) / 1000, tz=timezone.utc),
        open=float(row[1]),
        high=float(row[2]),
        low=float(row[3]),
        close=float(row[4]),
        volume=float(row[5]),
    )


def fetch_candles(symbol: str, interval: str, limit: int) -> list[Candle]:
    query = urllib.parse.urlencode({"symbol": symbol, "interval": interval, "limit": limit})
    with urllib.request.urlopen(f"{BINANCE_KLINES_URL}?{query}", timeout=30) as response:
        payload = json.load(response)
    return [parse_binance_row(row) for row in payload]


def load_candles(path: Path) -> list[Candle]:
    with path.open(newline="") as handle:
        rows = csv.DictReader(handle)
        return [
            Candle(
                open_time=datetime.fromisoformat(row["open_time"].replace("Z", "+00:00")),
                open=float(row["open"]),
                high=float(row["high"]),
                low=float(row["low"]),
                close=float(row["close"]),
                volume=float(row["volume"]),
            )
            for row in rows
        ]


def generate_demo_candles(limit: int) -> list[Candle]:
    """Create deterministic BTCUSDT-like hourly candles for offline smoke tests."""
    rng = random.Random(42)
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    price = 95_000.0
    candles: list[Candle] = []
    for hour in range(limit):
        drift = 0.00008
        cycle = math.sin(hour / 24) * 0.0025 + math.sin(hour / 71) * 0.004
        shock = rng.gauss(0, 0.004)
        open_price = price
        close = max(1.0, price * (1.0 + drift + cycle + shock))
        high = max(open_price, close) * (1.0 + abs(rng.gauss(0.0015, 0.001)))
        low = min(open_price, close) * (1.0 - abs(rng.gauss(0.0015, 0.001)))
        volume = 1_000 + rng.random() * 500
        candles.append(Candle(start + timedelta(hours=hour), open_price, high, low, close, volume))
        price = close
    return candles


def save_candles(path: Path, candles: list[Candle]) -> None:
    with path.open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["open_time", "open", "high", "low", "close", "volume"])
        for candle in candles:
            writer.writerow([
                candle.open_time.isoformat().replace("+00:00", "Z"),
                candle.open,
                candle.high,
                candle.low,
                candle.close,
                candle.volume,
            ])


def simple_moving_average(values: list[float], window: int) -> list[float | None]:
    averages: list[float | None] = []
    rolling_sum = 0.0
    for index, value in enumerate(values):
        rolling_sum += value
        if index >= window:
            rolling_sum -= values[index - window]
        averages.append(rolling_sum / window if index >= window - 1 else None)
    return averages


def max_drawdown(equity_curve: list[float]) -> float:
    peak = equity_curve[0]
    worst = 0.0
    for equity in equity_curve:
        peak = max(peak, equity)
        worst = min(worst, (equity / peak) - 1.0)
    return worst


def run_backtest(candles: list[Candle], fast: int, slow: int, initial_cash: float, fee_rate: float):
    if fast >= slow:
        raise ValueError("fast SMA window must be smaller than slow SMA window")
    if len(candles) <= slow:
        raise ValueError(f"need more than {slow} candles, got {len(candles)}")

    closes = [c.close for c in candles]
    fast_sma = simple_moving_average(closes, fast)
    slow_sma = simple_moving_average(closes, slow)

    cash = initial_cash
    btc = 0.0
    entry_price = 0.0
    entry_time: datetime | None = None
    equity_curve: list[float] = []
    trades: list[Trade] = []

    for index, candle in enumerate(candles):
        equity_curve.append(cash + btc * candle.close)
        if index == 0 or slow_sma[index - 1] is None or slow_sma[index] is None:
            continue

        crossed_up = fast_sma[index - 1] <= slow_sma[index - 1] and fast_sma[index] > slow_sma[index]
        crossed_down = fast_sma[index - 1] >= slow_sma[index - 1] and fast_sma[index] < slow_sma[index]

        if crossed_up and btc == 0.0:
            btc = (cash * (1.0 - fee_rate)) / candle.close
            cash = 0.0
            entry_price = candle.close
            entry_time = candle.open_time
        elif crossed_down and btc > 0.0:
            exit_value = btc * candle.close * (1.0 - fee_rate)
            gross_entry_value = btc * entry_price
            trade_pnl = exit_value - gross_entry_value
            trades.append(
                Trade(
                    entry_time or candle.open_time,
                    candle.open_time,
                    entry_price,
                    candle.close,
                    trade_pnl,
                    trade_pnl / gross_entry_value,
                )
            )
            cash = exit_value
            btc = 0.0

    final_equity = cash + btc * candles[-1].close
    total_return = (final_equity / initial_cash) - 1.0
    buy_hold = (candles[-1].close / candles[0].close) - 1.0
    winning_trades = [trade for trade in trades if trade.pnl > 0]

    return {
        "candles": len(candles),
        "start": candles[0].open_time,
        "end": candles[-1].open_time,
        "initial_cash": initial_cash,
        "final_equity": final_equity,
        "total_return": total_return,
        "buy_hold_return": buy_hold,
        "max_drawdown": max_drawdown(equity_curve),
        "trades": trades,
        "win_rate": len(winning_trades) / len(trades) if trades else math.nan,
        "average_trade_return": mean([trade.pnl_pct for trade in trades]) if trades else math.nan,
        "open_position": btc > 0.0,
    }


def pct(value: float) -> str:
    return "n/a" if math.isnan(value) else f"{value * 100:.2f}%"


def main() -> int:
    parser = argparse.ArgumentParser(description="Backtest a simple SMA crossover on BTCUSDT 1h candles.")
    parser.add_argument("--symbol", default="BTCUSDT")
    parser.add_argument("--interval", default="1h")
    parser.add_argument("--limit", type=int, default=500)
    parser.add_argument("--fast", type=int, default=5)
    parser.add_argument("--slow", type=int, default=12)
    parser.add_argument("--initial-cash", type=float, default=10_000.0)
    parser.add_argument("--fee-rate", type=float, default=0.001, help="Per-side fee rate; 0.001 = 0.1%%")
    parser.add_argument("--csv", type=Path, help="Load candles from CSV instead of Binance")
    parser.add_argument("--save-csv", type=Path, help="Save fetched candles for reproducibility")
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Use deterministic built-in BTCUSDT-like candles instead of downloading",
    )
    args = parser.parse_args()

    if args.demo:
        candles = generate_demo_candles(args.limit)
    else:
        try:
            candles = load_candles(args.csv) if args.csv else fetch_candles(args.symbol, args.interval, args.limit)
        except urllib.error.URLError as error:
            print(f"Could not load live candles: {error}", file=sys.stderr)
            print("Use --demo for the deterministic offline BTCUSDT 1h smoke test.", file=sys.stderr)
            return 2
    if args.save_csv:
        save_candles(args.save_csv, candles)

    result = run_backtest(candles, args.fast, args.slow, args.initial_cash, args.fee_rate)

    print(f"Strategy: SMA({args.fast}) / SMA({args.slow}) long-only crossover")
    print(f"Market: {args.symbol} {args.interval}")
    print(f"Candles: {result['candles']} from {result['start'].isoformat()} to {result['end'].isoformat()}")
    print(f"Initial cash: ${result['initial_cash']:,.2f}")
    print(f"Final equity: ${result['final_equity']:,.2f}")
    print(f"Total return: {pct(result['total_return'])}")
    print(f"Buy & hold return: {pct(result['buy_hold_return'])}")
    print(f"Max drawdown: {pct(result['max_drawdown'])}")
    print(f"Closed trades: {len(result['trades'])}")
    print(f"Win rate: {pct(result['win_rate'])}")
    print(f"Average trade return: {pct(result['average_trade_return'])}")
    print(f"Open position at end: {result['open_position']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
