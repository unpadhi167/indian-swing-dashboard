# Indian Swing Trading Dashboard — Stage 2

## What's new
- Four independent long-only daily swing strategies.
- Shared EMA 20/50/200, RSI(14), ADX(14), +DI/-DI, ATR(14), volume SMA20 and 20-day breakout indicators.
- Per-symbol, per-strategy historical backtests.
- Strategy-level scorecard and downloadable trade-level CSV.
- NIFTY 500 constituent loader (official Nifty Indices CSV) plus CSV upload fallback.
- NIFTY 500 scanner with selectable strategies.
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


## Stage 3 — Risk planner and daily setups
- Configurable total trading capital (default ₹5,00,000 in the app).
- Fixed 1% risk budget per planned trade.
- ATR-based stop-loss and quantity sizing, capped by both risk budget and capital.
- Indicative Target 1 at 1R and Target 2 at 2R.
- Ranked daily setups when one or more of the four Stage 2 strategies signal.
- Closed-trade gross P&L, win rate and strategy attribution in the journal analytics tab.
- CSV download of daily setups and a complete journal backup.

**Important:** Setup prices use the latest available daily close, not a guaranteed next-session fill. Recalculate quantity and risk using the actual execution price. Journal P&L is gross of fees, taxes and slippage. SQLite storage on Streamlit Community Cloud may not persist across restarts or redeployments; download the journal CSV backup regularly. This remains a research and recordkeeping tool, not an automated trading system or investment recommendation.

## Suggested next upgrade
Implement a portfolio simulator with shared capital, max concurrent positions, sector exposure caps, benchmark-relative returns, walk-forward validation, and a proper cost model.
