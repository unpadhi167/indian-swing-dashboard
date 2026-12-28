import pandas as pd
import requests
from io import StringIO

NIFTY500_URL = "https://www.niftyindices.com/IndexConstituent/ind_nifty500list.csv"

def fetch_nifty500():
    """Try the Nifty Indices constituent CSV. If blocked, upload a CSV instead."""
    headers = {"User-Agent": "Mozilla/5.0", "Accept": "text/csv,*/*"}
    response = requests.get(NIFTY500_URL, headers=headers, timeout=20)
    response.raise_for_status()
    df = pd.read_csv(StringIO(response.text))
    symbol_col = next((c for c in df.columns if c.strip().lower() in {"symbol", "ticker"}), None)
    if not symbol_col:
        raise ValueError("Could not identify a Symbol column in the constituent file.")
    return sorted(df[symbol_col].dropna().astype(str).str.strip().str.upper().unique())

def parse_uploaded_universe(upload):
    df = pd.read_csv(upload)
    col = next((c for c in df.columns if c.strip().lower() in {"symbol", "ticker"}), None)
    if not col:
        raise ValueError("CSV needs a 'Symbol' or 'Ticker' column.")
    return sorted(df[col].dropna().astype(str).str.strip().str.upper().unique())
