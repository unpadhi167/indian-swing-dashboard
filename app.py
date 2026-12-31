import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import date
from indicators import add_indicators
from strategies import STRATEGIES, signals
from backtest import backtest_symbol, summarize
from market_data import history, ticker_for
from universe import fetch_nifty500, parse_uploaded_universe
from stage3 import trade_plan, journal_analytics
import storage

st.set_page_config(page_title="NIFTY 500 Multi-Strategy Lab", page_icon="📊", layout="wide")
storage.init()
st.title("📊 NIFTY 500 Multi-Strategy Swing Trading Lab")
st.caption("Stage 2 + Stage 3 · Six independent strategies · Historical research · Manual live journal · Risk planning")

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

tabs = st.tabs(["Strategy overview", "Multi-strategy backtest", "Universe scanner", "Live trade journal", "Strategy definitions", "Stage 3: Risk & setups", "Position Size Calculator"])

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
            benchmark_raw = history("^CRSLDX", period) if "Momentum Trading" in selected_strategies else None
            if "Momentum Trading" in selected_strategies and (benchmark_raw is None or benchmark_raw.empty or len(benchmark_raw) < 220):
                st.error("Could not load sufficient NIFTY 500 benchmark history for Momentum Trading. Other strategies can still be tested after removing it from the selection.")
                st.stop()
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
                    if hist.empty or len(hist) < (300 if any(s in selected_strategies for s in ["52-Week High Breakout after EMA Pullback","Momentum Trading"]) else 220):
                        st.warning(f"{sym}: insufficient or unavailable history for the selected strategy (the 52-week strategy needs at least 300 daily bars).")
                        progress.progress((idx+1)/total)
                        continue
                    for strat in selected_strategies:
                        trades, curve = backtest_symbol(hist, sym, strat, capital, risk, atr_mult, target_r, costs, slip, benchmark_raw=benchmark_raw)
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
    st.caption("Each strategy has a separate results table containing only the indicators and filters used by that strategy.")
    if not st.session_state.universe:
        st.info("Load the NIFTY 500 constituents from the sidebar or upload a CSV.")
    else:
        scan_strategies = st.multiselect("Find signals for", list(STRATEGIES), default=list(STRATEGIES), key="scan_strats")
        scan_limit = st.slider("Scan first N symbols (provider limits apply)", 1, min(500,len(st.session_state.universe)), min(25,len(st.session_state.universe)))
        if st.button("Scan universe"):
            rows_by_strategy = {name: [] for name in scan_strategies}
            benchmark_raw = history("^CRSLDX", "2y") if "Momentum Trading" in scan_strategies else None
            if "Momentum Trading" in scan_strategies and (benchmark_raw is None or benchmark_raw.empty or len(benchmark_raw) < 220):
                st.error("NIFTY 500 benchmark data is unavailable; remove Momentum Trading or retry later.")
                st.stop()
            benchmark_ind = add_indicators(benchmark_raw) if benchmark_raw is not None and not benchmark_raw.empty else None
            progress = st.progress(0)
            for i,sym in enumerate(st.session_state.universe[:scan_limit]):
                try:
                    df = history(ticker_for(sym, "NSE"), "2y")
                    min_bars = 300 if any(s in scan_strategies for s in ["52-Week High Breakout after EMA Pullback","Momentum Trading"]) else 60
                    if not df.empty and len(df) >= min_bars:
                        ind = add_indicators(df)
                        if benchmark_ind is not None:
                            bench_close = benchmark_ind["close"].reindex(ind.index).ffill()
                            ind["benchmark_roc63"] = bench_close.pct_change(63) * 100
                            bench_sma50 = bench_close.rolling(50).mean()
                            bench_sma200 = bench_close.rolling(200).mean()
                            ind["benchmark_uptrend"] = (bench_close > bench_sma50) & (bench_sma50 > bench_sma200)
                        for strat in scan_strategies:
                            sig = signals(ind, strat).iloc[-1]
                            row = {
                                "Symbol": sym,
                                "Close ₹": round(float(sig.close), 2),
                                "Entry setup": bool(sig.entry_signal),
                            }
                            if strat == "EMA Trend Following":
                                row.update({
                                    "EMA20 ₹": round(float(sig.ema20), 2),
                                    "EMA50 ₹": round(float(sig.ema50), 2),
                                    "RSI14": round(float(sig.rsi14), 1),
                                    "ADX14": round(float(sig.adx14), 1),
                                    "Volume ratio": round(float(sig.volume_ratio), 2) if pd.notna(sig.volume_ratio) else None,
                                })
                            elif strat == "RSI Momentum":
                                row.update({
                                    "EMA20 ₹": round(float(sig.ema20), 2),
                                    "EMA50 ₹": round(float(sig.ema50), 2),
                                    "RSI14": round(float(sig.rsi14), 1),
                                    "ADX14": round(float(sig.adx14), 1),
                                })
                            elif strat == "ADX Trend Strength":
                                row.update({
                                    "EMA20 ₹": round(float(sig.ema20), 2),
                                    "EMA50 ₹": round(float(sig.ema50), 2),
                                    "ADX14": round(float(sig.adx14), 1),
                                    "+DI": round(float(sig.plus_di), 1),
                                    "-DI": round(float(sig.minus_di), 1),
                                })
                            elif strat == "Volume Breakout":
                                row.update({
                                    "Prior 20-day high ₹": round(float(sig.prior_20d_high), 2) if pd.notna(sig.prior_20d_high) else None,
                                    "Volume ratio": round(float(sig.volume_ratio), 2) if pd.notna(sig.volume_ratio) else None,
                                    "RSI14": round(float(sig.rsi14), 1),
                                    "ADX14": round(float(sig.adx14), 1),
                                })
                            elif strat == "52-Week High Breakout after EMA Pullback":
                                row.update({
                                    "SMA50 ₹": round(float(sig.sma50), 2) if pd.notna(sig.sma50) else None,
                                    "SMA150 ₹": round(float(sig.sma150), 2) if pd.notna(sig.sma150) else None,
                                    "EMA220 ₹": round(float(sig.ema220), 2) if pd.notna(sig.ema220) else None,
                                    "52-week low ₹": round(float(sig.low_252d), 2) if pd.notna(sig.low_252d) else None,
                                    "Prior 52-week closing high ₹": round(float(sig.prior_252d_close_high), 2) if pd.notna(sig.prior_252d_close_high) else None,
                                    "Dipped below EMA220 (90d)": bool(sig.dipped_below_ema220_90d),
                                })
                            elif strat == "Momentum Trading":
                                row.update({
                                    "SMA20 ₹": round(float(sig.sma20), 2) if pd.notna(sig.sma20) else None,
                                    "SMA50 ₹": round(float(sig.sma50), 2) if pd.notna(sig.sma50) else None,
                                    "EMA200 ₹": round(float(sig.ema200), 2) if pd.notna(sig.ema200) else None,
                                    "RSI14": round(float(sig.rsi14), 1),
                                    "Stock ROC63 %": round(float(sig.roc63), 2) if pd.notna(sig.roc63) else None,
                                    "NIFTY 500 ROC63 %": round(float(sig.benchmark_roc63), 2) if pd.notna(sig.benchmark_roc63) else None,
                                    "ADX14": round(float(sig.adx14), 1),
                                    "+DI": round(float(sig.plus_di), 1),
                                    "-DI": round(float(sig.minus_di), 1),
                                    "Volume ratio": round(float(sig.volume_ratio), 2) if pd.notna(sig.volume_ratio) else None,
                                    "Distance from 52-week high %": round(float(sig.distance_from_52w_high_pct), 2) if pd.notna(sig.distance_from_52w_high_pct) else None,
                                    "NIFTY 500 uptrend": bool(sig.benchmark_uptrend) if pd.notna(sig.benchmark_uptrend) else False,
                                })
                            rows_by_strategy[strat].append(row)
                except Exception:
                    pass
                progress.progress((i+1)/scan_limit)

            st.markdown("#### Strategy-specific scan results")
            any_rows = False
            for strat in scan_strategies:
                strategy_scan = pd.DataFrame(rows_by_strategy[strat])
                with st.expander(f"{strat} — {len(strategy_scan)} stocks scanned", expanded=True):
                    if strategy_scan.empty:
                        st.info("No results available for this strategy. Check symbol data availability.")
                    else:
                        any_rows = True
                        strategy_scan = strategy_scan.sort_values("Entry setup", ascending=False)
                        st.dataframe(strategy_scan, use_container_width=True, hide_index=True)
                        safe_name = strat.lower().replace(" ", "_").replace("-", "").replace("/", "_")
                        st.download_button(
                            f"Download {strat} CSV",
                            strategy_scan.to_csv(index=False),
                            f"{safe_name}_scan.csv",
                            "text/csv",
                            key=f"download_scan_{safe_name}",
                        )
            if not scan_strategies:
                st.info("Select at least one strategy to scan.")
            elif not any_rows:
                st.warning("No scan results were available. Check data availability and symbol list.")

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


