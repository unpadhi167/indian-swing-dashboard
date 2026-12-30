import pandas as pd
from indicators import add_indicators
from strategies import signals

SPECIAL_STRATEGY = "52-Week High Breakout after EMA Pullback"
MOMENTUM_STRATEGY = "Momentum Trading"


def backtest_symbol(
    raw, symbol, strategy_name, initial_capital=100000.0, risk_pct=1.0,
    atr_multiple=2.0, target_r=3.0, cost_pct_per_side=0.05,
    slippage_pct_per_side=0.05, benchmark_raw=None
):
    """
    One-symbol, one-position-at-a-time long-only backtest.
    Signals use completed daily closes and execute at the following open.
    Strategy 5 uses a fixed 15% entry-price stop; a gap through the stop fills
    at the day's open. Its 220-EMA exit is signalled at close and filled next open.
    """
    x = add_indicators(raw)
    if strategy_name == MOMENTUM_STRATEGY:
        if benchmark_raw is None or benchmark_raw.empty:
            raise ValueError("Momentum Trading backtest requires NIFTY 500 benchmark history.")
        benchmark = add_indicators(benchmark_raw)
        benchmark_close = benchmark["close"].reindex(x.index).ffill()
        x["benchmark_roc63"] = benchmark_close.pct_change(63) * 100
        x["benchmark_sma50"] = benchmark_close.rolling(50).mean()
        x["benchmark_sma200"] = benchmark_close.rolling(200).mean()
        x["benchmark_uptrend"] = (benchmark_close > x["benchmark_sma50"]) & (x["benchmark_sma50"] > x["benchmark_sma200"])
    x = signals(x, strategy_name).copy()
    if strategy_name == SPECIAL_STRATEGY:
        x = x.dropna(subset=["sma50", "sma150", "ema220", "prior_252d_close_high", "low_252d"])
    elif strategy_name == MOMENTUM_STRATEGY:
        x = x.dropna(subset=["sma20", "ema200", "roc63", "benchmark_roc63", "atr14", "volume_sma20", "high_252d"])
    else:
        x = x.dropna(subset=["ema50", "atr14", "volume_sma20"])
    cash, qty = float(initial_capital), 0
    entry = stop = target = 0.0
    entry_date = None
    trades, curve = [], []

    for i in range(1, len(x)):
        prev, bar = x.iloc[i-1], x.iloc[i]
        dt = x.index[i]
        exited_today = False

        if qty:
            px, reason = None, None
            if strategy_name == MOMENTUM_STRATEGY:
                if float(bar.open) <= stop:
                    px, reason = float(bar.open), "2x ATR trailing stop (gap through)"
                elif float(bar.low) <= stop:
                    px, reason = stop, "2x ATR trailing stop"
                elif bool(prev.exit_signal):
                    px, reason = float(bar.open), "Close below SMA20; next-open exit"
                else:
                    # Ratchet the stop upward only; never loosen it.
                    if pd.notna(bar.atr14):
                        stop = max(stop, float(bar.close) - 2.0 * float(bar.atr14))
            elif strategy_name == SPECIAL_STRATEGY:
                # Intraday 15% hard stop; if the session opens below it, use open.
                if float(bar.open) <= stop:
                    px, reason = float(bar.open), "15% stop (gap through)"
                elif float(bar.low) <= stop:
                    px, reason = stop, "15% intraday stop"
                elif bool(prev.exit_signal):
                    px, reason = float(bar.open), "Close below EMA220; next-open exit"
            else:
                if float(bar.low) <= stop:
                    px, reason = stop, "Stop loss"
                elif float(bar.high) >= target:
                    px, reason = target, "Target"
                elif bool(prev.exit_signal):
                    px, reason = float(bar.open), "Strategy exit"

            if px is not None:
                px *= (1 - slippage_pct_per_side / 100)
                gross = (px-entry) * qty
                costs = (entry*qty + px*qty) * cost_pct_per_side / 100
                net = gross-costs
                cash += px*qty - px*qty*cost_pct_per_side/100
                trades.append({
                    "symbol": symbol, "strategy": strategy_name,
                    "entry_date": entry_date, "exit_date": dt,
                    "entry_price": entry, "exit_price": px, "quantity": qty,
                    "gross_pnl": gross, "estimated_costs": costs, "net_pnl": net,
                    "return_pct": net/(entry*qty)*100, "exit_reason": reason
                })
                qty, entry, stop, target, entry_date = 0, 0.0, 0.0, 0.0, None
                exited_today = True

        if qty == 0 and not exited_today and bool(prev.entry_signal):
            fill = float(bar.open) * (1 + slippage_pct_per_side/100)
            risk_per_share = (fill * 0.15 if strategy_name == SPECIAL_STRATEGY else 2.0 * float(prev.atr14) if strategy_name == MOMENTUM_STRATEGY else atr_multiple * float(prev.atr14))
            if risk_per_share > 0:
                budget = cash * risk_pct/100
                by_risk = int(budget/risk_per_share)
                by_cash = int(cash/(fill*(1+cost_pct_per_side/100)))
                new_qty = max(0, min(by_risk, by_cash))
                if new_qty:
                    entry = fill
                    stop = fill * 0.85 if strategy_name == SPECIAL_STRATEGY else fill-risk_per_share
                    target = float("inf") if strategy_name in (SPECIAL_STRATEGY, MOMENTUM_STRATEGY) else fill + target_r*risk_per_share
                    qty, entry_date = new_qty, dt
                    cash -= entry*qty + entry*qty*cost_pct_per_side/100

        equity = cash + qty*float(bar.close)
        curve.append({"date": dt, "equity": equity, "cash": cash, "market_value": qty*float(bar.close)})

    curve_df = pd.DataFrame(curve).set_index("date") if curve else pd.DataFrame(columns=["equity"])
    trades_df = pd.DataFrame(trades)
    return trades_df, curve_df


def summarize(trades, curve, initial_capital):
    if trades.empty:
        wins = losses = pd.Series(dtype=float)
        win_rate, pf, expectancy = 0.0, 0.0, 0.0
    else:
        pnl = trades.net_pnl
        wins, losses = pnl[pnl > 0], pnl[pnl < 0]
        win_rate = len(wins)/len(pnl)*100
        pf = wins.sum()/abs(losses.sum()) if len(losses) and losses.sum() else float("inf") if len(wins) else 0.0
        expectancy = pnl.mean()
    final_equity = float(curve.equity.iloc[-1]) if len(curve) else float(initial_capital)
    total_return = (final_equity/initial_capital-1)*100
    if len(curve):
        dd = (curve.equity/curve.equity.cummax()-1)*100
        max_dd = float(dd.min())
        years = max((curve.index[-1]-curve.index[0]).days/365.25, 1/365.25)
        cagr = ((final_equity/initial_capital)**(1/years)-1)*100 if final_equity > 0 else -100.0
    else:
        max_dd, cagr = 0.0, 0.0
    return {
        "trades": len(trades), "win_rate_pct": win_rate, "profit_factor": pf,
        "expectancy": expectancy, "total_return_pct": total_return,
        "max_drawdown_pct": max_dd, "cagr_pct": cagr, "final_equity": final_equity
    }
