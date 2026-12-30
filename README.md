# Indian Swing Trading Dashboard — Stage 2 + Stage 3

## What's new
- Six independent long-only daily swing strategies, including a 52-week closing-high breakout after a 220-day EMA pullback.
- Shared EMA 20/50/200/220, SMA 20/50/150, rolling 52-week high/low, RSI(14), ADX(14), +DI/-DI, ATR(14), volume SMA20 and breakout indicators.
- Per-symbol, per-strategy historical backtests.
- Strategy-level scorecard and downloadable trade-level CSV.
- NIFTY 500 constituent loader (official Nifty Indices CSV) plus CSV upload fallback.
- NIFTY 500 scanner with selectable strategies; the 52-week strategy fetches up to two years of daily history.
- Live manual trade journal with strategy attribution, stored in SQLite.

## Install and run
Python 3.10+ recommended.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## NIFTY 500 universe
In the sidebar click **Load latest NIFTY 500 constituents**. If the source blocks the request, download the constituent CSV from the Nifty Indices website and upload it. CSV must contain a `Symbol` or `Ticker` column.

The scanner currently fetches NSE tickers. BSE trade journaling and individual backtests support `.BO` symbols, but the NIFTY 500 constituent scan uses NSE symbols.

## Backtest assumptions and limitations
- Signals are calculated on daily candles; yesterday's completed signal is entered at today's open.
- One position per symbol-strategy test, long-only.
- Stop and target use daily high/low; if both are hit in one candle, stop is assumed first.
- Strategy scorecard averages individual symbol metrics. It is **not** a portfolio-level simulation with capital shared across all 500 stocks.
- Costs and slippage are simplified user-entered percentage estimates, not exact Indian brokerage/STT/GST/exchange/SEBI/stamp/DP charges.
- No corporate-action/dividend cash-flow accounting, survivorship-bias correction, partial fills, liquidity/impact model, broker execution, or intraday data.
- Yahoo Finance via yfinance is a prototyping data source, not an exchange-certified real-time feed. Verify market data and signals with your broker.
- This software is for research and recordkeeping, not financial advice or an automated trading system.


## Strategy 5 — 52-Week High Breakout after EMA Pullback

### Stock filters (all required)
- 150-day SMA > 220-day EMA.
- Close > 50-day SMA.
- 50-day SMA > 150-day SMA.
- Close > 1.25 × the rolling 252-session low.
- At least one daily low below the 220-day EMA during the latest 90 trading sessions.

### Entry and exit
- A signal is generated only after a completed daily close above the highest closing price of the preceding 252 trading sessions (a fresh 52-week closing high).
- Entry is at the following session's open.
- Hard stop is 15% below the actual entry price. If the session opens below the stop, the backtest models an exit at that open; otherwise a stop touch fills at the stop price, before estimated slippage/costs.
- A completed close below the 220-day EMA generates an exit for the next session's open. An intraday stop takes priority.
- The scanner and Stage 3 planner request two years of daily history to calculate the 252-session references and 90-session pullback condition.
- Stage 3 sizes this strategy using the 15% stop distance and the existing fixed 1% risk budget; other strategies retain ATR-based sizing. The displayed 1R/2R levels for this strategy are reference levels, not exit rules.

## Stage 3 — Risk planner and daily setups
- Configurable total trading capital (default ₹5,00,000 in the app).
- Fixed 1% risk budget per planned trade.
- ATR-based stop-loss and quantity sizing, capped by both risk budget and capital.
- Indicative Target 1 at 1R and Target 2 at 2R.
- Ranked daily setups when one or more of the five strategies signal.
- Closed-trade gross P&L, win rate and strategy attribution in the journal analytics tab.
- CSV download of daily setups and a complete journal backup.

**Important:** Setup prices use the latest available daily close, not a guaranteed next-session fill. Recalculate quantity and risk using the actual execution price. Journal P&L is gross of fees, taxes and slippage. SQLite storage on Streamlit Community Cloud may not persist across restarts or redeployments; download the journal CSV backup regularly. This remains a research and recordkeeping tool, not an automated trading system or investment recommendation.

## Suggested next upgrade
Implement a portfolio simulator with shared capital, max concurrent positions, sector exposure caps, benchmark-relative returns, walk-forward validation, and a proper cost model.

## Position Size Calculator
- Standalone tab with editable trading capital (default ₹10,000), risk per trade (default 1%), entry price and stop-loss price.
- Calculates risk budget, risk per share, whole-share quantity, position value, actual planned risk and unused capital.
- Quantity is capped by both the risk budget and available capital. For long positions, the stop-loss must be below entry.
- Estimates exclude brokerage, taxes, slippage and overnight/intraday price gaps; actual execution risk may differ.


## Strategy 6 — Momentum Trading

### Entry filters (all required)
- SMA20 > SMA50 > EMA200 (the app's 200-day moving-average field is EMA200).
- RSI(14) > 65 and <= 80; readings above 80 are excluded to reduce chasing extended moves.
- 63-session ROC exceeds the NIFTY 500 63-session ROC (benchmark-relative strength).
- ADX(14) > 25 and +DI > -DI.
- Daily volume is at least 1.5 times its 20-session average.
- Close is within 10% of the rolling 252-session high.
- NIFTY 500 is above its 50-day SMA and its 50-day SMA is above its 200-day SMA.

### Entry and exit
- Conditions are evaluated after a completed daily close; entry is at the next session open.
- Initial stop is 2 x ATR(14) below entry.
- The stop trails upward using the highest completed close since entry minus 2 x current ATR; it never moves down.
- A completed close below SMA20 triggers an exit at the next session open. Stop-loss takes priority.
- Backtests use the NIFTY 500 index Yahoo Finance symbol `^CRSLDX` for benchmark-relative ROC and broad-market trend confirmation.

### Important sector-data limitation
The current NIFTY 500 universe loader does not maintain a reliable stock-to-sector-index mapping. Therefore this first implementation uses NIFTY 500 trend as a broad-market regime filter; it does **not** claim that each stock's own sector index is in an uptrend, nor does it calculate sector-peer ROC ranks. A maintained Symbol/Sector/Sector-index mapping is required to implement those two checks accurately. The scanner and backtest should be treated as provisional until that mapping is added and validated.
