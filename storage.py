import sqlite3
from pathlib import Path
import pandas as pd

DB = Path(__file__).parent / "data" / "stage2.db"

def conn():
    DB.parent.mkdir(parents=True, exist_ok=True)
    return sqlite3.connect(DB)

def init():
    with conn() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS live_trades (
            id INTEGER PRIMARY KEY AUTOINCREMENT, strategy TEXT NOT NULL,
            symbol TEXT NOT NULL, exchange TEXT NOT NULL, side TEXT NOT NULL,
            entry_date TEXT NOT NULL, entry_price REAL NOT NULL, quantity INTEGER NOT NULL,
            stop_loss REAL, target REAL, exit_date TEXT, exit_price REAL,
            notes TEXT, status TEXT NOT NULL DEFAULT 'OPEN')""")

def insert_trade(row):
    with conn() as c:
        c.execute("""INSERT INTO live_trades
        (strategy,symbol,exchange,side,entry_date,entry_price,quantity,stop_loss,target,exit_date,exit_price,notes,status)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""", row)

def all_trades():
    with conn() as c:
        return pd.read_sql_query("SELECT * FROM live_trades ORDER BY entry_date DESC", c)

def close_trade(trade_id, exit_date, exit_price):
    with conn() as c:
        c.execute("UPDATE live_trades SET exit_date=?, exit_price=?, status='CLOSED' WHERE id=? AND status='OPEN'",
                  (str(exit_date), float(exit_price), int(trade_id)))