with tabs[6]:
    st.subheader("Position Size Calculator")
    st.caption("Calculate a long position size from your capital, risk limit, entry price and stop-loss. This is a planning tool; it does not place orders.")
    c1, c2 = st.columns(2)
    calc_capital = c1.number_input("Trading capital available (₹)", min_value=1.0, value=10000.0, step=1000.0, key="psc_capital")
    calc_risk_pct = c2.number_input("Risk per trade (%)", min_value=0.1, max_value=10.0, value=1.0, step=0.1, key="psc_risk_pct")
    c3, c4 = st.columns(2)
    calc_entry = c3.number_input("Entry price per share (₹)", min_value=0.01, value=1000.0, step=1.0, key="psc_entry")
    calc_stop = c4.number_input("Stop-loss price per share (₹)", min_value=0.0, value=950.0, step=1.0, key="psc_stop")
    calc_budget = calc_capital * calc_risk_pct / 100.0
    st.metric("Maximum risk budget", f"₹{calc_budget:,.2f}")
    if calc_stop <= 0:
        st.error("Enter a stop-loss price greater than ₹0.")
    elif calc_stop >= calc_entry:
        st.error("For this long-position calculator, stop-loss must be below the entry price.")
    else:
        calc_risk_per_share = calc_entry - calc_stop
        calc_risk_qty = int(calc_budget // calc_risk_per_share)
        calc_capital_qty = int(calc_capital // calc_entry)
        calc_qty = max(0, min(calc_risk_qty, calc_capital_qty))
        calc_value = calc_qty * calc_entry
        calc_actual_risk = calc_qty * calc_risk_per_share
        calc_remaining = calc_capital - calc_value
        m1, m2, m3 = st.columns(3)
        m1.metric("Risk per share", f"₹{calc_risk_per_share:,.2f}")
        m2.metric("Maximum shares", f"{calc_qty:,}")
        m3.metric("Position value", f"₹{calc_value:,.2f}")
        m4, m5, m6 = st.columns(3)
        m4.metric("Actual planned risk", f"₹{calc_actual_risk:,.2f}")
        m5.metric("Unused capital", f"₹{calc_remaining:,.2f}")
        m6.metric("Risk budget remaining", f"₹{max(0.0, calc_budget-calc_actual_risk):,.2f}")
        if calc_qty == 0:
            st.warning("The risk budget or available capital is too small to buy even one share at these prices.")
        elif calc_risk_qty > calc_capital_qty:
            st.info("Quantity is capped by available capital; the position's planned risk is below your risk budget.")
        st.caption("Quantity is rounded down to whole shares and capped by both the risk budget and available capital. Calculations exclude brokerage, taxes, slippage and price gaps.")


with tabs[5]:
    st.subheader("Stage 3 · Daily setups and position-risk planner")
    st.caption("Planning aid only; it does not place orders or guarantee an execution price.")
    capital_s3 = st.number_input("Total trading capital (₹)", min_value=10000.0, value=500000.0, step=10000.0, key="s3_capital")
    risk_pct_s3 = 1.0
    st.metric("Risk budget per trade (1%)", f"₹{capital_s3*risk_pct_s3/100:,.0f}")
    atr_mult_s3 = st.number_input("ATR stop multiple", min_value=0.5, max_value=5.0, value=2.0, step=0.25, key="s3_atr")
    st.caption("Quantity is capped by the 1% risk budget and capital. Strategy 5 uses its 15% stop for sizing; its 1R/2R levels are references, not exit signals.")
    st.warning("Reference price is the latest available daily close, not a guaranteed next-session fill. Recalculate risk and quantity using your actual execution price.")
    if not st.session_state.universe:
        st.info("Load the NIFTY 500 universe from the sidebar to generate ranked setups.")
    else:
        lim_s3=st.slider("Maximum symbols to analyse",1,min(500,len(st.session_state.universe)),min(50,len(st.session_state.universe)),key="s3_limit")
        if st.button("Generate ranked daily setups",type="primary",key="s3_scan"):
            rows_s3=[]
            benchmark_raw_s3=history("^CRSLDX","2y")
            benchmark_ind_s3=add_indicators(benchmark_raw_s3) if not benchmark_raw_s3.empty and len(benchmark_raw_s3)>=220 else None
            prog=st.progress(0)
            syms=st.session_state.universe[:lim_s3]
            for i,sym in enumerate(syms):
                try:
                    raw=history(ticker_for(sym,"NSE"),"2y")
                    if not raw.empty and len(raw)>=300:
                        ind=add_indicators(raw)
                        if benchmark_ind_s3 is not None:
                            bc=benchmark_ind_s3["close"].reindex(ind.index).ffill()
                            ind["benchmark_roc63"]=bc.pct_change(63)*100
                            bs50=bc.rolling(50).mean()
                            bs200=bc.rolling(200).mean()
                            ind["benchmark_uptrend"]=(bc>bs50)&(bs50>bs200)
                        last=ind.iloc[-1]
                        matched=[name for name in STRATEGIES if bool(signals(ind,name).iloc[-1].entry_signal)]
                        if matched and pd.notna(last.atr14):
                            for matched_strategy in matched:
                                # Strategy 5 sizes against its actual 15% stop distance;
                                # the other strategies retain the configurable ATR stop.
                                plan_atr = (float(last.close) * 0.15 / atr_mult_s3
                                            if matched_strategy == "52-Week High Breakout after EMA Pullback"
                                            else float(last.atr14))
                                plan_multiple = 2.0 if matched_strategy == "Momentum Trading" else atr_mult_s3
                                plan=trade_plan(last.close,plan_atr,capital_s3,risk_pct_s3,plan_multiple)
                                if plan:
                                    rows_s3.append({"Symbol":sym,"Strategy":matched_strategy,
                                    "Reference close ₹":round(plan["reference_price"],2),"Stop ₹":round(plan["stop_loss"],2),
                                    "Target 1 ₹ (R reference)":round(plan["target_1"],2),"Target 2 ₹ (R reference)":round(plan["target_2"],2),
                                    "Quantity (indicative)":plan["quantity"],"Position value ₹":round(plan["position_value"],2),
                                    "Planned risk ₹":round(plan["planned_risk"],2),"ADX14":round(float(last.adx14),1),
                                    "Volume ratio":round(float(last.volume_ratio),2) if pd.notna(last.volume_ratio) else None,
                                    "ROC63 %":round(float(last.roc63),2) if pd.notna(last.roc63) else None,
                                    "52W high distance %":round(float(last.distance_from_52w_high_pct),2) if pd.notna(last.distance_from_52w_high_pct) else None})
                except Exception:
                    pass
                prog.progress((i+1)/len(syms))
            st.session_state.s3_setups=pd.DataFrame(rows_s3)
        setups=st.session_state.get("s3_setups",pd.DataFrame())
        if not setups.empty:
            ranked=setups.sort_values(["ADX14","Volume ratio"],ascending=[False,False])
            st.dataframe(ranked,use_container_width=True,hide_index=True)
            st.download_button("Download Stage 3 setups CSV",ranked.to_csv(index=False),"stage3_daily_setups.csv","text/csv")
        elif "s3_setups" in st.session_state:
            st.info("No qualifying setups found in this scan.")
    st.divider()
    st.subheader("Trade journal analytics and backup")
    journal=storage.all_trades()
    closed,summary=journal_analytics(journal)
    a,b,c,d=st.columns(4)
    a.metric("Closed trades",summary["closed_trades"])
    b.metric("Open trades",summary["open_trades"])
    c.metric("Realized gross P&L",f"₹{summary['realized_pnl']:,.2f}")
    d.metric("Win rate",f"{summary['win_rate_pct']:.1f}%")
    if not closed.empty:
        st.dataframe(closed[["id","strategy","symbol","side","entry_date","exit_date","entry_price","exit_price","quantity","gross_pnl","return_pct"]],use_container_width=True,hide_index=True)
        st.markdown("**Realized gross P&L by strategy**")
        st.dataframe(closed.groupby("strategy",as_index=False).gross_pnl.sum().sort_values("gross_pnl",ascending=False),use_container_width=True,hide_index=True)
    else:
        st.info("Close trades in the Stage 2 journal to populate P&L analytics.")
    if not journal.empty:
        st.download_button("Download complete journal backup CSV",journal.to_csv(index=False),"stage3_journal_backup.csv","text/csv")
    st.caption("P&L is gross of brokerage, taxes and slippage. SQLite files on Streamlit Community Cloud may not persist across restarts or redeployments; download the CSV backup regularly.")
