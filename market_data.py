import pandas as pd
import yfinance as yf
import streamlit as st

@st.cache_data(ttl=900, show_spinner=False)
def history(ticker, period="5y"):
    df = yf.download(ticker, period=period, interval="1d", auto_adjust=True, progress=False, threads=False)
    if df.empty:
        return pd.DataFrame()
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df.columns = [str(c).lower() for c in df.columns]
    return df.dropna()

def ticker_for(symbol, exchange="NSE"):
    s = str(symbol).strip().upper()
    suffix = ".NS" if exchange == "NSE" else ".BO"
    return s if s.endswith((".NS", ".BO")) else s + suffix
