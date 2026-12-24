"""
ATLAS TERMINAL v38.0 — INSTITUTIONAL FREE DATA PIPELINE (GITHUB ACTIONS)
Zero paid API keys. Runs free on GitHub Actions every 30 min (Mon-Fri).

Pulls & computes:
  - 6 US Indices + 10 Global Indices
  - 11 S&P 500 Sector ETFs (XLK, XLF, XLI, XLE, XLV, XLY, XLP, XLU, XLB, XLC, XLRE)
  - 24 US Mega-Cap Stocks & Liquid ETFs
  - 12 Commodities (Gold, Silver, WTI, Brent, NatGas, Copper, Grains, Coffee)
  - 10 FX Pairs (incl. USDIDR, USDSGD, DXY)
  - 5 Macro Benchmarks (US13W, US5Y, US10Y, US30Y, DXY) + 10Y-13W Curve Spread
  - 12 Crypto Assets (BTC..UNI)
  - Real 30D Closing Sparklines for every instrument
  - Real Server-Side Quant Metrics (pct_5d, pct_30d, rsi_14, vol_30d, pos_30d)
  - Real 30D Pearson Cross-Asset Correlation Matrix (SPX, NDX, BTC, ETH, XAU, WTI, US10Y, DXY, NVDA, USDIDR)
  - Real Crypto Fear & Greed Index + 30D History (api.alternative.me)
  - Live Market Breadth & Regime Score (computed from snapshot)
  - 20 Live Public RSS Market Headlines (CNBC + Yahoo Finance)

Requires: pip install yfinance
"""

import json
import math
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
import yfinance as yf

COMMODITIES = [
    ("XAU",   "Gold",        "GC=F", "USD/oz"),
    ("XAG",   "Silver",      "SI=F", "USD/oz"),
    ("XPT",   "Platinum",    "PL=F", "USD/oz"),
    ("XPD",   "Palladium",   "PA=F", "USD/oz"),
    ("WTI",   "WTI Crude",   "CL=F", "USD/bbl"),
    ("BRENT", "Brent Crude", "BZ=F", "USD/bbl"),
    ("NG",    "Nat Gas",     "NG=F", "USD/MMBtu"),
    ("HG",    "Copper",      "HG=F", "USD/lb"),
    ("ZC",    "Corn",        "ZC=F", "USd/bu"),
    ("ZW",    "Wheat",       "ZW=F", "USd/bu"),
    ("ZS",    "Soybeans",    "ZS=F", "USd/bu"),
    ("KC",    "Coffee",      "KC=F", "USd/lb"),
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
    ("ID", "IHSG (IDX)",   "^JKSE"),
    ("SG", "STI Singapore","^STI"),
    ("KR", "KOSPI",        "^KS11"),
    ("IN", "Nifty 50",     "^NSEI"),
    ("AU", "ASX 200",      "^AXJO"),
]

SECTOR_ETFS = [
    ("XLK",  "Info Tech",      "XLK"),
    ("XLF",  "Financials",     "XLF"),
    ("XLI",  "Industrials",    "XLI"),
    ("XLE",  "Energy",         "XLE"),
    ("XLV",  "Health Care",    "XLV"),
    ("XLY",  "Cons. Discret.", "XLY"),
    ("XLP",  "Cons. Staples",  "XLP"),
    ("XLU",  "Utilities",      "XLU"),
    ("XLB",  "Materials",      "XLB"),
    ("XLC",  "Comm. Services", "XLC"),
    ("XLRE", "Real Estate",    "XLRE"),
]

STOCKS = [
    ("NVDA",  "NVIDIA",           "NVDA"),
    ("AAPL",  "Apple",            "AAPL"),
    ("MSFT",  "Microsoft",        "MSFT"),
    ("AMZN",  "Amazon",           "AMZN"),
    ("GOOGL", "Alphabet",         "GOOGL"),
    ("META",  "Meta Platforms",   "META"),
    ("TSLA",  "Tesla",            "TSLA"),
    ("AVGO",  "Broadcom",         "AVGO"),
    ("TSM",   "TSMC",             "TSM"),
    ("AMD",   "AMD",              "AMD"),
    ("INTC",  "Intel",            "INTC"),
    ("PLTR",  "Palantir",         "PLTR"),
    ("JPM",   "JPMorgan Chase",   "JPM"),
    ("BRK-B", "Berkshire Hath.",  "BRK-B"),
    ("V",     "Visa",             "V"),
    ("XOM",   "ExxonMobil",       "XOM"),
    ("LLY",   "Eli Lilly",        "LLY"),
    ("SPY",   "SPDR S&P 500",     "SPY"),
    ("QQQ",   "Invesco QQQ",      "QQQ"),
    ("IWM",   "iShares R2000",    "IWM"),
    ("TLT",   "iShares 20Y UST",  "TLT"),
    ("GLD",   "SPDR Gold Shares", "GLD"),
    ("SLV",   "iShares Silver",   "SLV"),
    ("HYG",   "iShares HighYld",  "HYG"),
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
    ("DXY",    "US Dollar Idx", "DX-Y.NYB"),
]

