"""Stage 3 risk planning and journal analytics helpers."""
import math
import pandas as pd

def trade_plan(reference_price, atr, capital, risk_pct=1.0, atr_multiple=2.0):
    reference_price, atr, capital = float(reference_price), float(atr), float(capital)
    if min(reference_price, atr, capital) <= 0:
        return None
    risk_per_share = atr * atr_multiple
    budget = capital * risk_pct / 100.0
    qty = max(0, min(math.floor(budget / risk_per_share), math.floor(capital / reference_price)))
    stop = reference_price - risk_per_share
    if qty < 1 or stop <= 0:
        return None
    return {"reference_price": reference_price, "stop_loss": stop,
            "target_1": reference_price + risk_per_share,
            "target_2": reference_price + 2 * risk_per_share,
            "quantity": qty, "position_value": qty * reference_price,
            "planned_risk": qty * risk_per_share, "risk_budget": budget}

def journal_analytics(trades):
    if trades is None or trades.empty:
        return pd.DataFrame(), {"closed_trades":0,"open_trades":0,"realized_pnl":0.0,"win_rate_pct":0.0}
    x=trades.copy()
    closed=x[x.status.astype(str).str.upper()=="CLOSED"].copy()
    if not closed.empty:
        direction=closed.side.astype(str).str.upper().map({"BUY":1,"SELL":-1}).fillna(1)
        closed["gross_pnl"]=(closed.exit_price-closed.entry_price)*closed.quantity*direction
        closed["return_pct"]=closed.gross_pnl/(closed.entry_price*closed.quantity)*100
    else:
        closed["gross_pnl"]=pd.Series(dtype=float)
        closed["return_pct"]=pd.Series(dtype=float)
    return closed, {"closed_trades":int(len(closed)),
                    "open_trades":int((x.status.astype(str).str.upper()=="OPEN").sum()),
                    "realized_pnl":float(closed.gross_pnl.sum()) if len(closed) else 0.0,
                    "win_rate_pct":float((closed.gross_pnl>0).mean()*100) if len(closed) else 0.0}
