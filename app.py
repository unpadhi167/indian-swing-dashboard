import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import date
from indicators import add_indicators
from strategies import STRATEGIES, signals
from backtest import backtest_symbol, summarize
from market_data import history, ticker_for
from universe import fetch_nifty500, parse_uploaded_universe
import storage

st.set_page_config(page_title="NIFTY 500 Multi-Strategy Lab", page_icon="📊", layout="wide")
storage.init()
st.title("📊 NIFTY 500 Multi-Strategy Swing Trading Lab")
st.caption("Stage 2 · Independent strategy tracking · Historical research · Manual live journal")

if "universe" not in st.session_state:
    st.session_state.universe = []

with st.sidebar:
    st.header("Stock universe")
    if st.button("Load latest NIFTY 500 constituents", use_container_width=True):
        try:
            st.session_state.universe = fetch_nifty500()
            st.success(f"Loaded {len(st.session_state.universe)} symbols.")
        except Exception as e:
            st.error(f"Could not fetch constituent file: {e}")
            st.caption("Upload the official NIFTY 500 constituent CSV below.")
    uploaded = st.file_uploader("Or upload constituent/watchlist CSV", type=["csv"])
    if uploaded:
        try:
            st.session_state.universe = parse_uploaded_universe(uploaded)
            st.success(f"Loaded {len(st.session_state.universe)} symbols.")
        except Exception as e:
            st.error(str(e))
    st.caption("Expected CSV column: Symbol")
    st.metric("Symbols loaded", len(st.session_state.universe))

tabs = st.tabs(["Strategy overview", "Multi-strategy backtest", "Universe scanner", "Live trade journal", "Strategy definitions"])

with tabs[0]:
    st.subheader("Independent strategy scorecard")
    st.write("Each strategy is tested and measured separately. Run a backtest to populate the scorecard.")
    saved = st.session_state.get("last_results", {})
    if saved:
        rows = [{"Strategy": k, **v["metrics"]} for k, v in saved.items()]
        score = pd.DataFrame(rows)
        st.dataframe(score, use_container_width=True, hide_index=True)
        chart_df = score[["Strategy", "total_return_pct"]].rename(columns={"total_return_pct":"Return %"})
        st.plotly_chart(px.bar(chart_df, x="Strategy", y="Return %", title="Strategy return comparison"), use_container_width=True)
    else:
        st.info("No Stage 2 backtest results in this session yet.")
    live = storage.all_trades()
    if not live.empty:
        st.markdown("#### Live journal by strategy")
        st.dataframe(live.groupby(["strategy","status"]).size().rename("Trades").reset_index(), use_container_width=True)

