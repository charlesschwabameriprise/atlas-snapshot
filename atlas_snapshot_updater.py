"""
ATLAS TERMINAL v35.0 — MEGA Free Server-Side Snapshot Updater
Pulls: Commodities, US & Global Indices, Top US Stocks & ETFs, Forex,
       Macro Yields, Crypto Top 10, and Live Public RSS Market News.
Zero paid API keys. Runs free on GitHub Actions every 30 min (Mon-Fri).
Requires: pip install yfinance
"""
import json
import urllib.request
import xml.etree.ElementTree as ET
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
    ("ZC",    "Corn",        "ZC=F",  "USd/bu"),
    ("ZW",    "Wheat",       "ZW=F",  "USd/bu"),
    ("ZS",    "Soybeans",    "ZS=F",  "USd/bu"),
    ("KC",    "Coffee",      "KC=F",  "USd/lb"),
]

US_INDICES = [
    ("SPX",  "S&P 500",      "^GSPC"),
    ("NDX",  "Nasdaq-100",   "^NDX"),
    ("DJI",  "Dow Jones",    "^DJI"),
    ("IXIC", "Nasdaq Comp.", "^IXIC"),
    ("RUT",  "Russell 2000", "^RUT"),
    ("VIX",  "CBOE VIX",     "^VIX"),
]

GLOBAL_INDICES = [
    ("JP", "Nikkei 225",   "^N225"),
    ("HK", "Hang Seng",    "^HSI"),
    ("UK", "FTSE 100",     "^FTSE"),
    ("DE", "DAX 40",       "^GDAXI"),
    ("FR", "CAC 40",       "^FCHI"),
    ("ID", "IHSG IDX",     "^JKSE"),
    ("SG", "STI",          "^STI"),
    ("KR", "KOSPI",        "^KS11"),
]

STOCKS_ETFS = [
    ("NVDA",  "NVIDIA"), ("AAPL", "Apple"), ("MSFT", "Microsoft"),
    ("AMZN",  "Amazon"), ("GOOGL", "Alphabet"), ("META", "Meta"),
    ("TSLA",  "Tesla"), ("AVGO", "Broadcom"), ("TSM", "TSMC ADR"),
    ("AMD",   "AMD"), ("INTC", "Intel"), ("PLTR", "Palantir"),
    ("JPM",   "JPMorgan"), ("BRK-B", "Berkshire"), ("V", "Visa"),
    ("XOM",   "ExxonMobil"), ("LLY", "Eli Lilly"), ("SPY", "SPDR S&P500"),
    ("QQQ",   "Invesco QQQ"), ("IWM", "Russell ETF"), ("TLT", "20Y+ Treasury"),
    ("GLD",   "Gold ETF"), ("SLV", "Silver ETF"), ("HYG", "High Yield"),
]

FOREX = [
    ("EURUSD", "EUR/USD", "EURUSD=X"),
    ("GBPUSD", "GBP/USD", "GBPUSD=X"),
    ("USDJPY", "USD/JPY", "JPY=X"),
    ("USDCHF", "USD/CHF", "CHF=X"),
    ("AUDUSD", "AUD/USD", "AUDUSD=X"),
    ("USDCAD", "USD/CAD", "CAD=X"),
    ("USDCNY", "USD/CNY", "CNY=X"),
    ("USDIDR", "USD/IDR", "IDR=X"),
    ("USDSGD", "USD/SGD", "SGD=X"),
    ("DXY",    "US Dollar", "DX-Y.NYB"),
]

MACRO_SYMS = {
    "US13W": "^IRX",
    "US5Y":  "^FVX",
    "US10Y": "^TNX",
    "US30Y": "^TYX",
    "DXY":   "DX-Y.NYB",
}

CRYPTO = [
    ("BTC",  "Bitcoin",   "BTC-USD"),
    ("ETH",  "Ethereum",  "ETH-USD"),
    ("SOL",  "Solana",    "SOL-USD"),
    ("BNB",  "BNB",       "BNB-USD"),
    ("XRP",  "XRP",       "XRP-USD"),
    ("ADA",  "Cardano",   "ADA-USD"),
    ("DOGE", "Dogecoin",  "DOGE-USD"),
    ("AVAX", "Avalanche", "AVAX-USD"),
    ("LINK", "Chainlink", "LINK-USD"),
    ("DOT",  "Polkadot",  "DOT-USD"),
]

