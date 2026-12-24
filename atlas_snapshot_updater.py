"""
ATLAS TERMINAL — Free Server-Side Snapshot Updater (Zero Paid API Keys)
Requires: pip install yfinance
Usage: python atlas_snapshot_updater.py
Output: atlas_snapshot.json (commit/serve via GitHub Pages or raw URL)
"""
import json
from datetime import datetime, timezone
import yfinance as yf

COMMODITIES = [
    ("XAU",   "Gold",        "GC=F",  "USD/oz"),
    ("XAG",   "Silver",      "SI=F",  "USD/oz"),
    ("XPT",   "Platinum",    "PL=F",  "USD/oz"),
    ("XPD",   "Palladium",   "PA=F",  "USD/oz"),
    ("WTI",   "WTI Crude",   "CL=F",  "USD/bbl"),
    ("BRENT", "Brent Crude", "BZ=F",  "USD/bbl"),
    ("NG",    "Nat Gas",     "NG=F",  "USD/MMBtu"),
    ("HG",    "Copper",      "HG=F",  "USD/lb"),
]

INDICES = [
    ("SPX",  "S&P 500",      "^GSPC"),
    ("NDX",  "Nasdaq-100",   "^NDX"),
    ("DJI",  "Dow Jones",    "^DJI"),
    ("IXIC", "Nasdaq Comp.", "^IXIC"),
    ("RUT",  "Russell 2000", "^RUT"),
    ("VIX",  "CBOE VIX",     "^VIX"),
]

MACRO_SYMS = {
    "DXY":   "DX-Y.NYB",
    "US10Y": "^TNX",
    "US30Y": "^TYX",
    "US5Y":  "^FVX",
}

def fetch_quote(ticker):
    try:
        hist = yf.Ticker(ticker).history(period="5d", interval="1d")
        if hist is None or hist.empty:
            return None, None
        last = float(hist["Close"].iloc[-1])
        prev = float(hist["Close"].iloc[-2]) if len(hist) >= 2 else last
        pct = ((last - prev) / prev * 100.0) if prev else 0.0
        return round(last, 2), round(pct, 2)
    except Exception as e:
        print(f"[WARN] {ticker}: {e}")
        return None, None

def main():
    now = datetime.now(timezone.utc)
    out = {
        "schema": "atlas_snapshot_v1",
        "generated_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "label": f"AUTO SNAP {now.strftime('%d %b %Y %H:%M UTC').upper()}",
        "sources": ["yfinance (server-side, free public delayed feed)"],
        "commodities": [],
        "us_indices": [],
        "macro": {},
    }

    for sym, name, yf_sym, unit in COMMODITIES:
        val, pct = fetch_quote(yf_sym)
        if val is not None:
            out["commodities"].append({"symbol": sym, "name": name, "value": val, "pct": pct, "unit": unit})

    for sym, name, yf_sym in INDICES:
        val, pct = fetch_quote(yf_sym)
        if val is not None:
            out["us_indices"].append({"symbol": sym, "name": name, "value": val, "pct": pct})

    for key, yf_sym in MACRO_SYMS.items():
        val, pct = fetch_quote(yf_sym)
        if val is not None:
            out["macro"][key] = val
            out["macro"][f"{key}_pct"] = pct

    with open("atlas_snapshot.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print(f"[OK] Saved atlas_snapshot.json ({len(out['commodities'])} cmdty, {len(out['us_indices'])} idx)")

if __name__ == "__main__":
    main()