with tabs[1]:
    st.subheader("Run independent strategy backtests")
    c1,c2,c3 = st.columns(3)
    exchange = c1.selectbox("Exchange", ["NSE","BSE"])
    period = c2.selectbox("History", ["2y","5y","10y","max"], index=1)
    capital = c3.number_input("Starting capital per stock-strategy test (₹)", min_value=10000.0, value=100000.0, step=10000.0)
    c4,c5,c6 = st.columns(3)
    risk = c4.number_input("Risk per trade (%)", 0.1, 5.0, 1.0, 0.1)
    atr_mult = c5.number_input("Stop ATR multiple", 0.5, 5.0, 2.0, 0.25)
    target_r = c6.number_input("Target R multiple", 0.5, 10.0, 3.0, 0.5)
    c7,c8 = st.columns(2)
    costs = c7.number_input("Estimated cost per side (%)", 0.0, 1.0, 0.05, 0.01)
    slip = c8.number_input("Slippage per side (%)", 0.0, 1.0, 0.05, 0.01)
    chosen_symbols = st.text_input("Symbols to test (comma-separated)", "RELIANCE,TCS,INFY")
    selected_strategies = st.multiselect("Strategies", list(STRATEGIES), default=list(STRATEGIES))
    st.caption("Start with a small sample. A 500-stock × 4-strategy test can take time and is subject to data-provider throttling.")
    max_symbols = st.slider("Maximum symbols per run", 1, 100, 10)
    if st.button("Run multi-strategy backtest", type="primary"):
        symbols = [s.strip().upper() for s in chosen_symbols.split(",") if s.strip()][:max_symbols]
        if not symbols or not selected_strategies:
            st.warning("Choose at least one symbol and one strategy.")
        else:
            aggregate = {name: [] for name in selected_strategies}
            all_trade_rows = []
            progress = st.progress(0)
            status = st.empty()
            total = len(symbols)
            for idx, sym in enumerate(symbols):
                ticker = ticker_for(sym, exchange)
                status.write(f"Fetching {ticker} ({idx+1}/{total})")
                try:
                    hist = history(ticker, period)
                    if hist.empty or len(hist) < 220:
                        st.warning(f"{sym}: insufficient or unavailable history.")
                        progress.progress((idx+1)/total)
                        continue
                    for strat in selected_strategies:
                        trades, curve = backtest_symbol(hist, sym, strat, capital, risk, atr_mult, target_r, costs, slip)
                        metrics = summarize(trades, curve, capital)
                        aggregate[strat].append(metrics)
                        if not trades.empty:
                            all_trade_rows.append(trades)
                except Exception as exc:
                    st.warning(f"{sym}: {exc}")
                progress.progress((idx+1)/total)
            results = {}
            for strat, metrics_list in aggregate.items():
                if metrics_list:
                    # Equal-weight average of per-symbol test metrics; not a pooled portfolio simulation.
                    keys = ["total_return_pct","win_rate_pct","profit_factor","expectancy","max_drawdown_pct","cagr_pct"]
                    avg = {k: float(pd.Series([m[k] for m in metrics_list if pd.notna(m[k]) and m[k] != float("inf")]).mean()) for k in keys}
                    avg["symbols_tested"] = len(metrics_list)
                    avg["total_trades"] = sum(m["trades"] for m in metrics_list)
                    results[strat] = {"metrics": avg}
            st.session_state.last_results = results
            st.session_state.last_trade_rows = pd.concat(all_trade_rows, ignore_index=True) if all_trade_rows else pd.DataFrame()
            status.success("Backtests completed.")
    if st.session_state.get("last_results"):
        st.markdown("#### Results by strategy")
        out = pd.DataFrame([{"Strategy": k, **v["metrics"]} for k,v in st.session_state.last_results.items()])
        st.dataframe(out, use_container_width=True, hide_index=True)
        if not st.session_state.last_trade_rows.empty:
            st.markdown("#### Combined trade-level detail (strategy label retained)")
            st.dataframe(st.session_state.last_trade_rows, use_container_width=True)
            st.download_button("Download trade-level results CSV", st.session_state.last_trade_rows.to_csv(index=False), "stage2_backtest_trades.csv", "text/csv")

with tabs[2]:
    st.subheader("NIFTY 500 technical scanner")
    if not st.session_state.universe:
        st.info("Load the NIFTY 500 constituents from the sidebar or upload a CSV.")
    else:
        scan_strategies = st.multiselect("Find signals for", list(STRATEGIES), default=list(STRATEGIES), key="scan_strats")
        scan_limit = st.slider("Scan first N symbols (provider limits apply)", 1, min(500,len(st.session_state.universe)), min(25,len(st.session_state.universe)))
        if st.button("Scan universe"):
            rows = []
            progress = st.progress(0)
            for i,sym in enumerate(st.session_state.universe[:scan_limit]):
                try:
                    df = history(ticker_for(sym, "NSE"), "1y")
                    if not df.empty and len(df) >= 60:
                        ind = add_indicators(df)
                        for strat in scan_strategies:
                            sig = signals(ind, strat).iloc[-1]
                            rows.append({"Symbol":sym,"Strategy":strat,"Close":round(float(sig.close),2),
                                "EMA20":round(float(sig.ema20),2),"EMA50":round(float(sig.ema50),2),
                                "RSI14":round(float(sig.rsi14),1),"ADX14":round(float(sig.adx14),1),
                                "Volume ratio":round(float(sig.volume_ratio),2) if pd.notna(sig.volume_ratio) else None,
                                "Entry setup":bool(sig.entry_signal)})
                except Exception:
                    pass
                progress.progress((i+1)/scan_limit)
            scan = pd.DataFrame(rows)
            if not scan.empty:
                st.dataframe(scan.sort_values(["Entry setup","Strategy"],ascending=[False,True]), use_container_width=True, hide_index=True)
                st.download_button("Download scan CSV", scan.to_csv(index=False), "nifty500_scan.csv", "text/csv")
            else:
                st.warning("No scan results. Check data availability and symbol list.")

