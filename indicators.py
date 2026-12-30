import numpy as np
import pandas as pd

def add_indicators(data: pd.DataFrame) -> pd.DataFrame:
    """Calculate shared indicators. Input columns: Open, High, Low, Close, Volume."""
    x = data.copy()
    x.columns = [str(c).lower().replace(" ", "_") for c in x.columns]
    required = {"open", "high", "low", "close", "volume"}
    missing = required - set(x.columns)
    if missing:
        raise ValueError(f"OHLCV data missing columns: {sorted(missing)}")

    close, high, low, volume = x["close"], x["high"], x["low"], x["volume"]
    x["ema20"] = close.ewm(span=20, adjust=False).mean()
    x["ema50"] = close.ewm(span=50, adjust=False).mean()
    x["ema200"] = close.ewm(span=200, adjust=False).mean()
    # Long-term filters and 52-week breakout references for Strategy 5.
    x["sma20"] = close.rolling(20).mean()
    x["sma50"] = close.rolling(50).mean()
    x["sma150"] = close.rolling(150).mean()
    x["ema220"] = close.ewm(span=220, adjust=False).mean()
    x["prior_252d_close_high"] = close.shift(1).rolling(252, min_periods=252).max()
    x["low_252d"] = low.rolling(252, min_periods=252).min()
    x["high_252d"] = high.rolling(252, min_periods=252).max()
    x["distance_from_52w_high_pct"] = (close / x["high_252d"] - 1) * 100
    x["roc63"] = close.pct_change(63) * 100
    x["dipped_below_ema220_90d"] = (low < x["ema220"]).rolling(90, min_periods=1).max().fillna(0).astype(bool)

    change = close.diff()
    gain = change.clip(lower=0)
    loss = -change.clip(upper=0)
    avg_gain = gain.ewm(alpha=1/14, min_periods=14, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1/14, min_periods=14, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    x["rsi14"] = (100 - 100 / (1 + rs)).fillna(50)

    up = high.diff()
    down = -low.diff()
    plus_dm = pd.Series(np.where((up > down) & (up > 0), up, 0.0), index=x.index)
    minus_dm = pd.Series(np.where((down > up) & (down > 0), down, 0.0), index=x.index)
    prev_close = close.shift()
    tr = pd.concat([(high-low), (high-prev_close).abs(), (low-prev_close).abs()], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1/14, min_periods=14, adjust=False).mean()
    plus_di = 100 * plus_dm.ewm(alpha=1/14, min_periods=14, adjust=False).mean() / atr.replace(0, np.nan)
    minus_di = 100 * minus_dm.ewm(alpha=1/14, min_periods=14, adjust=False).mean() / atr.replace(0, np.nan)
    dx = 100 * (plus_di-minus_di).abs() / (plus_di+minus_di).replace(0, np.nan)
    x["adx14"] = dx.ewm(alpha=1/14, min_periods=14, adjust=False).mean().fillna(0)
    x["plus_di"] = plus_di.fillna(0)
    x["minus_di"] = minus_di.fillna(0)
    x["atr14"] = atr
    x["volume_sma20"] = volume.rolling(20).mean()
    x["volume_ratio"] = volume / x["volume_sma20"].replace(0, np.nan)
    x["prior_20d_high"] = high.shift(1).rolling(20).max()
    return x