MACRO = [
    ("US13W", "US 3M T-Bill",  "^IRX"),
    ("US5Y",  "US 5Y Yield",   "^FVX"),
    ("US10Y", "US 10Y Yield",  "^TNX"),
    ("US30Y", "US 30Y Yield",  "^TYX"),
    ("DXY",   "DXY Index",     "DX-Y.NYB"),
]

CRYPTO = [
    ("BTC",  "Bitcoin",    "BTC-USD"),
    ("ETH",  "Ethereum",   "ETH-USD"),
    ("SOL",  "Solana",     "SOL-USD"),
    ("BNB",  "BNB",        "BNB-USD"),
    ("XRP",  "XRP",        "XRP-USD"),
    ("ADA",  "Cardano",    "ADA-USD"),
    ("DOGE", "Dogecoin",   "DOGE-USD"),
    ("AVAX", "Avalanche",  "AVAX-USD"),
    ("LINK", "Chainlink",  "LINK-USD"),
    ("DOT",  "Polkadot",   "DOT-USD"),
    ("LTC",  "Litecoin",   "LTC-USD"),
    ("UNI",  "Uniswap",    "UNI7083-USD"),
]

CORR_CORE = ["SPX", "NDX", "BTC", "ETH", "XAU", "WTI", "US10Y", "DXY", "NVDA", "USDIDR"]

RSS_FEEDS = [
    ("CNBC", "https://www.cnbc.com/id/100003114/device/rss/rss.html"),
    ("YF",   "https://feeds.finance.yahoo.com/rss/2.0/headline?s=^GSPC,BTC-USD,NVDA,GC=F&region=US&lang=en-US"),
    ("MW",   "https://feeds.content.dowjones.io/public/rss/mw_topstories"),
]


def smart_round(val):
    if val is None or not math.isfinite(val):
        return None
    av = abs(val)
    if av >= 1000:
        return round(val, 2)
    if av >= 10:
        return round(val, 3)
    if av >= 1:
        return round(val, 4)
    return round(val, 5)


def calc_rsi_14(closes):
    if len(closes) < 15:
        return None
    gains, losses = [], []
    for i in range(1, len(closes)):
        d = closes[i] - closes[i - 1]
        gains.append(max(d, 0.0))
        losses.append(max(-d, 0.0))
    avg_g = sum(gains[:14]) / 14.0
    avg_l = sum(losses[:14]) / 14.0
    for i in range(14, len(gains)):
        avg_g = (avg_g * 13 + gains[i]) / 14.0
        avg_l = (avg_l * 13 + losses[i]) / 14.0
    if avg_l == 0:
        return 100.0
    rs = avg_g / avg_l
    return round(100.0 - (100.0 / (1.0 + rs)), 1)


def calc_vol_30d(closes):
    if len(closes) < 10:
        return None
    window = closes[-31:]
    rets = []
    for i in range(1, len(window)):
        if window[i - 1] > 0 and window[i] > 0:
            rets.append(math.log(window[i] / window[i - 1]))
    if len(rets) < 5:
        return None
    mean = sum(rets) / len(rets)
    var = sum((r - mean) ** 2 for r in rets) / max(len(rets) - 1, 1)
    return round(math.sqrt(var) * math.sqrt(252) * 100.0, 2)


def pearson_corr(xs, ys):
    n = min(len(xs), len(ys))
    if n < 6:
        return None
    rx, ry = [], []
    for i in range(1, n):
        if xs[i - 1] > 0 and xs[i] > 0 and ys[i - 1] > 0 and ys[i] > 0:
            rx.append(math.log(xs[i] / xs[i - 1]))
            ry.append(math.log(ys[i] / ys[i - 1]))
    m = len(rx)
    if m < 5:
        return None
    mx = sum(rx) / m
    my = sum(ry) / m
    num = sum((rx[i] - mx) * (ry[i] - my) for i in range(m))
    dx = sum((rx[i] - mx) ** 2 for i in range(m))
    dy = sum((ry[i] - my) ** 2 for i in range(m))
    denom = math.sqrt(dx * dy)
    if denom == 0:
        return 0.0
    return round(num / denom, 2)


