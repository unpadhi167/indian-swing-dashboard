"""Independent strategy definitions. All rules are long-only daily swing setups."""
import pandas as pd

STRATEGIES = {
    "EMA Trend Following": {
        "description": "Trend alignment with momentum and volume confirmation.",
        "entry": "EMA20 > EMA50, close > EMA20, RSI 50–70, ADX > 20, volume > 20-day average.",
        "exit": "EMA20 < EMA50, ATR stop, or target."
    },
    "RSI Momentum": {
        "description": "Momentum continuation in an established uptrend.",
        "entry": "EMA20 > EMA50, RSI crosses above 55 while below 70, ADX > 18.",
        "exit": "RSI falls below 45, EMA20 < EMA50, ATR stop, or target."
    },
    "ADX Trend Strength": {
        "description": "Directional trend-strength confirmation.",
        "entry": "ADX > 25, +DI > -DI, close > EMA20 > EMA50.",
        "exit": "ADX weakens below 18 or +DI falls below -DI, ATR stop, or target."
    },
    "Volume Breakout": {
        "description": "Breakout above the prior 20-session high with volume expansion.",
        "entry": "Close above prior 20-day high, volume >= 1.5x average, RSI 55–75, ADX > 18.",
        "exit": "Close below EMA20 or ATR stop, or target."
    },
    "Momentum Trading": {
        "description": "Long-only relative-strength momentum in a strong trend, near a 52-week high, with volume and directional-strength confirmation.",
        "entry": "SMA20 > SMA50 > SMA200; RSI(14) > 65 and <= 80; 63-session ROC exceeds NIFTY 500 63-session ROC; ADX(14) > 25 and +DI > -DI; volume >= 1.5x its 20-day average; close within 10% of the 252-session high; and NIFTY 500 is above its 50-day SMA with its 50-day SMA above its 200-day SMA. The NIFTY 500 trend is a broad-market regime proxy, not a sector-index test.",
        "exit": "Initial stop 2 x ATR(14) below entry, trailed upward using the highest close since entry minus 2 x current ATR; or completed close below SMA20, filled next session open."
    },
    "52-Week High Breakout after EMA Pullback": {
        "description": "Long-only trend continuation: a stock in a defined long-term uptrend, with a recent pullback below its 220-day EMA, enters on a fresh 52-week closing high.",
        "entry": "150-day SMA > 220-day EMA; close > 50-day SMA; 50-day SMA > 150-day SMA; close > 1.25 × rolling 52-week low; at least one daily low below its 220-day EMA in the latest 90 sessions; and close above the highest close of the preceding 252 sessions. Signal after close; enter next session open.",
        "exit": "Intraday stop at 15% below actual entry price (gap-through fills at the opening price); or, if a completed daily close is below the 220-day EMA, exit at the next session open. Intraday stop takes priority."
    },
}


def signals(df, strategy_name):
    x = df.copy()
    rsi_prev = x["rsi14"].shift(1)
    if strategy_name == "EMA Trend Following":
        entry = (x.ema20 > x.ema50) & (x.close > x.ema20) & x.rsi14.between(50, 70) & (x.adx14 > 20) & (x.volume > x.volume_sma20)
        exit_ = x.ema20 < x.ema50
    elif strategy_name == "RSI Momentum":
        entry = (x.ema20 > x.ema50) & (rsi_prev <= 55) & (x.rsi14 > 55) & (x.rsi14 < 70) & (x.adx14 > 18)
        exit_ = (x.rsi14 < 45) | (x.ema20 < x.ema50)
    elif strategy_name == "ADX Trend Strength":
        entry = (x.adx14 > 25) & (x.plus_di > x.minus_di) & (x.close > x.ema20) & (x.ema20 > x.ema50)
        exit_ = (x.adx14 < 18) | (x.plus_di < x.minus_di)
    elif strategy_name == "Volume Breakout":
        entry = (x.close > x.prior_20d_high) & (x.volume >= 1.5 * x.volume_sma20) & x.rsi14.between(55, 75) & (x.adx14 > 18)
        exit_ = x.close < x.ema20
    elif strategy_name == "Momentum Trading":
        benchmark_ok = x["benchmark_roc63"] if "benchmark_roc63" in x.columns else pd.Series(float("nan"), index=x.index)
        market_ok = x["benchmark_uptrend"] if "benchmark_uptrend" in x.columns else pd.Series(False, index=x.index)
        entry = (
            (x.sma20 > x.sma50) & (x.sma50 > x.ema200)
            & (x.rsi14 > 65) & (x.rsi14 <= 80)
            & (x.roc63 > benchmark_ok)
            & (x.adx14 > 25) & (x.plus_di > x.minus_di)
            & (x.volume_ratio >= 1.5)
            & (x.distance_from_52w_high_pct >= -10)
            & market_ok
        )
        exit_ = x.close < x.sma20
    elif strategy_name == "52-Week High Breakout after EMA Pullback":
        trend_filter = (
            (x.sma150 > x.ema220)
            & (x.close > x.sma50)
            & (x.sma50 > x.sma150)
            & (x.close > 1.25 * x.low_252d)
            & x.dipped_below_ema220_90d
        )
        # Compare today's close with the highest close in the PREVIOUS 252 sessions.
        entry = trend_filter & (x.close > x.prior_252d_close_high)
        exit_ = x.close < x.ema220
    else:
        raise ValueError(f"Unknown strategy: {strategy_name}")
    x["entry_signal"] = entry.fillna(False)
    x["exit_signal"] = exit_.fillna(False)
    return x
