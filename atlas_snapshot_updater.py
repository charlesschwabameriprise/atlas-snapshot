"""
ATLAS TERMINAL v40.0 — INSTITUTIONAL FREE DATA ENGINE (GITHUB ACTIONS)
Zero paid API keys. Runs free on GitHub Actions every 30 min (Mon-Fri).

v40.0 Major Upgrades:
  1. Full 1-Year Daily OHLC history -> real SMA-50, SMA-200, Golden/Death Cross,
     52W High/Low, 52W Drawdown %, vol_30d, vol_90d, pct_5d/30d/90d/YTD, RSI-14,
     compact 30D sparkline + 90D downsampled curve (spark_90d).
  2. Real US Equity Fundamentals via yfinance .info (guarded, zero crash on missing):
     pe_ttm, pe_fwd, pb, mcap_b, div_yield_pct, beta, rev_growth_pct,
     gross_margin_pct, op_margin_pct, fcf_b, debt_eq, target_px, upside_pct,
     rating, sector.
  3. Real Sector Rotation Graph (RRG) coordinates for all 11 S&P 500 Sector ETFs
     relative to SPX (rs_ratio, rs_mom, quadrant, trailing tail).
  4. Real US Treasury Yield Curve Shift (Today vs 1M vs 3M vs 1Y Ago + bps deltas).
  5. Public Binance Futures Funding Rate & Mark Price (no API key).
  6. Real 30D Pearson Cross-Asset Correlation Matrix (10x10).
  7. Real Crypto Fear & Greed Index + 30D history (api.alternative.me).
  8. Market Breadth & Risk-On/Risk-Off Composite Regime Score.
  9. 20 Live Public RSS Market Headlines (CNBC + Yahoo Finance + MarketWatch).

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
    ("JP", "Nikkei 225",    "^N225"),
    ("HK", "Hang Seng",     "^HSI"),
    ("UK", "FTSE 100",      "^FTSE"),
    ("DE", "DAX 40",        "^GDAXI"),
    ("FR", "CAC 40",        "^FCHI"),
    ("ID", "IHSG (IDX)",    "^JKSE"),
    ("SG", "STI Singapore", "^STI"),
    ("KR", "KOSPI",         "^KS11"),
    ("IN", "Nifty 50",      "^NSEI"),
    ("AU", "ASX 200",       "^AXJO"),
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
    ("EURUSD", "EUR/USD",       "EURUSD=X"),
    ("GBPUSD", "GBP/USD",       "GBPUSD=X"),
    ("USDJPY", "USD/JPY",       "JPY=X"),
    ("USDCHF", "USD/CHF",       "CHF=X"),
    ("AUDUSD", "AUD/USD",       "AUDUSD=X"),
    ("USDCAD", "USD/CAD",       "CAD=X"),
    ("USDCNY", "USD/CNY",       "CNY=X"),
    ("USDIDR", "USD/IDR",       "IDR=X"),
    ("USDSGD", "USD/SGD",       "SGD=X"),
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


def safe_float(v, digits=2):
    try:
        x = float(v)
        if not math.isfinite(x):
            return None
        return round(x, digits)
    except Exception:
        return None


def smart_round(val):
    if val is None:
        return None
    try:
        val = float(val)
    except Exception:
        return None
    if not math.isfinite(val):
        return None
    av = abs(val)
    if av >= 1000:
        return round(val, 2)
    if av >= 10:
        return round(val, 3)
    if av >= 1:
        return round(val, 4)
    return round(val, 5)


def downsample(arr, target=45):
    if not arr:
        return []
    if len(arr) <= target:
        return [smart_round(x) for x in arr]
    step = (len(arr) - 1) / (target - 1)
    return [smart_round(arr[int(round(i * step))]) for i in range(target)]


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


def calc_vol(closes, window_n=30):
    if len(closes) < 10:
        return None
    window = closes[-(window_n + 1):]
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


def pct_chg(cur, ref):
    if cur is None or ref is None or ref == 0:
        return None
    return round((cur - ref) / ref * 100.0, 2)


def compute_rrg(sec_closes, spx_closes):
    """Compute real Relative Rotation Graph (RS-Ratio & RS-Momentum) vs SPX."""
    n = min(len(sec_closes), len(spx_closes))
    if n < 40:
        return None
    s = sec_closes[-n:]
    b = spx_closes[-n:]
    rs = [s[i] / b[i] if b[i] else 0 for i in range(n)]
    win = min(30, n - 5)
    # RS-Ratio series (normalized to ~100)
    rs_ratio_series = []
    for i in range(win, n):
        seg = rs[i - win:i + 1]
        mu = sum(seg) / len(seg)
        rs_ratio_series.append((rs[i] / mu * 100.0) if mu else 100.0)
    if len(rs_ratio_series) < 6:
        return None
    # RS-Momentum = rate of change of RS-Ratio centered at 100
    rs_mom_series = []
    for i in range(5, len(rs_ratio_series)):
        prev = rs_ratio_series[i - 5]
        rs_mom_series.append((rs_ratio_series[i] / prev * 100.0) if prev else 100.0)
    if not rs_mom_series:
        return None
    rx = round(rs_ratio_series[-1], 2)
    ry = round(rs_mom_series[-1], 2)
    if rx >= 100 and ry >= 100:
        quad = "LEADING"
    elif rx >= 100 and ry < 100:
        quad = "WEAKENING"
    elif rx < 100 and ry < 100:
        quad = "LAGGING"
    else:
        quad = "IMPROVING"
    tail_len = min(4, len(rs_mom_series))
    tail = [
        [round(rs_ratio_series[-tail_len + i], 2), round(rs_mom_series[-tail_len + i], 2)]
        for i in range(tail_len)
    ]
    return {"rs_ratio": rx, "rs_mom": ry, "quadrant": quad, "tail": tail}


def more_fundamentals(info, cur):
    """Tambahan: short interest, kepemilikan, likuiditas, dividen, dan laba. Yang tidak ada dibiarkan kosong."""
    def pct(k):
        v = info.get(k)
        return round(v * 100.0, 2) if isinstance(v, (int, float)) and math.isfinite(v) else None

    def bil(k):
        v = info.get(k)
        return round(v / 1e9, 2) if isinstance(v, (int, float)) and math.isfinite(v) else None

    vol = info.get("averageVolume")
    return {
        "eps_ttm": safe_float(info.get("trailingEps"), 2),
        "eps_fwd": safe_float(info.get("forwardEps"), 2),
        "ev_ebitda": safe_float(info.get("enterpriseToEbitda"), 1),
        "rev_b": bil("totalRevenue"),
        "ni_b": bil("netIncomeToCommon"),
        "roe_pct": pct("returnOnEquity"),
        "roa_pct": pct("returnOnAssets"),
        "net_margin_pct": pct("profitMargins"),
        "payout_pct": pct("payoutRatio"),
        "short_float_pct": pct("shortPercentOfFloat"),
        "short_days": safe_float(info.get("shortRatio"), 1),
        "inst_own_pct": pct("heldPercentInstitutions"),
        "insider_own_pct": pct("heldPercentInsiders"),
        "analysts": info.get("numberOfAnalystOpinions"),
        "target_hi": safe_float(info.get("targetHighPrice"), 2),
        "target_lo": safe_float(info.get("targetLowPrice"), 2),
        "adv_m": round(vol * cur / 1e6, 1) if isinstance(vol, (int, float)) and cur else None,
        "cur": info.get("currency"),
    }


def fetch_fundamentals(tk_obj):
    out = {}
    try:
        info = tk_obj.info or {}
        mc = info.get("marketCap")
        fcf = info.get("freeCashflow")
        dy = info.get("dividendYield")
        rg = info.get("revenueGrowth")
        gm = info.get("grossMargins")
        om = info.get("operatingMargins")
        tpx = info.get("targetMeanPrice")
        cur = info.get("currentPrice") or info.get("regularMarketPrice")
        out = {
            "pe_ttm": safe_float(info.get("trailingPE"), 2),
            "pe_fwd": safe_float(info.get("forwardPE"), 2),
            "pb": safe_float(info.get("priceToBook"), 2),
            "mcap_b": round(mc / 1e9, 1) if isinstance(mc, (int, float)) and mc > 0 else None,
            "div_yield_pct": round(dy * 100.0, 2) if isinstance(dy, (int, float)) and 0 <= dy <= 0.25 else (safe_float(dy, 2) if isinstance(dy, (int, float)) else None),
            "beta": safe_float(info.get("beta"), 2),
            "rev_growth_pct": round(rg * 100.0, 1) if isinstance(rg, (int, float)) else None,
            "gross_margin_pct": round(gm * 100.0, 1) if isinstance(gm, (int, float)) else None,
            "op_margin_pct": round(om * 100.0, 1) if isinstance(om, (int, float)) else None,
            "fcf_b": round(fcf / 1e9, 2) if isinstance(fcf, (int, float)) else None,
            "debt_eq": safe_float(info.get("debtToEquity"), 1),
            "target_px": safe_float(tpx, 2),
            "upside_pct": pct_chg(tpx, cur) if (tpx and cur) else None,
            "rating": str(info.get("recommendationKey") or "").upper() or None,
            "sector": str(info.get("sector") or "") or None,
            **more_fundamentals(info, cur),
        }
    except Exception:
        pass
    return out


def rel_volume(hist):
    """Volume sesi terakhir dibanding rata-rata 20 sesi sebelumnya."""
    try:
        v = [float(x) for x in hist["Volume"].fillna(0).tolist()]
        base = [x for x in v[-21:-1] if x > 0]
        return round(v[-1] / (sum(base) / len(base)), 2) if len(base) >= 10 and v[-1] > 0 else None
    except Exception:
        return None


def ytd_change(hist, last):
    try:
        h = hist[hist["Close"].notna()]
        lalu = h[h.index.year < h.index[-1].year]
        return pct_chg(last, float(lalu["Close"].iloc[-1])) if len(lalu) else None
    except Exception:
        return None


def fetch_series(ticker, include_info=False):
    try:
        tk = yf.Ticker(ticker)
        hist = tk.history(period="1y", interval="1d", auto_adjust=False)
        if hist is None or hist.empty:
            return None
        closes = [float(x) for x in hist["Close"].dropna().tolist()]
        if not closes:
            return None
        last = closes[-1]
        prev = closes[-2] if len(closes) >= 2 else last
        c5 = closes[-6] if len(closes) >= 6 else closes[0]
        c30 = closes[-22] if len(closes) >= 22 else closes[0]
        c90 = closes[-64] if len(closes) >= 64 else closes[0]

        tail30 = closes[-30:]
        tail90 = closes[-90:]
        hi30, lo30 = max(tail30), min(tail30)
        hi52, lo52 = max(closes), min(closes)
        pos30 = round((last - lo30) / (hi30 - lo30) * 100.0, 1) if hi30 > lo30 else 50.0
        pos52 = round((last - lo52) / (hi52 - lo52) * 100.0, 1) if hi52 > lo52 else 50.0

        sma50 = sum(closes[-50:]) / 50.0 if len(closes) >= 50 else None
        sma200 = sum(closes[-200:]) / 200.0 if len(closes) >= 200 else None

        res = {
            "value": smart_round(last),
            "pct": pct_chg(last, prev),
            "pct_5d": pct_chg(last, c5),
            "pct_30d": pct_chg(last, c30),
            "pct_90d": pct_chg(last, c90),
            "pct_1y": pct_chg(last, closes[0]),
            "rsi_14": calc_rsi_14(closes),
            "vol_30d": calc_vol(closes, 30),
            "vol_90d": calc_vol(closes, 90),
            "high_30d": smart_round(hi30),
            "low_30d": smart_round(lo30),
            "pos_30d": pos30,
            "high_52w": smart_round(hi52),
            "low_52w": smart_round(lo52),
            "pos_52w": pos52,
            "dd_52w_pct": pct_chg(last, hi52),
            "sma_50": smart_round(sma50),
            "sma_200": smart_round(sma200),
            "vs_sma50_pct": pct_chg(last, sma50),
            "vs_sma200_pct": pct_chg(last, sma200),
            "rvol": rel_volume(hist),
            "ytd_pct": ytd_change(hist, last),
            "golden_cross": (sma50 > sma200) if (sma50 and sma200) else None,
            "sparkline": [smart_round(x) for x in tail30],
            "spark_90d": downsample(tail90, 45),
            "_raw": closes,
        }
        if include_info:
            res.update(fetch_fundamentals(tk))
        return res
    except Exception as e:
        print(f"WARN {ticker}: {e}")
        return None


def fetch_fng():
    try:
        req = urllib.request.Request(
            "https://api.alternative.me/fng/?limit=30&format=json",
            headers={"User-Agent": "Mozilla/5.0 ATLAS-Terminal/40.0"},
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


def fetch_binance_funding():
    """Fetch public Binance USD-M Futures funding rates (no API key)."""
    wanted = {"BTCUSDT": "BTC", "ETHUSDT": "ETH", "SOLUSDT": "SOL", "BNBUSDT": "BNB",
              "XRPUSDT": "XRP", "DOGEUSDT": "DOGE", "AVAXUSDT": "AVAX", "LINKUSDT": "LINK"}
    out = {}
    try:
        req = urllib.request.Request(
            "https://fapi.binance.com/fapi/v1/premiumIndex",
            headers={"User-Agent": "Mozilla/5.0 ATLAS-Terminal/40.0"},
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            rows = json.loads(resp.read().decode("utf-8"))
        for r in rows:
            sym = r.get("symbol")
            if sym in wanted:
                k = wanted[sym]
                fr = float(r.get("lastFundingRate", 0)) * 100.0
                out[k] = {
                    "funding_pct": round(fr, 4),
                    "funding_ann_pct": round(fr * 3 * 365, 1),
                    "mark_price": smart_round(r.get("markPrice")),
                }
    except Exception as e:
        print(f"WARN Binance Funding: {e}")
    return out


def fetch_rss_news(max_total=20):
    items, seen = [], set()
    for src, url in RSS_FEEDS:
        if len(items) >= max_total:
            break
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 ATLAS-Terminal/40.0"})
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


def build_group(defs, key_name, raw_store, include_info=False, extra_fn=None):
    out = []
    for row in defs:
        code, name, ticker = row[0], row[1], row[2]
        q = fetch_series(ticker, include_info=include_info)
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
        "schema_version": "40.0",
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "label": "MEGA SNAP v40 " + datetime.now(timezone.utc).strftime("%d %b %Y %H:%M UTC").upper(),
        "source": "yfinance 1Y+Info + Binance Futures + alternative.me + RSS (GitHub Actions Free)",
        "commodities": [],
        "us_indices": [],
        "global_indices": [],
        "sector_etfs": [],
        "stocks": [],
        "forex": [],
        "crypto": [],
        "macro": {},
        "yield_shift": {},
        "rrg_sectors": [],
        "fng": None,
        "fng_30d": [],
        "corr_matrix": {},
        "breadth": {},
        "crypto_funding": {},
        "news": [],
    }

    snap["commodities"] = build_group(COMMODITIES, "symbol", raw_store)
    snap["us_indices"] = build_group(US_INDICES, "symbol", raw_store)
    snap["global_indices"] = build_group(GLOBAL_INDICES, "region", raw_store)
    snap["sector_etfs"] = build_group(
        SECTOR_ETFS, "sym", raw_store, extra_fn=lambda it, c, n, r: it.update({"symbol": c})
    )
    snap["stocks"] = build_group(STOCKS, "symbol", raw_store, include_info=True)
    snap["forex"] = build_group(FOREX, "pair", raw_store)
    snap["crypto"] = build_group(CRYPTO, "symbol", raw_store)

    # Real RRG 4-Quadrant coordinates for all 11 Sector ETFs vs SPX
    spx_raw = raw_store.get("SPX", [])
    rrg_list = []
    for sec in snap["sector_etfs"]:
        sym = sec["sym"]
        r = compute_rrg(raw_store.get(sym, []), spx_raw)
        if r:
            r["sym"] = sym
            r["name"] = sec["name"]
            r["pct_1d"] = sec.get("pct")
            r["pct_30d"] = sec.get("pct_30d")
            rrg_list.append(r)
    snap["rrg_sectors"] = rrg_list

    # Macro yields + 1M / 3M / 1Y Shift Curve
    ys_labels = ["3M", "5Y", "10Y", "30Y"]
    ys_map = {"US13W": "3M", "US5Y": "5Y", "US10Y": "10Y", "US30Y": "30Y"}
    cur_c, m1_c, m3_c, y1_c = [], [], [], []
    for sym, _name, yf_sym in MACRO:
        q = fetch_series(yf_sym)
        if q:
            full = q.pop("_raw", [])
            raw_store[sym] = full
            snap["macro"][sym] = q["value"]
            snap["macro"][sym + "_pct"] = q["pct"]
            snap["macro"][sym + "_sparkline"] = q["sparkline"]
            if sym in ys_map and full:
                cur_c.append(round(full[-1], 2))
                m1_c.append(round(full[-22] if len(full) >= 22 else full[0], 2))
                m3_c.append(round(full[-64] if len(full) >= 64 else full[0], 2))
                y1_c.append(round(full[0], 2))

    if len(cur_c) == 4:
        snap["yield_shift"] = {
            "labels": ys_labels,
            "current": cur_c,
            "ago_1m": m1_c,
            "ago_3m": m3_c,
            "ago_1y": y1_c,
            "chg_1m_bps": [round((cur_c[i] - m1_c[i]) * 100) for i in range(4)],
            "chg_3m_bps": [round((cur_c[i] - m3_c[i]) * 100) for i in range(4)],
            "chg_1y_bps": [round((cur_c[i] - y1_c[i]) * 100) for i in range(4)],
        }

    if "US10Y" in snap["macro"] and "US13W" in snap["macro"]:
        snap["macro"]["SPREAD_10Y_3M"] = round(snap["macro"]["US10Y"] - snap["macro"]["US13W"], 2)
    if "US30Y" in snap["macro"] and "US5Y" in snap["macro"]:
        snap["macro"]["SPREAD_30Y_5Y"] = round(snap["macro"]["US30Y"] - snap["macro"]["US5Y"], 2)

    # Real Crypto Funding Rates (Binance public)
    funding = fetch_binance_funding()
    snap["crypto_funding"] = funding
    for c in snap["crypto"]:
        if c["symbol"] in funding:
            c["funding_pct"] = funding[c["symbol"]]["funding_pct"]
            c["funding_ann_pct"] = funding[c["symbol"]]["funding_ann_pct"]

    # Real Fear & Greed Index (30D)
    fng_cur, fng_hist = fetch_fng()
    snap["fng"] = fng_cur
    snap["fng_30d"] = fng_hist

    # Real 30D Cross-Asset Correlation Matrix (last 31 closes)
    core_present = [c for c in CORR_CORE if len(raw_store.get(c, [])) >= 15]
    corr = {}
    for a in core_present:
        corr[a] = {}
        for b in core_present:
            corr[a][b] = 1.0 if a == b else pearson_corr(raw_store[a][-31:], raw_store[b][-31:])
    snap["corr_matrix"] = {"labels": core_present, "matrix": corr}

    # Market Breadth & Risk-On Composite
    sec_adv = sum(1 for x in snap["sector_etfs"] if (x.get("pct") or 0) > 0)
    sec_tot = len(snap["sector_etfs"])
    stk_adv = sum(1 for x in snap["stocks"] if (x.get("pct") or 0) > 0)
    stk_tot = len(snap["stocks"])
    above50 = sum(1 for x in snap["stocks"] if (x.get("vs_sma50_pct") or 0) > 0)
    above200 = sum(1 for x in snap["stocks"] if (x.get("vs_sma200_pct") or 0) > 0)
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
        "above_sma50": above50,
        "above_sma200": above200,
        "stock_total": stk_tot,
        "avg_rsi_14": avg_rsi,
        "top_sector": f"{sec_sorted[0]['sym']} ({sec_sorted[0]['pct']:+.2f}%)" if sec_sorted else "—",
        "lag_sector": f"{sec_sorted[-1]['sym']} ({sec_sorted[-1]['pct']:+.2f}%)" if sec_sorted else "—",
        "risk_score": risk_score,
        "regime": "RISK-ON" if risk_score >= 60 else ("RISK-OFF" if risk_score <= 40 else "NEUTRAL"),
    }

    snap["news"] = fetch_rss_news(20)
    total_items = (
        len(snap["commodities"]) + len(snap["us_indices"]) + len(snap["global_indices"])
        + len(snap["sector_etfs"]) + len(snap["stocks"]) + len(snap["forex"])
        + len(snap["crypto"]) + len(snap["news"]) + (1 if fng_cur else 0)
    )
    snap["total_items"] = total_items

    # Data tambahan (saham lain, IDX, kalender, laba, makro, 13F). Gagal di sini tidak boleh menggagalkan snapshot.
    try:
        with open("atlas_snapshot.json", encoding="utf-8") as f:
            prev = json.load(f)
    except Exception:
        prev = {}
    try:
        import atlas_extra
        atlas_extra.build(globals(), snap, prev)
    except Exception as e:
        print(f"WARN data tambahan: {type(e).__name__}: {e}")
        for k in ("ext", "sources"):
            if prev.get(k):
                snap[k] = prev[k]

    with open("atlas_snapshot.json", "w", encoding="utf-8") as f:
        json.dump(snap, f, separators=(",", ":"))

    print(
        f"OK v40.0: {total_items} items | rrg={len(rrg_list)} | corr={len(core_present)}x{len(core_present)} "
        f"| fng={fng_cur['value'] if fng_cur else 'N/A'} | >SMA200={above200}/{stk_tot} | risk={risk_score}"
    )


if __name__ == "__main__":
    main()