def fetch_series(ticker, period="3mo"):
    try:
        hist = yf.Ticker(ticker).history(period=period, interval="1d", auto_adjust=False)
        if hist is None or hist.empty:
            return None
        closes = [float(x) for x in hist["Close"].dropna().tolist()]
        if not closes:
            return None
        last = closes[-1]
        prev = closes[-2] if len(closes) >= 2 else last
        c5 = closes[-6] if len(closes) >= 6 else closes[0]
        c30 = closes[-22] if len(closes) >= 22 else closes[0]

        pct_1d = round((last - prev) / prev * 100.0, 2) if prev else 0.0
        pct_5d = round((last - c5) / c5 * 100.0, 2) if c5 else 0.0
        pct_30d = round((last - c30) / c30 * 100.0, 2) if c30 else 0.0

        tail30 = closes[-30:]
        hi30 = max(tail30)
        lo30 = min(tail30)
        pos30 = round((last - lo30) / (hi30 - lo30) * 100.0, 1) if hi30 > lo30 else 50.0

        return {
            "value": smart_round(last),
            "pct": pct_1d,
            "pct_5d": pct_5d,
            "pct_30d": pct_30d,
            "rsi_14": calc_rsi_14(closes),
            "vol_30d": calc_vol_30d(closes),
            "high_30d": smart_round(hi30),
            "low_30d": smart_round(lo30),
            "pos_30d": pos30,
            "sparkline": [smart_round(x) for x in tail30],
            "_raw": tail30,
        }
    except Exception as e:
        print(f"WARN {ticker}: {e}")
        return None


