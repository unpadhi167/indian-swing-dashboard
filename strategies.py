"""Independent strategy definitions. All rules are long-only daily swing setups."""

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
    else:
        raise ValueError(f"Unknown strategy: {strategy_name}")
    x["entry_signal"] = entry.fillna(False)
    x["exit_signal"] = exit_.fillna(False)
    return x