RSS_FEEDS = [
    ("CNBC", "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=10000664"),
    ("YF",   "https://feeds.finance.yahoo.com/rss/2.0/headline?s=^GSPC,BTC-USD,NVDA&region=US&lang=en-US"),
]

def fetch_batch(yf_symbols):
    result = {}
    try:
        df = yf.download(
            tickers=yf_symbols, period="5d", interval="1d",
            group_by="ticker", progress=False, threads=True,
        )
        for sym in yf_symbols:
            try:
                sub = df[sym] if len(yf_symbols) > 1 else df
                close = sub["Close"].dropna()
                if len(close) == 0:
                    continue
                last = float(close.iloc[-1])
                prev = float(close.iloc[-2]) if len(close) >= 2 else last
                pct = ((last - prev) / prev * 100.0) if prev else 0.0
                result[sym] = (round(last, 4 if last < 10 else 2), round(pct, 2))
            except Exception:
                continue
    except Exception as e:
        print(f"[WARN] batch download error: {e}")
    return result

def fetch_rss_news(max_items=15):
    items = []
    for src, url in RSS_FEEDS:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = resp.read()
            root = ET.fromstring(data)
            for item in root.findall(".//item")[:8]:
                title = (item.findtext("title") or "").strip()
                link = (item.findtext("link") or "").strip()
                pub = (item.findtext("pubDate") or "").strip()
                if title:
                    items.append({"source": src, "title": title, "link": link, "pubDate": pub})
        except Exception as e:
            print(f"[WARN] RSS {src}: {e}")
    return items[:max_items]

def main():
    now = datetime.now(timezone.utc)
    all_syms = list(dict.fromkeys(
        [x[2] for x in COMMODITIES] + [x[2] for x in US_INDICES] +
        [x[2] for x in GLOBAL_INDICES] + [x[0] for x in STOCKS_ETFS] +
        [x[2] for x in FOREX] + list(MACRO_SYMS.values()) +
        [x[2] for x in CRYPTO]
    ))
    quotes = fetch_batch(all_syms)
    out = {
        "schema": "atlas_snapshot_v2",
        "generated_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "label": f"MEGA SNAP {now.strftime('%d %b %Y %H:%M UTC').upper()}",
        "sources": ["yfinance (server-side delayed feed)", "CNBC / Yahoo Finance RSS"],
        "commodities": [], "us_indices": [], "global_indices": [],
        "stocks": [], "forex": [], "macro": {}, "crypto": [],
        "news": fetch_rss_news(15),
    }
    for sym, name, yfs, unit in COMMODITIES:
        if yfs in quotes:
            val, pct = quotes[yfs]
            out["commodities"].append({"symbol": sym, "name": name, "value": val, "pct": pct, "unit": unit})
    for sym, name, yfs in US_INDICES:
        if yfs in quotes:
            val, pct = quotes[yfs]
            out["us_indices"].append({"symbol": sym, "name": name, "value": val, "pct": pct})
    for reg, name, yfs in GLOBAL_INDICES:
        if yfs in quotes:
            val, pct = quotes[yfs]
            out["global_indices"].append({"region": reg, "name": name, "value": val, "pct": pct})
    for sym, name in STOCKS_ETFS:
        if sym in quotes:
            val, pct = quotes[sym]
            out["stocks"].append({"symbol": sym, "name": name, "value": val, "pct": pct})
    for sym, name, yfs in FOREX:
        if yfs in quotes:
            val, pct = quotes[yfs]
            out["forex"].append({"pair": sym, "name": name, "value": val, "pct": pct})
    for key, yfs in MACRO_SYMS.items():
        if yfs in quotes:
            val, pct = quotes[yfs]
            out["macro"][key] = val
            out["macro"][f"{key}_pct"] = pct
    for sym, name, yfs in CRYPTO:
        if yfs in quotes:
            val, pct = quotes[yfs]
            out["crypto"].append({"symbol": sym, "name": name, "value": val, "pct": pct})

    with open("atlas_snapshot.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print(f"[OK] Saved MEGA atlas_snapshot.json")

if __name__ == "__main__":
    main()
