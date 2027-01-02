"""Data tambahan untuk ATLAS Terminal, ditaruh di snap["ext"] dan snap["sources"].

Aturan:
- Hanya menambah kunci baru. Kunci lama di atlas_snapshot.json tidak berubah.
- Tiap blok berdiri sendiri. Kalau sumbernya gagal, isi terakhir yang berhasil
  dipakai lagi dengan tanggal aslinya ("at"), jadi terminal tahu umurnya.
- Blok berat disimpan beberapa jam supaya tidak menghujani sumbernya.
"""

import csv
import io
import json
import os
import re
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

UA = "Mozilla/5.0 ATLAS-Terminal/40.0"
NOW = datetime.now(timezone.utc)
FMT = "%Y-%m-%dT%H:%M:%SZ"

US_EXT = {
    "GOOG": "Alphabet C", "WMT": "Walmart", "MU": "Micron", "JNJ": "Johnson & Johnson", "MA": "Mastercard",
    "ABBV": "AbbVie", "CSCO": "Cisco", "COST": "Costco", "KO": "Coca-Cola", "PG": "Procter & Gamble",
    "PANW": "Palo Alto Networks", "CVX": "Chevron", "ORCL": "Oracle", "GE": "GE Aerospace", "MRK": "Merck",
    "HD": "Home Depot", "BAC": "Bank of America", "UNH": "UnitedHealth", "PM": "Philip Morris", "ANET": "Arista",
    "RTX": "RTX", "TXN": "Texas Instruments", "TMO": "Thermo Fisher", "MS": "Morgan Stanley", "CAT": "Caterpillar",
    "IBM": "IBM", "AMGN": "Amgen", "AMAT": "Applied Materials", "CRWD": "CrowdStrike", "NFLX": "Netflix",
    "LRCX": "Lam Research", "GS": "Goldman Sachs", "WFC": "Wells Fargo", "LIN": "Linde",
    "ARM": "Arm Holdings", "QCOM": "Qualcomm", "COIN": "Coinbase", "MSTR": "Strategy",
}
ETF_EXT = {"LQD": "iShares IG Corp", "VXX": "iPath VIX ST", "USO": "US Oil Fund", "IBIT": "iShares Bitcoin", "FBTC": "Fidelity Bitcoin"}
IDX = {
    "BBCA": "Bank Central Asia", "BBRI": "Bank Rakyat Indonesia", "BMRI": "Bank Mandiri", "BBNI": "Bank Negara Indonesia",
    "TLKM": "Telkom Indonesia", "ASII": "Astra International", "ICBP": "Indofood CBP", "INDF": "Indofood",
    "UNVR": "Unilever Indonesia", "KLBF": "Kalbe Farma", "AMRT": "Alfamart", "ADRO": "Alamtri Resources",
    "ANTM": "Aneka Tambang", "MDKA": "Merdeka Copper Gold", "GOTO": "GoTo", "BRPT": "Barito Pacific",
    "TPIA": "Chandra Asri", "BREN": "Barito Renewables", "AMMN": "Amman Mineral", "PGAS": "PGN",
    "UNTR": "United Tractors", "CPIN": "Charoen Pokphand",
}
FUTURES = [("ES", "S&P 500 E-mini", "ES=F", "CME"), ("NQ", "Nasdaq-100 E-mini", "NQ=F", "CME"),
           ("YM", "Dow E-mini", "YM=F", "CBOT"), ("RTY", "Russell 2000 E-mini", "RTY=F", "CME"),
           ("ZN", "10Y T-Note", "ZN=F", "CBOT"), ("CL", "WTI Crude", "CL=F", "NYMEX"),
           ("GC", "Gold", "GC=F", "COMEX"), ("ZC", "Corn", "ZC=F", "CBOT"), ("ZS", "Soybeans", "ZS=F", "CBOT")]
VIX_TERM = [("9D", "^VIX9D"), ("30D", "^VIX"), ("3M", "^VIX3M"), ("6M", "^VIX6M"), ("1Y", "^VIX1Y")]
INDEX_EXT = [("SOX", "PHLX Semi", "^SOX"), ("EU", "Euro Stoxx 50", "^STOXX50E"), ("CN", "Shanghai", "000001.SS"),
             ("CSI300", "CSI 300 (ETF ASHR, USD)", "ASHR"), ("TW", "TAIEX", "^TWII"), ("BR", "Ibovespa", "^BVSP")]
FX_EXT = [("NZDUSD", "NZD/USD", "NZDUSD=X")] + [("USD" + c, "USD/" + c, c + "=X") for c in
          ("SEK", "NOK", "KRW", "INR", "MYR", "THB", "PHP", "HKD", "TWD", "BRL", "MXN", "ZAR", "TRY", "VND", "PLN")]