def fetch_fng():
    try:
        req = urllib.request.Request(
            "https://api.alternative.me/fng/?limit=30&format=json",
            headers={"User-Agent": "Mozilla/5.0 ATLAS-Terminal/38.0"},
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        data = payload.get("data") or []
        if not data:
            return None, []
        latest = data[0]
        cur = {
            "value": int(latest["value"]),
            "classification": str(latest.get("value_classification", "")),
            "timestamp": str(latest.get("timestamp", "")),
            "source": "alternative.me",
        }
        hist = []
        for row in reversed(data):
            try:
                hist.append({"v": int(row["value"]), "lbl": str(row.get("value_classification", ""))})
            except Exception:
                pass
        return cur, hist
    except Exception as e:
        print(f"WARN FNG: {e}")
        return None, []


def fetch_rss_news(max_total=20):
    items = []
    seen = set()
    for src, url in RSS_FEEDS:
        if len(items) >= max_total:
            break
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 ATLAS-Terminal/38.0"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                xml_data = resp.read()
            root = ET.fromstring(xml_data)
            for node in root.findall(".//item")[:8]:
                if len(items) >= max_total:
                    break
                title = (node.findtext("title") or "").strip()
                link = (node.findtext("link") or "").strip()
                pub = (node.findtext("pubDate") or "").strip()
                key = title.lower()[:60]
                if title and key not in seen:
                    seen.add(key)
                    items.append({"source": src, "title": title, "link": link, "pub": pub})
        except Exception as e:
            print(f"WARN RSS {src}: {e}")
    return items


def build_group(defs, key_name, raw_store, extra_fn=None):
    out = []
    for row in defs:
        code, name, ticker = row[0], row[1], row[2]
        q = fetch_series(ticker)
        if not q:
            continue
        raw_store[code] = q.pop("_raw", [])
        item = {key_name: code, "name": name, **q}
        if key_name == "symbol" and len(row) > 3:
            item["unit"] = row[3]
        if extra_fn:
            extra_fn(item, code, name, row)
        out.append(item)
    return out


def main():
    raw_store = {}
    snap = {
        "schema_version": "38.0",
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "label": "MEGA SNAP v38 " + datetime.now(timezone.utc).strftime("%d %b %Y %H:%M UTC").upper(),
        "source": "yfinance + alternative.me + public RSS (GitHub Actions Free)",
        "commodities": [],
        "us_indices": [],
        "global_indices": [],
        "sector_etfs": [],
        "stocks": [],
        "forex": [],
        "crypto": [],
        "macro": {},
        "fng": None,
        "fng_30d": [],
        "corr_matrix": {},
        "breadth": {},
        "news": [],
    }

    snap["commodities"] = build_group(COMMODITIES, "symbol", raw_store)
    snap["us_indices"] = build_group(US_INDICES, "symbol", raw_store)
    snap["global_indices"] = build_group(GLOBAL_INDICES, "region", raw_store)
    snap["sector_etfs"] = build_group(
        SECTOR_ETFS,
        "sym",
        raw_store,
        extra_fn=lambda it, c, n, r: it.update({"symbol": c}),
    )
    snap["stocks"] = build_group(STOCKS, "symbol", raw_store)
    snap["forex"] = build_group(FOREX, "pair", raw_store)
    snap["crypto"] = build_group(CRYPTO, "symbol", raw_store)

    # Macro yields & curve spread
    for sym, _name, yf_sym in MACRO:
        q = fetch_series(yf_sym)
        if q:
            raw_store[sym] = q.pop("_raw", [])
            snap["macro"][sym] = q["value"]
            snap["macro"][sym + "_pct"] = q["pct"]
            snap["macro"][sym + "_sparkline"] = q["sparkline"]

    if "US10Y" in snap["macro"] and "US13W" in snap["macro"]:
        snap["macro"]["SPREAD_10Y_3M"] = round(snap["macro"]["US10Y"] - snap["macro"]["US13W"], 2)
    if "US30Y" in snap["macro"] and "US5Y" in snap["macro"]:
        snap["macro"]["SPREAD_30Y_5Y"] = round(snap["macro"]["US30Y"] - snap["macro"]["US5Y"], 2)

    # Real Fear & Greed Index (30D)
    fng_cur, fng_hist = fetch_fng()
    snap["fng"] = fng_cur
    snap["fng_30d"] = fng_hist

    # Real 30D Cross-Asset Correlation Matrix
    core_present = [c for c in CORR_CORE if len(raw_store.get(c, [])) >= 10]
    corr = {}
    for a in core_present:
        corr[a] = {}
        for b in core_present:
            corr[a][b] = 1.0 if a == b else pearson_corr(raw_store[a], raw_store[b])
    snap["corr_matrix"] = {"labels": core_present, "matrix": corr}

    # Real Market Breadth & Risk-On Composite
    sec_adv = sum(1 for x in snap["sector_etfs"] if (x.get("pct") or 0) > 0)
    sec_tot = len(snap["sector_etfs"])
    stk_adv = sum(1 for x in snap["stocks"] if (x.get("pct") or 0) > 0)
    stk_tot = len(snap["stocks"])
    rsis = [x["rsi_14"] for x in (snap["sector_etfs"] + snap["stocks"]) if x.get("rsi_14") is not None]
    avg_rsi = round(sum(rsis) / len(rsis), 1) if rsis else 50.0
    sec_sorted = sorted(snap["sector_etfs"], key=lambda x: x.get("pct") or 0, reverse=True)

    breadth_pct = (stk_adv / stk_tot * 100.0) if stk_tot else 50.0
    fng_val = fng_cur["value"] if fng_cur else 50
    risk_score = round(0.40 * breadth_pct + 0.35 * avg_rsi + 0.25 * fng_val, 1)

    snap["breadth"] = {
        "sector_adv": sec_adv,
        "sector_dec": max(sec_tot - sec_adv, 0),
        "stock_adv": stk_adv,
        "stock_dec": max(stk_tot - stk_adv, 0),
        "avg_rsi_14": avg_rsi,
        "top_sector": f"{sec_sorted[0]['sym']} ({sec_sorted[0]['pct']:+.2f}%)" if sec_sorted else "—",
        "lag_sector": f"{sec_sorted[-1]['sym']} ({sec_sorted[-1]['pct']:+.2f}%)" if sec_sorted else "—",
        "risk_score": risk_score,
        "regime": "RISK-ON" if risk_score >= 60 else ("RISK-OFF" if risk_score <= 40 else "NEUTRAL"),
    }

    # Live RSS News
    snap["news"] = fetch_rss_news(20)

    total_items = (
        len(snap["commodities"]) + len(snap["us_indices"]) + len(snap["global_indices"])
        + len(snap["sector_etfs"]) + len(snap["stocks"]) + len(snap["forex"])
        + len(snap["crypto"]) + len(snap["news"]) + (1 if fng_cur else 0)
    )
    snap["total_items"] = total_items

    with open("atlas_snapshot.json", "w", encoding="utf-8") as f:
        json.dump(snap, f, separators=(",", ":"))

    print(
        f"OK v38.0: {total_items} items | sectors={sec_tot} | corr={len(core_present)}x{len(core_present)} "
        f"| fng={fng_cur['value'] if fng_cur else 'N/A'} | risk={risk_score} ({snap['breadth']['regime']})"
    )


if __name__ == "__main__":
    main()