with tabs[3]:
    st.subheader("Live trade journal")
    with st.form("new_live_trade"):
        a,b,c = st.columns(3)
        strategy = a.selectbox("Strategy attribution", list(STRATEGIES))
        symbol = b.text_input("Symbol", "RELIANCE").upper()
        exchange_live = c.selectbox("Exchange", ["NSE","BSE"], key="live_exchange")
        d,e,f = st.columns(3)
        side = d.selectbox("Side", ["BUY","SELL"])
        entry_date = e.date_input("Entry date", date.today())
        entry_price = f.number_input("Entry price ₹", min_value=0.01, value=1000.0)
        g,h,i = st.columns(3)
        quantity = g.number_input("Quantity", min_value=1, value=1)
        stop = h.number_input("Stop-loss ₹", min_value=0.0, value=0.0)
        target = i.number_input("Target ₹", min_value=0.0, value=0.0)
        notes = st.text_area("Setup notes")
        if st.form_submit_button("Save live trade", type="primary"):
            storage.insert_trade((strategy,symbol,exchange_live,side,str(entry_date),entry_price,int(quantity),
                                  stop or None,target or None,None,None,notes,"OPEN"))
            st.success("Trade saved.")
            st.rerun()
    trades = storage.all_trades()
    if not trades.empty:
        st.dataframe(trades, use_container_width=True, hide_index=True)
        open_trades = trades[trades.status=="OPEN"]
        if not open_trades.empty:
            st.markdown("#### Close a trade")
            selected_id = st.selectbox("Trade ID", open_trades.id.tolist())
            exit_date = st.date_input("Exit date", date.today(), key="live_exit_date")
            exit_price = st.number_input("Exit price ₹", min_value=0.01, value=1000.0, key="live_exit_price")
            if st.button("Close trade"):
                storage.close_trade(selected_id, exit_date, exit_price)
                st.success("Trade closed.")
                st.rerun()
        st.download_button("Export live journal CSV", trades.to_csv(index=False), "live_trade_journal.csv", "text/csv")

with tabs[4]:
    st.subheader("Strategy rulebook")
    for name, rule in STRATEGIES.items():
        with st.expander(name):
            st.write(rule["description"])
            st.markdown(f"**Entry:** {rule['entry']}")
            st.markdown(f"**Exit:** {rule['exit']}")
    st.warning("Research prototype only. Signals are not orders or investment recommendations. Validate corporate actions, liquidity, survivorship bias, costs, taxes and execution assumptions before relying on results.")
    st.markdown("""
    **Backtest scope:** Each symbol-strategy pair is tested independently with its own starting capital and one open position at a time.
    The scorecard averages per-symbol metrics; it is not a simultaneous ₹ portfolio allocation simulation.
    Daily-bar stop/target collisions assume stop-first execution. No look-ahead: prior completed day's signal enters at the next open.
    Yahoo Finance data is not an exchange-certified live feed. NIFTY 500 constituents must be refreshed and may be subject to provider restrictions.
    """)