PASAR2 = "pasar1500 intra musim candle2 opsi etf kurva_fut ipo aksi imf bunga makro_10y nyfed lelang wirp dunia dunia_info cot isi_etf koin koin_rinci lapkeu candle_luas candle_inti koin_candle onchain defi2 node2 negara bumi kurva_hist".split()
FUNDS = {"BRK": ("Berkshire Hathaway", 1067983), "DUQ": ("Duquesne Family Office", 1536411),
         "APP": ("Appaloosa", 1656456), "BAU": ("Baupost Group", 1061768), "TIG": ("Tiger Global", 1167483),
         "PSQ": ("Pershing Square", 1336528), "SCION": ("Scion Asset Mgmt", 1649339)}
CURVE = [("1M", "DGS1MO"), ("3M", "DGS3MO"), ("6M", "DGS6MO"), ("1Y", "DGS1"), ("2Y", "DGS2"), ("3Y", "DGS3"),
         ("5Y", "DGS5"), ("7Y", "DGS7"), ("10Y", "DGS10"), ("20Y", "DGS20"), ("30Y", "DGS30")]
OAS = [("A", "BAMLC0A3CA"), ("IG", "BAMLC0A0CM"), ("BBB", "BAMLC0A4CBBB"), ("BB", "BAMLH0A1HYBB"),
       ("HY", "BAMLH0A0HYM2"), ("B", "BAMLH0A2HYB"), ("CCC+", "BAMLH0A3HYC")]
BOND10 = [("AS", "DGS10"), ("UK", "IRLTLT01GBM156N"), ("Jerman", "IRLTLT01DEM156N"), ("Jepang", "IRLTLT01JPM156N"),
          ("India", "INDIRLTLT01STM"), ("Korea", "IRLTLT01KRM156N"), ("Australia", "IRLTLT01AUM156N")]


def get(url, headers=None, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def get_json(url, headers=None):
    return json.loads(get(url, headers).decode("utf-8-sig"))


def parse_fred(text):
    rows = []
    for row in list(csv.reader(io.StringIO(text)))[1:]:
        if len(row) >= 2 and row[1] not in ("", "."):
            rows.append((row[0], float(row[1])))
    return rows


_FRED = {}


def fred(sid, hari=800):
    if sid not in _FRED:
        start = (NOW - timedelta(days=hari)).strftime("%Y-%m-%d")
        _FRED[sid] = parse_fred(get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}&cosd={start}").decode())
        time.sleep(0.15)
    if not _FRED[sid]:
        raise ValueError(f"{sid} kosong")
    return _FRED[sid]


def fred_try(sid, hari=800):
    try:
        return fred(sid, hari)
    except Exception as e:
        print(f"WARN FRED {sid}: {e}")
        return []


def back(rows, days):
    """Nilai terakhir yang tanggalnya tidak lebih baru dari N hari sebelum titik terakhir."""
    cut = (datetime.strptime(rows[-1][0], "%Y-%m-%d") - timedelta(days=days)).strftime("%Y-%m-%d")
    older = [v for d, v in rows if d <= cut]
    return older[-1] if older else None


def yoy(rows):
    """YoY data bulanan: dicari bulan yang sama tahun lalu, bukan 12 baris ke belakang (bisa ada bulan bolong)."""
    d, v = rows[-1]
    ref = dict(rows).get(f"{int(d[:4]) - 1}{d[4:]}")
    return round((v / ref - 1) * 100, 1) if ref else None


# ---------------------------------------------------------------- blok data

def b_curve():
    labels, cur, m1, y1, at = [], [], [], [], ""
    for lbl, sid in CURVE:
        r = fred_try(sid)
        if r:
            labels.append(lbl); cur.append(r[-1][1]); m1.append(back(r, 30)); y1.append(back(r, 365)); at = max(at, r[-1][0])
    if len(labels) < 6:
        raise ValueError("kurva tidak lengkap")
    return {"labels": labels, "current": cur, "ago_1m": m1, "ago_1y": y1, "as_of": at}


def b_oas():
    out = [{"label": l, "value": r[-1][1], "prev_1m": back(r, 30), "as_of": r[-1][0]} for l, s in OAS for r in [fred_try(s)] if r]
    if len(out) < 4:
        raise ValueError("spread tidak lengkap")
    return out


def tril(v):
    """Seri neraca Fed di FRED ada yang juta, ada yang miliar USD. Hasil: triliun."""
    return round(v / 1e6 if v >= 1e5 else v / 1e3, 3)


def b_fed_liq():
    a, res, tga, rrp = fred("WALCL"), fred("WRESBAL"), fred("WTREGEN"), fred_try("RRPONTSYD")
    A, R, T = tril(a[-1][1]), tril(res[-1][1]), tril(tga[-1][1])
    P = round(rrp[-1][1] / 1e3, 3) if rrp else 0
    return {"as_of": a[-1][0], "rows": [{"label": "WALCL", "value": A}, {"label": "Reserves", "value": R},
            {"label": "TGA", "value": T}, {"label": "RRP", "value": P}, {"label": "Net Liq.", "value": round(A - T - P, 3)}]}


def b_macro_us():
    out = []

    def add(ind, sid, fn):
        r = fred_try(sid)
        if r:
            v = fn(r)
            if v is not None:
                out.append({"ind": ind, "value": v, "as_of": r[-1][0], "id": sid})
    p = lambda r: None if yoy(r) is None else f"{yoy(r)}%"
    add("Real GDP (QoQ SAAR)", "A191RL1Q225SBEA", lambda r: f"{r[-1][1]:+.1f}%")
    add("CPI YoY", "CPIAUCNS", p)
    add("Core CPI YoY", "CPILFENS", p)
    add("PCE YoY", "PCEPI", p)
    add("Core PCE YoY", "PCEPILFE", p)
    add("PPI YoY", "PPIFIS", p)
    add("Unemployment", "UNRATE", lambda r: f"{r[-1][1]:.1f}%")
    add("NFP (perubahan)", "PAYEMS", lambda r: f"{(r[-1][1] - r[-2][1]) * 1000:+,.0f}")
    add("Klaim pengangguran", "ICSA", lambda r: f"{r[-1][1]:,.0f}")
    add("Retail Sales MoM", "RSAFS", lambda r: f"{(r[-1][1] / r[-2][1] - 1) * 100:+.1f}%")
    add("Fed Funds efektif", "DFF", lambda r: f"{r[-1][1]:.2f}%")
    add("KPR 30 tahun", "MORTGAGE30US", lambda r: f"{r[-1][1]:.2f}%")
    add("Sentimen konsumen (UMich)", "UMCSENT", lambda r: f"{r[-1][1]:.1f}")
    lo, hi = fred_try("DFEDTARL"), fred_try("DFEDTARU")
    if lo and hi:
        out.append({"ind": "Target Fed Funds", "value": f"{lo[-1][1]:.2f}–{hi[-1][1]:.2f}%", "as_of": hi[-1][0], "id": "DFEDTARU"})
    if len(out) < 5:
        raise ValueError("makro AS tidak lengkap")
    return out


def b_fred_series():
    ids = ["DFF", "DGS2", "DGS10", "DGS30", "BAMLH0A0HYM2", "CPIAUCSL", "UNRATE", "WALCL"]
    out = {s: {"value": r[-1][1], "date": r[-1][0]} for s in ids for r in [fred_try(s)] if r}
    if not out:
        raise ValueError("FRED kosong")
    return out


def b_bonds():
    out = [{"country": c, "y10": round(r[-1][1], 2), "as_of": r[-1][0]} for c, s in BOND10 for r in [fred_try(s)] if r]
    if len(out) < 2:
        raise ValueError("obligasi kosong")
    return out


def b_policy():
    names = {"US": "AS", "XM": "Euro", "GB": "UK", "JP": "Jepang", "CN": "China", "IN": "India", "ID": "Indonesia",
             "KR": "Korea", "CA": "Kanada", "BR": "Brasil", "AU": "Australia"}
    start = (NOW - timedelta(days=120)).strftime("%Y-%m-%d")
    key = "+".join(names)
    raw = None
    for url in (f"https://stats.bis.org/api/v2/data/dataflow/BIS/WS_CBPOL/1.0/D.{key.replace('+', ',D.')}?startPeriod={start}&format=csv",
                f"https://stats.bis.org/api/v1/data/WS_CBPOL/D.{key}/all?startPeriod={start}&format=csv",
                f"https://stats.bis.org/api/v1/data/BIS,WS_CBPOL,1.0/D.{key}/all?startPeriod={start}&format=csv"):
        try:
            raw = get(url, {"Accept": "text/csv"}, timeout=60).decode("utf-8-sig")
            break
        except Exception as e:
            print(f"WARN BIS {url[27:60]}: {e}")
    if raw is None:
        # BIS mati: ambil yang ada di FRED saja. Negara lain tetap memakai angka bertanggal di terminal.
        out = [{"country": c, "rate": r[-1][1], "as_of": r[-1][0], "note": n}
               for c, sid, n in (("AS", "DFEDTARU", "batas atas"), ("Euro", "ECBDFR", "deposit"), ("UK", "IUDSOIA", "SONIA"),
                                 ("Jepang", "IRSTCI01JPM156N", "call rate"))
               for r in [fred_try(sid)] if r]
        if not out:
            raise ValueError("BIS dan FRED tidak menjawab")
        return out
    out = {}
    for row in csv.DictReader(io.StringIO(raw)):
        k, v, d = row.get("REF_AREA"), row.get("OBS_VALUE"), row.get("TIME_PERIOD")
        if k in names and v not in (None, "", "NaN") and d > out.get(k, {}).get("as_of", ""):
            out[k] = {"country": names[k], "rate": float(v), "as_of": d}
    if len(out) < 5:
        raise ValueError("suku bunga tidak lengkap")
    return list(out.values())


def parse_ff(rows):
    lvl = {"High": "TINGGI", "Medium": "SEDANG"}
    return [{"at": datetime.fromisoformat(r["date"]).astimezone(timezone.utc).strftime(FMT), "cur": r.get("country"),
             "event": r.get("title"), "impact": lvl[r["impact"]], "forecast": r.get("forecast") or None,
             "previous": r.get("previous") or None}
            for r in rows if r.get("impact") in lvl]


def b_eco():
    out = parse_ff(get_json("https://nfs.faireconomy.media/ff_calendar_thisweek.json"))
    try:
        out += parse_ff(get_json("https://nfs.faireconomy.media/ff_calendar_nextweek.json"))
    except Exception as e:
        print(f"WARN kalender minggu depan: {e}")
    if not out:
        raise ValueError("kalender kosong")
    return sorted(out, key=lambda x: x["at"])


MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def parse_fomc(html):
    text = re.sub(r"[\s|]+", " ", re.sub(r"<[^>]+>", "|", html))
    out = []
    for m in re.finditer(r"(20\d\d) FOMC Meetings(.*?)(?=20\d\d FOMC Meetings|$)", text):
        for a, d1, b, d2 in re.findall(r"(%s)(?:/\w+)? (\d{1,2})-(?:(%s) )?(\d{1,2})(?!\d|, 20)" % ("|".join(MONTHS), "|".join(MONTHS)), m.group(2)):
            mon = MONTHS.index(b or a) + 1
            if not b and int(d2) < int(d1):
                mon = mon % 12 + 1
            out.append(f"{m.group(1)}-{mon:02d}-{int(d2):02d}")
    return sorted(set(out))


def b_fomc():
    today = NOW.strftime("%Y-%m-%d")
    html = get("https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm").decode("utf-8", "ignore")
    out = [d for d in parse_fomc(html) if d >= today]
    if not out:
        raise ValueError("jadwal FOMC tidak terbaca")
    return out


NAS = {"Accept": "application/json, text/plain, */*", "Accept-Language": "en-US,en;q=0.9",
       "Origin": "https://www.nasdaq.com", "Referer": "https://www.nasdaq.com/"}


def money(s):
    try:
        return float(re.sub(r"[$,()]", "", s))
    except Exception:
        return None


def b_earn_cal():
    out = []
    for i in range(0, 15):
        day = NOW + timedelta(days=i)
        if day.weekday() > 4:
            continue
        d = day.strftime("%Y-%m-%d")
        rows = ((get_json(f"https://api.nasdaq.com/api/calendar/earnings?date={d}", NAS).get("data") or {}).get("rows")) or []
        for r in rows:
            mc = money(r.get("marketCap") or "") or 0
            if mc >= 10e9:
                out.append({"date": d, "sym": r["symbol"], "name": r.get("name"), "time": (r.get("time") or "").replace("time-", ""),
                            "eps_est": money(r.get("epsForecast") or ""), "mcap_b": round(mc / 1e9, 1), "period": r.get("fiscalQuarterEnding")})
        time.sleep(0.3)
    if not out:
        raise ValueError("tidak ada jadwal laba")
    return out


def iso(v):
    if isinstance(v, (list, tuple)):
        v = v[0] if v else None
    return str(v)[:10] if v else None


def b_earn_syms(yf, syms):
    """Laba terakhir vs perkiraan + jadwal berikutnya + dividen, per saham."""
    out = {}
    for code, tick in syms.items():
        row = {}
        try:
            tk = yf.Ticker(tick)
            cal = tk.calendar or {}
            row = {"next": iso(cal.get("Earnings Date")), "eps_est": num(cal.get("Earnings Average")),
                   "ex_div": iso(cal.get("Ex-Dividend Date")), "div_date": iso(cal.get("Dividend Date"))}
            h = tk.earnings_history
            if h is not None and len(h):
                last = h.iloc[-1]
                row.update({"q": str(h.index[-1])[:10], "act": num(last.get("epsActual")), "est": num(last.get("epsEstimate")),
                            "surp": num((last.get("surprisePercent") or 0) * 100, 1)})
        except Exception as e:
            print(f"WARN laba {code}: {e}")
        row = {k: v for k, v in row.items() if v is not None}
        if row:
            out[code] = row
    if len(out) < 5:
        raise ValueError("data laba kosong")
    return out


def num(v, d=2):
    try:
        v = float(v)
        return round(v, d) if v == v and abs(v) != float("inf") else None
    except Exception:
        return None


def b_fin(yf, syms):
    """Pendapatan, laba bersih, dan arus kas bebas per tahun buku (miliar, mata uang laporan)."""
    out = {}
    for code, tick in syms.items():
        try:
            tk = yf.Ticker(tick)
            inc, cf = tk.income_stmt, tk.cashflow
            if inc is None or inc.empty:
                continue
            cols = sorted(inc.columns)[-4:]

            def row(df, name):
                return [num(df.at[name, c] / 1e9) if df is not None and name in df.index and c in df.columns else None for c in cols]
            r = {"y": [c.strftime("%Y-%m") for c in cols], "rev": row(inc, "Total Revenue"), "ni": row(inc, "Net Income"),
                 "fcf": row(cf, "Free Cash Flow")}
            if any(v is not None for v in r["rev"]):
                out[code] = r
        except Exception as e:
            print(f"WARN laporan {code}: {e}")
    if len(out) < 5:
        raise ValueError("laporan keuangan kosong")
    return out


def rapikan(rows):
    """Buang batang sesi yang belum jadi (buka/tinggi/rendah 0) dan lebarkan rentang yang tidak memuat harga tutupnya."""
    return [[t, o, max(o, h, l, c), min(o, h, l, c), c, v] for t, o, h, l, c, v in rows if min(o, h, l, c) > 0 and o == o and h == h and l == l]


def b_ohlc(yf, syms):
    """Candle harian asli, satu berkas per simbol di ohlc/, diambil terminal waktu chart-nya dibuka."""
    os.makedirs("ohlc", exist_ok=True)
    done = []
    for code, tick in syms.items():
        try:
            h = yf.Ticker(tick).history(period="2y", interval="1d", auto_adjust=False)
            h = h[h["Close"].notna()]
            if len(h) < 20:
                continue
            rows = [[int(d.timestamp()) // 86400 * 86400] + [float(f"{float(r[k]):.6g}") for k in ("Open", "High", "Low", "Close")]
                    + [int(r.get("Volume") or 0)] for d, r in h.iterrows()]
            rows = rapikan(rows)
            with open(f"ohlc/{code}.json", "w") as f:
                json.dump({"sym": code, "at": NOW.strftime(FMT), "src": "Yahoo", "bars": rows}, f, separators=(",", ":"))
            done.append(code)
        except Exception as e:
            print(f"WARN candle {code}: {e}")
    if len(done) < 5:
        raise ValueError("candle kosong")
    return done


def b_news(yf, syms):
    out = {}
    for code, tick in syms.items():
        rows = []
        try:
            for it in (yf.Ticker(tick).news or [])[:10]:
                c = it.get("content") or it
                link = ((c.get("canonicalUrl") or c.get("clickThroughUrl") or {}).get("url")) or c.get("link")
                pub = c.get("pubDate") or (datetime.fromtimestamp(c["providerPublishTime"], timezone.utc).strftime(FMT) if c.get("providerPublishTime") else None)
                if c.get("title") and link and link.startswith("https://"):
                    rows.append({"title": c["title"], "link": link, "pub": pub,
                                 "source": (c.get("provider") or {}).get("displayName") or c.get("publisher") or "Yahoo"})
        except Exception as e:
            print(f"WARN berita {code}: {e}")
        if rows:
            out[code] = rows
    if len(out) < 5:
        raise ValueError("berita per saham kosong")
    return out


def hist(yf, ticker, n=30):
    h = yf.Ticker(ticker).history(period="3mo", interval="1d", auto_adjust=False)
    h = h[h["Close"].notna()]
    rows = [(d.strftime("%Y-%m-%d"), round(float(r["Close"]), 3), float(r.get("Volume") or 0)) for d, r in h.iterrows()]
    if not rows:
        raise ValueError(f"{ticker} kosong")
    return rows[-n:]


def b_daily(yf):
    out = {}
    for k, t in (("vix", "^VIX"), ("us10y", "^TNX"), ("ihsg", "^JKSE")):
        out[k] = [{"date": d, "value": v, **({"vol": vol} if k == "ihsg" and vol else {})} for d, v, vol in hist(yf, t)]
    return out


def b_vix_term(yf):
    out = []
    for lbl, t in VIX_TERM:
        try:
            r = hist(yf, t)
            out.append({"label": lbl, "value": r[-1][1], "as_of": r[-1][0]})
        except Exception as e:
            print(f"WARN {t}: {e}")
    if len(out) < 3:
        raise ValueError("struktur VIX tidak lengkap")
    return out


def quote_rows(yf, defs):
    out = []
    for d in defs:
        try:
            r = hist(yf, d[2])
            pct = round((r[-1][1] / r[-2][1] - 1) * 100, 2) if len(r) > 1 else None
            out.append({"sym": d[0], "name": d[1], "value": r[-1][1], "pct": pct, "as_of": r[-1][0], **({"exch": d[3]} if len(d) > 3 else {})})
        except Exception as e:
            print(f"WARN {d[2]}: {e}")
    if not out:
        raise ValueError("harga kosong")
    return out


def stock_rows(core, defs):
    out = []
    for code, name, tick in defs:
        q = core["fetch_series"](tick, include_info=True)
        if q:
            q.pop("_raw", None); q.pop("spark_90d", None)
            out.append({"symbol": code, "name": name, **q})
    if len(out) < max(3, len(defs) // 3):
        raise ValueError(f"cuma {len(out)} dari {len(defs)} saham")
    return out


def b_crypto_global():
    g = get_json("https://api.coingecko.com/api/v3/global")["data"]
    m = get_json("https://api.coingecko.com/api/v3/coins/markets?vs_currency=usd&order=market_cap_desc&per_page=20&page=1")
    return {"total_mcap_t": round(g["total_market_cap"]["usd"] / 1e12, 3), "btc_dom": round(g["market_cap_percentage"]["btc"], 1),
            "eth_dom": round(g["market_cap_percentage"]["eth"], 1),
            "top20": [{"rank": c["market_cap_rank"], "symbol": c["symbol"].upper(), "name": c["name"], "value": c["current_price"],
                       "mcap_b": round((c["market_cap"] or 0) / 1e9, 2), "pct": num(c["price_change_percentage_24h"])} for c in m]}


def b_funding():
    """Binance menolak server GitHub (HTTP 451), jadi funding rate diambil dari OKX."""
    out = {}
    for c in ("BTC", "ETH", "SOL", "BNB", "XRP", "DOGE", "AVAX", "LINK"):
        try:
            r = get_json(f"https://www.okx.com/api/v5/public/funding-rate?instId={c}-USDT-SWAP")["data"][0]
            fr = float(r["fundingRate"]) * 100
            jam = (int(r["nextFundingTime"]) - int(r["fundingTime"])) / 3.6e6 or 8
            out[c] = {"funding_pct": round(fr, 4), "funding_ann_pct": round(fr * 24 / jam * 365, 1)}
        except Exception as e:
            print(f"WARN OKX {c}: {e}")
    if not out:
        raise ValueError("OKX tidak menjawab")
    return out


VOL_IDX = [("VIX", "S&P 500 30 hari", "^VIX"), ("VIX9D", "S&P 500 9 hari", "^VIX9D"), ("VIX3M", "S&P 500 3 bulan", "^VIX3M"),
           ("VIX6M", "S&P 500 6 bulan", "^VIX6M"), ("VVIX", "Volatilitas VIX", "^VVIX"), ("MOVE", "Obligasi AS", "^MOVE"),
           ("OVX", "Minyak mentah", "^OVX"), ("GVZ", "Emas", "^GVZ"), ("VXN", "Nasdaq 100", "^VXN"), ("SKEW", "CBOE Skew", "^SKEW")]
STYLE = {"IWD": "Large Value", "IWB": "Large Blend", "IWF": "Large Growth", "IWS": "Mid Value", "IWR": "Mid Blend",
         "IWP": "Mid Growth", "IWN": "Small Value", "IWM": "Small Blend", "IWO": "Small Growth"}


def b_series(core, defs):
    """Ringkasan harga setahun (persen, posisi 52 minggu, YTD) tanpa data fundamental."""
    out = []
    for sym, name, tick in defs:
        r = core["fetch_series"](tick)
        if r:
            out.append({"sym": sym, "name": name, **{k: r.get(k) for k in ("value", "pct", "pct_5d", "pct_30d", "pct_1y", "ytd_pct", "pos_52w", "vol_30d", "rsi_14")}})
    if len(out) < len(defs) / 2:
        raise ValueError("Yahoo hanya memberi " + str(len(out)))
    return out


def b_perp():
    """Open interest (miliar USD) dan rasio akun long/short dari OKX."""
    out = {}
    for c in ("BTC", "ETH", "SOL", "BNB", "XRP", "DOGE", "AVAX", "LINK"):
        r = {}
        try:
            r["oi_b"] = round(float(get_json(f"https://www.okx.com/api/v5/public/open-interest?instType=SWAP&instId={c}-USDT-SWAP")["data"][0]["oiUsd"]) / 1e9, 3)
        except Exception as e:
            print(f"WARN OI {c}: {e}")
        try:
            x = float(get_json(f"https://www.okx.com/api/v5/rubik/stat/contracts/long-short-account-ratio?ccy={c}&period=1D")["data"][0][1])
            r["long_pct"] = round(x / (1 + x) * 100, 1)
        except Exception as e:
            print(f"WARN long/short {c}: {e}")
        if r:
            out[c] = r
    if not out:
        raise ValueError("OKX tidak menjawab")
    return out


def b_defi():
    """TVL, pendapatan protokol, dan stablecoin dari DefiLlama."""
    ch = sorted(get_json("https://api.llama.fi/v2/chains"), key=lambda x: -(x.get("tvl") or 0))
    pr = [p for p in get_json("https://api.llama.fi/protocols") if (p.get("tvl") or 0) > 1e8 and p.get("category") not in ("CEX", "Chain")]
    pr.sort(key=lambda x: -x["tvl"])
    fees = get_json("https://api.llama.fi/overview/fees?excludeTotalDataChart=true&excludeTotalDataChartBreakdown=true")["protocols"]
    f30 = {str(f.get("name")).lower(): f["total30d"] for f in fees if f.get("total30d")}
    top = sorted((f for f in fees if f.get("total30d")), key=lambda x: -x["total30d"])[:10]
    st = get_json("https://stablecoins.llama.fi/stablecoins?includePrices=true")["peggedAssets"]
    tot = sum((s.get("circulating") or {}).get("peggedUSD") or 0 for s in st)
    st.sort(key=lambda s: -((s.get("circulating") or {}).get("peggedUSD") or 0))
    return {
        "chains": [[c["name"], round(c["tvl"] / 1e9, 2)] for c in ch[:8]],
        "tvl_b": round(sum(c.get("tvl") or 0 for c in ch) / 1e9, 1),
        "protocols": [{"name": p["name"], "cat": p.get("category"), "tvl_b": round(p["tvl"] / 1e9, 2), "pct": num(p.get("change_1d")),
                       "fees_y_b": round(f30[p["name"].lower()] * 365 / 30 / 1e9, 3) if p["name"].lower() in f30 else None,
                       "mcap_b": round(p["mcap"] / 1e9, 2) if p.get("mcap") else None} for p in pr[:12]],
        "fees": [[f.get("displayName") or f["name"], round(f["total30d"] * 365 / 30 / 1e9, 2)] for f in top],
        "stables_b": round(tot / 1e9, 1),
        "stables": [[s["symbol"], round(s["circulating"]["peggedUSD"] / 1e9, 1), num(s.get("price"), 4)] for s in st[:6]],
    }


def parse_13f(xml_bytes):
    agg = {}
    for t in ET.fromstring(xml_bytes).iter():
        if not t.tag.endswith("infoTable"):
            continue
        f = {c.tag.split("}")[-1]: (c.text or "").strip() for c in t.iter()}
        if f.get("putCall"):
            continue
        a = agg.setdefault(f["cusip"], {"name": f["nameOfIssuer"], "cls": f.get("titleOfClass"), "cusip": f["cusip"], "usd": 0.0, "shs": 0.0})
        a["usd"] += float(f["value"]); a["shs"] += float(f.get("sshPrnamt") or 0)
    return agg


def b_13f():
    """Tanggal laporan selalu diambil. Isi kepemilikan butuh SEC_CONTACT, karena SEC mewajibkan email kontak."""
    contact = os.environ.get("SEC_CONTACT", "").strip()
    ua = {"User-Agent": f"atlas-snapshot {contact}".strip()}
    out = {}
    for code, (name, cik) in FUNDS.items():
        try:
            r = get_json(f"https://data.sec.gov/submissions/CIK{cik:010d}.json", ua)["filings"]["recent"]
            f = [(r["reportDate"][i], r["filingDate"][i], r["accessionNumber"][i]) for i in range(len(r["form"])) if r["form"][i] == "13F-HR"][:2]
            if not f:
                continue
            row = {"name": name, "period": f[0][0], "filed": f[0][1], "accession": f[0][2]}
            if contact:
                books = []
                for _p, _d, acc in f:
                    base = f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace('-', '')}"
                    files = [x["name"] for x in get_json(f"{base}/index.json", ua)["directory"]["item"]]
                    xml = [x for x in files if x.endswith(".xml") and x != "primary_doc.xml"][0]
                    books.append(parse_13f(get(f"{base}/{xml}", ua)))
                    time.sleep(0.3)
                cur, prev = books[0], (books[1] if len(books) > 1 else {})
                tot = sum(x["usd"] for x in cur.values()) or 1
                rows = []
                for h in sorted(cur.values(), key=lambda x: -x["usd"])[:15]:
                    p = prev.get(h["cusip"])
                    chg = "NEW" if not p else f"{(h['shs'] / p['shs'] - 1) * 100:+.1f}%" if p["shs"] else None
                    rows.append({"name": h["name"], "cusip": h["cusip"], "usd": h["usd"], "wt": round(h["usd"] / tot * 100, 2), "chg": chg})
                row.update({"aum": tot, "count": len(cur), "rows": rows})
            out[code] = row
            time.sleep(0.2)
        except Exception as e:
            print(f"WARN 13F {code}: {type(e).__name__}: {e}")
    if not out:
        raise ValueError("SEC tidak menjawab")
    return out


# ---------------------------------------------------------------- perakit

def build(core, snap, prev):
    """core = globals() dari updater utama, prev = snapshot sebelumnya (dict, boleh kosong)."""
    yf = core["yf"]
    old, src_old = prev.get("ext") or {}, prev.get("sources") or {}
    ext, sources = {}, {}
    etfs = {"SPY", "QQQ", "IWM", "TLT", "GLD", "SLV", "HYG"}
    us = {**{c: t for c, _n, t in core["STOCKS"] if c not in etfs}, **{s: s for s in US_EXT}}
    idx = {s: s + ".JK" for s in IDX}

    # Grup inti: kalau Yahoo mogok, jangan timpa isi lama dengan daftar kosong.
    for k in ("commodities", "us_indices", "global_indices", "sector_etfs", "stocks", "forex", "crypto", "news"):
        ok = bool(snap.get(k))
        at = snap["updated_at"] if ok else (src_old.get(k) or {}).get("at") or prev.get("updated_at")
        if not ok and prev.get(k):
            snap[k] = prev[k]
        sources[k] = {"ok": ok, "at": at, "src": "RSS" if k == "news" else "Yahoo", "n": len(snap.get(k) or [])}

    def block(name, src, hours, fn):
        p = old.get(name)
        if p and p.get("at"):
            age = (NOW - datetime.strptime(p["at"], FMT).replace(tzinfo=timezone.utc)).total_seconds() / 3600
            if age < hours:
                ext[name] = p
                sources[name] = src_old.get(name) or {"ok": True, "at": p["at"], "src": src}
                return
        t0 = time.time()
        try:
            data = fn()
            ext[name] = {"at": NOW.strftime(FMT), "data": data}
            sources[name] = {"ok": True, "at": NOW.strftime(FMT), "src": src, "n": len(data)}
            print(f"OK   {name}: {len(data)} ({time.time() - t0:.1f}s)")
        except Exception as e:
            if p:
                ext[name] = p
            sources[name] = {"ok": False, "at": (p or {}).get("at"), "src": src, "err": f"{type(e).__name__}: {e}"[:140]}
            print(f"GAGAL {name}: {type(e).__name__}: {e}")

    # Angka jam dibuat sedikit di bawah kelipatan jadwal supaya tidak meleset satu putaran.
    block("us_ext", "Yahoo", 0.4, lambda: stock_rows(core, [(s, n, s) for s, n in {**US_EXT, **ETF_EXT}.items()]))
    block("idx", "Yahoo (BEI)", 0.4, lambda: stock_rows(core, [(s, n, s + ".JK") for s, n in IDX.items()]))
    block("index_ext", "Yahoo", 0.4, lambda: quote_rows(yf, INDEX_EXT))
    block("futures", "Yahoo", 0.4, lambda: quote_rows(yf, FUTURES))
    block("vix_term", "Yahoo / CBOE", 0.4, lambda: b_vix_term(yf))
    block("daily", "Yahoo", 0.4, lambda: b_daily(yf))
    block("crypto_global", "CoinGecko", 0.4, b_crypto_global)
    if not snap.get("crypto_funding"):
        block("funding", "OKX", 0.4, b_funding)
        snap["crypto_funding"] = (ext.get("funding") or {}).get("data") or {}
    block("vol_idx", "Yahoo / CBOE", 0.4, lambda: b_series(core, VOL_IDX))
    block("fx_ext", "Yahoo", 0.4, lambda: b_series(core, FX_EXT))
    block("style", "Yahoo", 0.9, lambda: b_series(core, [(s, n, s) for s, n in STYLE.items()]))
    block("perp", "OKX", 0.4, b_perp)
    block("defi", "DefiLlama", 0.9, b_defi)
    block("news_sym", "Yahoo", 0.9, lambda: b_news(yf, {**us, **idx}))
    block("earn_sym", "Yahoo", 11.5, lambda: b_earn_syms(yf, {**us, **idx}))
    block("fin", "Yahoo", 71, lambda: b_fin(yf, {**us, **idx}))
    lain = {c: t for g in ("COMMODITIES", "US_INDICES", "SECTOR_ETFS", "FOREX", "MACRO") for c, _n, t, *_ in core.get(g, [])}
    lain.update({c: t for c, _n, t in core["STOCKS"]})
    lain.update({c: t for c, _n, t in INDEX_EXT})
    lain.update({**{e: e for e in ETF_EXT}, **{c + "USDT": c + "-USD" for c in ("BTC", "ETH", "SOL", "BNB", "XRP", "DOGE", "ADA", "LINK")}, "IHSG": "^JKSE", "NKY": "^N225", "HSI": "^HSI"})
    block("ohlc", "Yahoo", 5.5, lambda: b_ohlc(yf, {**us, **idx, **lain}))
    block("earn_cal", "Nasdaq", 11.5, b_earn_cal)
    block("eco", "ForexFactory", 3.5, b_eco)
    block("fomc", "Federal Reserve", 23.5, b_fomc)
    block("curve", "FRED", 5.5, b_curve)
    block("oas", "FRED / ICE BofA", 5.5, b_oas)
    block("fed_liq", "FRED", 5.5, b_fed_liq)
    block("macro_us", "FRED", 5.5, b_macro_us)
    block("fred", "FRED", 5.5, b_fred_series)
    block("bonds10y", "FRED / OECD", 23.5, b_bonds)
    block("policy", "BIS / FRED", 5.5, b_policy)
    block("inst13f", "SEC EDGAR", 23.5, b_13f)
    # Kawat berita dan data perusahaan. Modul terpisah: kalau rusak, yang di atas tetap jalan.
    try:
        import atlas_perusahaan as ap
        nm = {**{c: n for c, n, _t in core["STOCKS"] if c not in etfs}, **US_EXT, **IDX}
        block("wire", "RSS penerbit", 0.4, lambda: ap.b_wire(nm))
        block("eco_dunia", "Nasdaq", 3.5, ap.b_eco_lengkap)
        block("co", "Yahoo / SEC EDGAR", 0, lambda: ap.b_co(yf, {**us, **idx}))
    except Exception as e:
        print(f"WARN modul perusahaan: {type(e).__name__}: {e}")
        for k in ("wire", "eco_dunia", "co"):
            if k not in ext and old.get(k):
                ext[k], sources[k] = old[k], src_old.get(k) or {}
    try:
        import atlas_pasar as am
        am.pasang(core, yf, block, ext, us, idx, lain)
    except Exception as e:
        print(f"WARN modul pasar: {type(e).__name__}: {e}")
    try:
        import atlas_dunia as ad
        ad.pasang(core, yf, block)
    except Exception as e:
        print(f"WARN modul dunia: {type(e).__name__}: {e}")
    try:
        import atlas_onchain as ao
        ao.pasang(block)
    except Exception as e:
        print(f"WARN modul onchain: {type(e).__name__}: {e}")
    for k in old:  # blok yang modulnya gagal dimuat tetap memakai isi lama
        if k not in ext and k in PASAR2:
            ext[k], sources[k] = old[k], src_old.get(k) or {}
    snap["ext"], snap["sources"] = ext, sources
