"""Data lengkap per perusahaan (co/<KODE>.json) dan kawat berita banyak sumber.

Berkas co/ diambil terminal hanya waktu sahamnya dibuka, jadi snapshot utama tetap kecil.
Tiap bagian berdiri sendiri: kalau satu gagal, isi lamanya dipakai lagi dengan tanggal aslinya di "bagian".
"""

import html
import json
import os
import re
import sys
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from zoneinfo import ZoneInfo

import atlas_extra as x

# Nomor SEC (CIK), dicocokkan ke data.sec.gov pada 2026-12-30
CIK = dict(NVDA=1045810, AAPL=320193, MSFT=789019, GOOGL=1652044, GOOG=1652044, AMZN=1018724, META=1326801, TSLA=1318605, AVGO=1730168,
           AMD=2488, INTC=50863, JPM=19617, V=1403161, LLY=59478, XOM=34088, PLTR=1321655, WMT=104169, MU=723125, JNJ=200406, MA=1141391,
           ABBV=1551152, CSCO=858877, COST=909832, KO=21344, PG=80424, PANW=1327567, CVX=93410, ORCL=1341439, GE=40545, MRK=310158,
           HD=354950, BAC=70858, UNH=731766, PM=1413329, ANET=1596532, RTX=101829, TXN=97476, TMO=97745, MS=895421, CAT=18230, IBM=51143,
           AMGN=318154, AMAT=6951, CRWD=1535527, NFLX=1065280, LRCX=707549, GS=886982, WFC=72971, LIN=1707925, ARM=1973239, QCOM=804328,
           COIN=1679788, MSTR=1050446, TSM=1046179, ASML=937966)
CIK["BRK-B"] = 1067983
try:
    with open("cik.json") as _f:
        CIK = {**json.load(_f), **CIK}
except OSError:
    pass

# kunci pendek → nama baris Yahoo (yang pertama ketemu dipakai)
IS = {"rev": ["Total Revenue"], "cogs": ["Cost Of Revenue"], "gp": ["Gross Profit"], "rd": ["Research And Development"],
      "sga": ["Selling General And Administration"], "opex": ["Operating Expense"], "ebit": ["Operating Income"], "int": ["Interest Expense"],
      "nii": ["Net Interest Income"], "pretax": ["Pretax Income"], "tax": ["Tax Provision"], "ni": ["Net Income Common Stockholders", "Net Income"],
      "ebitda": ["Normalized EBITDA", "EBITDA"], "eps": ["Diluted EPS"], "epsb": ["Basic EPS"], "shs": ["Diluted Average Shares"]}
BS = {"cash": ["Cash And Cash Equivalents"], "cashst": ["Cash Cash Equivalents And Short Term Investments"], "rec": ["Accounts Receivable", "Receivables"],
      "inv": ["Inventory"], "ca": ["Current Assets"], "ppe": ["Net PPE"], "gw": ["Goodwill And Other Intangible Assets", "Goodwill"],
      "ta": ["Total Assets"], "ap": ["Accounts Payable", "Payables"], "cl": ["Current Liabilities"], "std": ["Current Debt And Capital Lease Obligation", "Current Debt"],
      "ltd": ["Long Term Debt And Capital Lease Obligation", "Long Term Debt"], "debt": ["Total Debt"], "tl": ["Total Liabilities Net Minority Interest"],
      "re": ["Retained Earnings"], "min": ["Minority Interest"], "pref": ["Preferred Stock"], "eq": ["Common Stock Equity", "Stockholders Equity"], "so": ["Ordinary Shares Number", "Share Issued"]}
CF = {"cfni": ["Net Income From Continuing Operations"], "da": ["Depreciation And Amortization", "Depreciation Amortization Depletion"], "sbc": ["Stock Based Compensation"],
      "wc": ["Change In Working Capital"], "cfo": ["Operating Cash Flow"], "capex": ["Capital Expenditure"], "acq": ["Purchase Of Business", "Net Business Purchase And Sale"],
      "cfi": ["Investing Cash Flow"], "div": ["Cash Dividends Paid", "Common Stock Dividend Paid"], "buy": ["Repurchase Of Capital Stock"],
      "iss": ["Net Issuance Payments Of Debt"], "cff": ["Financing Cash Flow"], "fcf": ["Free Cash Flow"]}


def sig(v):
    try:
        v = float(v)
        return float(f"{v:.6g}") if v == v and abs(v) != float("inf") else None
    except Exception:
        return None


def tgl(v):
    s = str(v)[:10]
    return s if re.match(r"\d{4}-\d\d-\d\d$", s) else None


def tabel(frames, maks):
    """[(DataFrame, peta)] → {"d": [tanggal], kunci: [angka]}. Kolom diurut lama ke baru."""
    kol = sorted({c for df, _ in frames if df is not None and not df.empty for c in df.columns})[-maks:]
    if not kol:
        raise ValueError("laporan kosong")
    out = {"d": [str(c)[:10] for c in kol]}
    for df, peta in frames:
        if df is None or df.empty:
            continue
        for k, nama in peta.items():
            n = next((q for q in nama if q in df.index), None)
            if n:
                r = [sig(df.at[n, c]) if c in df.columns else None for c in kol]
                if any(v is not None for v in r):
                    out[k] = r
    return out


def dokumen(cik):
    r = x.get_json(f"https://data.sec.gov/submissions/CIK{cik:010d}.json", {"User-Agent": "atlas-snapshot"})
    f, out, empat = r["filings"]["recent"], [], 0
    for i, form in enumerate(f["form"]):
        if form in ("4", "144", "3"):
            empat += 1
            if empat > 12:
                continue
        out.append([f["filingDate"][i], form, f["reportDate"][i] or None, f["primaryDocDescription"][i] or form, f["items"][i] or "",
                    f"https://www.sec.gov/Archives/edgar/data/{cik}/{f['accessionNumber'][i].replace('-', '')}/{f['primaryDocument'][i]}"])
        if len(out) >= 60:
            break
    a = (r.get("addresses") or {}).get("business") or {}
    return {"rows": out, "sic": r.get("sicDescription"), "fy": r.get("fiscalYearEnd"), "exch": (r.get("exchanges") or [None])[0],
            "city": a.get("city"), "state": a.get("stateOrCountry"), "phone": r.get("phone"), "inc": r.get("stateOfIncorporation")}


def angka_inti(tk, i):
    """Valuasi, risiko, dan konsensus dengan nama kolom yang sama seperti saham inti, supaya semua emiten punya angka yang sama lengkapnya."""
    f = getattr(sys.modules.get("__main__"), "fetch_fundamentals", None)
    out = {k: v for k, v in ((f(tk) if f else {}) or {}).items() if v is not None}
    lab = i.get("earningsTimestampStart") or i.get("earningsTimestamp")
    if lab and lab > time.time() - 86400:
        out["next"] = datetime.fromtimestamp(lab, timezone.utc).strftime("%Y-%m-%d")
    if i.get("exDividendDate"):
        out["ex_div"] = datetime.fromtimestamp(i["exDividendDate"], timezone.utc).strftime("%Y-%m-%d")
    return out


def profil(tk):
    i = tk.info or {}
    if not i.get("longBusinessSummary") and not i.get("companyOfficers"):
        raise ValueError("profil kosong")
    return {"sum": (i.get("longBusinessSummary") or "")[:1100], "web": i.get("website"), "ir": i.get("irWebsite"), "city": i.get("city"), "state": i.get("state"),
            "country": i.get("country"), "phone": i.get("phone"), "emp": i.get("fullTimeEmployees"), "ind": i.get("industry"), "sec": i.get("sector"),
            "exch": i.get("fullExchangeName") or i.get("exchange"), "cur": i.get("financialCurrency"), "so": i.get("sharesOutstanding"), "flt": i.get("floatShares"),
            "si": i.get("sharesShort"), "peg": sig(i.get("trailingPegRatio")), "ps": sig(i.get("priceToSalesTrailing12Months")), "evs": sig(i.get("enterpriseToRevenue")),
            "ev": sig(i.get("enterpriseValue")), "dps": sig(i.get("dividendRate")), "bid": sig(i.get("bid")), "ask": sig(i.get("ask")), "bs": i.get("bidSize"), "as": i.get("askSize"), "f": angka_inti(tk, i),
            "off": [[o.get("name"), o.get("title"), o.get("age"), o.get("totalPay")] for o in (i.get("companyOfficers") or [])[:12]]}


def estimasi(tk):
    out = {}
    for k, df in (("eps", tk.earnings_estimate), ("rev", tk.revenue_estimate)):
        if df is not None and len(df):
            out[k] = {str(p): [sig(r.get(c)) for c in ("avg", "low", "high", "yearAgo" + ("Eps" if k == "eps" else "Revenue"), "numberOfAnalysts", "growth")] for p, r in df.iterrows()}
    t = tk.eps_trend
    if t is not None and len(t):
        out["tren"] = {str(p): [sig(r.get(c)) for c in ("current", "7daysAgo", "30daysAgo", "60daysAgo", "90daysAgo")] for p, r in t.iterrows()}
    h = tk.earnings_history
    if h is not None and len(h):
        out["hist"] = [[tgl(d), sig(r.get("epsActual")), sig(r.get("epsEstimate")), sig((r.get("surprisePercent") or 0) * 100)] for d, r in h.iterrows()]
    if not out:
        raise ValueError("estimasi kosong")
    return out


def pemegang(tk):
    out = {}
    for k, df in (("inst", tk.institutional_holders), ("fund", tk.mutualfund_holders)):
        if df is not None and len(df):
            out[k] = [[r.get("Holder"), sig(r.get("Shares")), sig(r.get("Value")), sig((r.get("pctHeld") or 0) * 100), sig((r.get("pctChange") or 0) * 100), tgl(r.get("Date Reported"))] for _, r in df.head(20).iterrows()]
    if not out:
        raise ValueError("pemegang kosong")
    return out


def rating(tk):
    df = tk.upgrades_downgrades
    if df is None or not len(df):
        raise ValueError("rating kosong")
    df = df.sort_index(ascending=False).head(40)
    out = {"rows": [[tgl(d), r.get("Firm"), r.get("ToGrade"), r.get("FromGrade"), r.get("Action"), sig(r.get("currentPriceTarget")), sig(r.get("priorPriceTarget"))] for d, r in df.iterrows()]}
    s = tk.recommendations_summary
    if s is not None and len(s):
        out["sum"] = [[str(r.get("period"))] + [int(r.get(c) or 0) for c in ("strongBuy", "buy", "hold", "sell", "strongSell")] for _, r in s.iterrows()]
    return out


def dividen(tk):
    d, s = tk.dividends, tk.splits
    return {"div": [[tgl(i), sig(v)] for i, v in d.tail(60).items()][::-1], "split": [[tgl(i), sig(v)] for i, v in s.items()][::-1]}


def orang_dalam(tk):
    df = tk.insider_transactions
    if df is None or not len(df):
        raise ValueError("transaksi kosong")
    return [[tgl(r.get("Start Date")), r.get("Insider"), r.get("Position"), str(r.get("Text") or r.get("Transaction") or "")[:90], sig(r.get("Shares")), sig(r.get("Value"))] for _, r in df.head(30).iterrows()]


def satu(yf, kode, tick):
    p, lama = f"co/{kode}.json", {}
    try:
        lama = json.load(open(p))
    except Exception:
        pass
    tk, at = yf.Ticker(tick), x.NOW.strftime(x.FMT)
    out, bag = {"sym": kode, "at": at}, {}
    tugas = {"info": lambda: profil(tk),
             "y": lambda: tabel([(tk.income_stmt, IS), (tk.balance_sheet, BS), (tk.cashflow, CF)], 5),
             "q": lambda: tabel([(tk.quarterly_income_stmt, IS), (tk.quarterly_balance_sheet, BS), (tk.quarterly_cashflow, CF)], 6),
             "est": lambda: estimasi(tk), "hold": lambda: pemegang(tk), "anr": lambda: rating(tk), "div": lambda: dividen(tk), "ins": lambda: orang_dalam(tk)}
    if kode in CIK:
        tugas["fil"] = lambda: dokumen(CIK[kode])
    salah = []
    for k, f in tugas.items():
        try:
            out[k], bag[k] = f(), at
        except Exception as e:
            salah.append(f"{k}:{type(e).__name__}")
            if k in lama:
                out[k], bag[k] = lama[k], (lama.get("bagian") or {}).get(k)
    out["bagian"] = bag
    if len(bag) < 2:
        raise ValueError("semua bagian gagal " + ",".join(salah))
    json.dump(out, open(p, "w"), separators=(",", ":"), ensure_ascii=False)
    return salah


def luas(syms, k_as=360):
    """Emiten di luar daftar inti: saham AS terbesar, IDX, dan bursa dunia. {nama berkas: kode Yahoo}"""
    import atlas_dunia as ad
    try:
        with open("dat/pasar.json") as f:
            us = [r[0] for r in json.load(f)["rows"][:k_as]]
    except Exception:
        us = []
    o = {k: k for k in us}
    o.update({ad.berkas(k): t for k, (_n, t, kls, _s) in ad.daftar().items() if kls in ("idx", "saham")})
    return {k: t for k, t in o.items() if k not in syms}


def b_co(yf, syms, maks=60, maks_luas=130):
    """Yang paling lama belum diperbarui didahulukan, supaya satu putaran tidak kelamaan. Daftar luas disegarkan tiap 6 hari."""
    os.makedirs("co", exist_ok=True)
    lain = luas(syms)

    def umur(k):
        try:
            j = json.load(open(f"co/{k}.json"))
            return j["at"] if k in syms or "f" in (j.get("info") or {}) else "0" + j["at"]
        except Exception:
            return ""

    def antre(l, jam, n):
        batas = (x.NOW - timedelta(hours=jam)).strftime(x.FMT)
        return [k for u, k in sorted(((umur(k), k) for k in l), key=lambda q: q[0]) if u < batas][:n]
    semua = {**lain, **syms}

    def kerja(k):
        try:
            return k, satu(yf, k, semua[k])
        except Exception as e:
            return k, [f"GAGAL {type(e).__name__}: {e}"]
    with ThreadPoolExecutor(5) as ex:
        for k, s in ex.map(kerja, antre(syms, 20, maks) + antre(lain, 144, maks_luas)):
            if s:
                print(f"WARN co {k}: {' '.join(s)}")
    ada = [k for k in semua if os.path.exists(f"co/{k}.json")]
    if not ada:
        raise ValueError("tidak ada berkas perusahaan")
    return ada


# ---------------------------------------------------------------- kawat berita
# kode, nama, topik, alamat RSS resmi penerbitnya
KAWAT = [
    ("CNBC", "CNBC", "TOP", "https://www.cnbc.com/id/100003114/device/rss/rss.html"), ("CNBC", "CNBC", "MARKETS", "https://www.cnbc.com/id/15839069/device/rss/rss.html"),
    ("CNBC", "CNBC", "ECO", "https://www.cnbc.com/id/20910258/device/rss/rss.html"), ("CNBC", "CNBC", "TECH", "https://www.cnbc.com/id/19854910/device/rss/rss.html"),
    ("CNBC", "CNBC", "WORLD", "https://www.cnbc.com/id/100727362/device/rss/rss.html"), ("CNBC", "CNBC", "ENERGY", "https://www.cnbc.com/id/19836768/device/rss/rss.html"),
    ("CNBC", "CNBC", "EARNINGS", "https://www.cnbc.com/id/15839135/device/rss/rss.html"),
    ("MKW", "MarketWatch", "TOP", "https://feeds.content.dowjones.io/public/rss/mw_topstories"), ("MKW", "MarketWatch", "MARKETS", "https://feeds.content.dowjones.io/public/rss/mw_marketpulse"),
    ("WSJ", "Wall Street Journal", "MARKETS", "https://feeds.content.dowjones.io/public/rss/RSSMarketsMain"), ("WSJ", "Wall Street Journal", "TOP", "https://feeds.content.dowjones.io/public/rss/WSJcomUSBusiness"),
    ("YHO", "Yahoo Finance", "TOP", "https://feeds.finance.yahoo.com/rss/2.0/headline?s=^GSPC,BTC-USD,NVDA,GC=F&region=US&lang=en-US"), ("NYT", "New York Times", "TOP", "https://rss.nytimes.com/services/xml/rss/nyt/Business.xml"),
    ("NYT", "New York Times", "ECO", "https://rss.nytimes.com/services/xml/rss/nyt/Economy.xml"), ("BBC", "BBC News", "WORLD", "https://feeds.bbci.co.uk/news/business/rss.xml"),
    ("GRD", "The Guardian", "WORLD", "https://www.theguardian.com/uk/business/rss"), ("FT", "Financial Times", "TOP", "https://www.ft.com/rss/home"),
    ("ECN", "The Economist", "ECO", "https://www.economist.com/finance-and-economics/rss.xml"), ("INV", "Investing.com", "MARKETS", "https://www.investing.com/rss/news_25.rss"),
    ("INV", "Investing.com", "FX", "https://www.investing.com/rss/news_1.rss"), ("INV", "Investing.com", "ENERGY", "https://www.investing.com/rss/news_11.rss"),
    ("SA", "Seeking Alpha", "MARKETS", "https://seekingalpha.com/market_currents.xml"), ("NDQ", "Nasdaq", "MARKETS", "https://www.nasdaq.com/feed/rssoutbound?category=Markets"),
    ("FXL", "investingLive", "FX", "https://investinglive.com/feed/news/"),
    ("OIL", "OilPrice.com", "ENERGY", "https://oilprice.com/rss/main"), ("EIA", "US EIA", "ENERGY", "https://www.eia.gov/rss/todayinenergy.xml"), 
    ("CDK", "CoinDesk", "CRYPTO", "https://www.coindesk.com/arc/outboundfeeds/rss/"), ("CTG", "Cointelegraph", "CRYPTO", "https://cointelegraph.com/rss"), ("DCR", "Decrypt", "CRYPTO", "https://decrypt.co/feed"),
    ("BLK", "The Block", "CRYPTO", "https://www.theblock.co/rss.xml"), ("TCR", "TechCrunch", "TECH", "https://techcrunch.com/feed/"), ("VRG", "The Verge", "TECH", "https://www.theverge.com/rss/index.xml"),
    ("ARS", "Ars Technica", "TECH", "https://feeds.arstechnica.com/arstechnica/index"),
    ("FED", "Federal Reserve", "CENBANK", "https://www.federalreserve.gov/feeds/press_all.xml"), ("FED", "Federal Reserve", "CENBANK", "https://www.federalreserve.gov/feeds/speeches.xml"),
    ("ECB", "European Central Bank", "CENBANK", "https://www.ecb.europa.eu/rss/press.html"), ("BOE", "Bank of England", "CENBANK", "https://www.bankofengland.co.uk/rss/news"),
    ("BIS", "Bank for Intl Settlements", "CENBANK", "https://www.bis.org/doclist/all_pressrels.rss"),
    ("SEC", "US SEC", "REG", "https://www.sec.gov/news/pressreleases.rss"), ("BEA", "US BEA", "ECO", "https://apps.bea.gov/rss/rss.xml"), ("CEN", "US Census", "ECO", "https://www.census.gov/economic-indicators/indicator.xml"),
    ("PRN", "PR Newswire", "PRESS", "https://www.prnewswire.com/rss/news-releases-list.rss"), ("GNW", "GlobeNewswire", "PRESS", "https://www.globenewswire.com/RssFeed/orgclass/1/feedTitle/GlobeNewswire%20-%20News%20about%20Public%20Companies"),
    ("SCMP", "South China Morning Post", "ASIA", "https://www.scmp.com/rss/92/feed"), ("CNA", "CNA Business", "ASIA", "https://www.channelnewsasia.com/api/v1/rss-outbound-feed?_format=xml&category=6936"),
    ("CNBI", "CNBC Indonesia", "INDONESIA", "https://www.cnbcindonesia.com/market/rss"), ("CNBI", "CNBC Indonesia", "INDONESIA", "https://www.cnbcindonesia.com/news/rss"), ("ANT", "Antara", "INDONESIA", "https://www.antaranews.com/rss/ekonomi.xml"),
    ("DTK", "detikFinance", "INDONESIA", "https://finance.detik.com/rss"), ("TMP", "Tempo Bisnis", "INDONESIA", "https://rss.tempo.co/bisnis"), ("RPB", "Republika Ekonomi", "INDONESIA", "https://www.republika.co.id/rss/ekonomi"),
    ("CNNI", "CNN Indonesia", "INDONESIA", "https://www.cnnindonesia.com/ekonomi/rss"), ("LPT", "Liputan6 Bisnis", "INDONESIA", "https://feed.liputan6.com/rss/bisnis"),
]


def waktu(s):
    s = (s or "").strip()
    for f in (parsedate_to_datetime, lambda q: datetime.fromisoformat(q.replace("Z", "+00:00"))):
        try:
            d = f(s)
            return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)
        except Exception:
            pass
    return None


def parse_rss(data):
    """RSS 2.0, RDF, dan Atom → [(judul, tautan, waktu)]."""
    out = []
    for n in ET.fromstring(data.lstrip()).iter():
        if n.tag.rsplit("}", 1)[-1] not in ("item", "entry"):
            continue
        a = {}
        for c in n:
            t = c.tag.rsplit("}", 1)[-1]
            if t == "link" and c.get("href"):
                if c.get("rel", "alternate") == "alternate":
                    a.setdefault("link", c.get("href"))
            elif t in ("title", "link", "pubDate", "date", "published", "updated"):
                a.setdefault(t, "".join(c.itertext()).strip())
        t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html.unescape(a.get("title", "")))).strip()
        d = waktu(a.get("pubDate") or a.get("published") or a.get("date") or a.get("updated"))
        if t and d and (a.get("link") or "").startswith("https://"):
            out.append((t[:220], a["link"], d))
    return out


def b_wire(nama_saham=None):
    """Judul, sumber, jam, dan tautan saja. Isi beritanya tetap dibaca di situs penerbitnya."""
    def ambil(f):
        try:
            return f, parse_rss(x.get(f[3], timeout=12)), None
        except Exception as e:
            return f, [], f"{type(e).__name__}: {str(e)[:60]}"
    batas, depan, lihat, out, mati, hidup = x.NOW - timedelta(days=4), x.NOW + timedelta(minutes=20), set(), [], [], {}
    pola = [(k, re.compile(rf"\b({re.escape(n)})\b")) for k, n in (nama_saham or {}).items() if len(n) > 2]
    with ThreadPoolExecutor(12) as ex:
        for (kode, nama, topik, _u), rows, err in ex.map(ambil, KAWAT):
            if err or not rows:
                mati.append(f"{kode}/{topik} {err or 'kosong'}")
                continue
            hidup[kode] = nama
            n = 0
            for t, u, d in rows:
                key = re.sub(r"\W+", "", t.lower())[:70]
                if d < (batas if topik not in ("CENBANK", "REG", "ECO") else x.NOW - timedelta(days=21)) or d > depan or key in lihat or n >= 14:
                    continue
                lihat.add(key)
                n += 1
                r = {"s": kode, "t": t, "u": u, "at": d.strftime(x.FMT), "c": topik}
                tk = [k for k, p in pola if p.search(t)][:3]
                if tk:
                    r["k"] = tk
                out.append(r)
    for m in mati:
        print("WARN kawat " + m)
    print(f"kawat hidup {len(hidup)} sumber: {' '.join(hidup)}")
    if len(out) < 20:
        raise ValueError("kawat berita terlalu sedikit")
    out.sort(key=lambda r: r["at"], reverse=True)
    jarang = ("CENBANK", "REG", "ECO")  # jarang terbit, jangan sampai tergusur berita harian
    pilih = [r for r in out if r["c"] in jarang][:80]
    pilih += [r for r in out if r["c"] not in jarang][:420 - len(pilih)]
    return {"src": hidup, "mati": mati, "rows": sorted(pilih, key=lambda r: r["at"], reverse=True)}


def baris_eco(d, r):
    """Kolom "gmt" Nasdaq sebenarnya jam New York, dan tanggal yang diminta selalu sehari sesudah tanggal terbitnya.
    Buktinya: klaim pengangguran AS (selalu Kamis 08:30) muncul di permintaan hari Jumat."""
    def bersih(v):
        v = html.unescape(v or "").replace("\xa0", " ").strip()
        return None if v in ("", "-") else v
    hari = (datetime.strptime(d, "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")
    g = bersih(r.get("gmt")) or ""
    at = None
    if re.match(r"\d\d:\d\d$", g):
        at = datetime.strptime(f"{hari} {g}", "%Y-%m-%d %H:%M").replace(tzinfo=ZoneInfo("America/New_York")).astimezone(timezone.utc).strftime(x.FMT)
    return {"d": hari, "at": at, "n": bersih(r.get("country")), "e": bersih(r.get("eventName")), "a": bersih(r.get("actual")), "f": bersih(r.get("consensus")), "p": bersih(r.get("previous"))}


def b_eco_lengkap():
    """Kalender ekonomi dunia: realisasi, konsensus, sebelumnya. 4 hari ke belakang, 8 hari ke depan."""
    out = []
    for i in range(-3, 10):
        d = (x.NOW + timedelta(days=i)).strftime("%Y-%m-%d")
        try:
            rows = ((x.get_json(f"https://api.nasdaq.com/api/calendar/economicevents?date={d}", x.NAS).get("data") or {}).get("rows")) or []
        except Exception as e:
            print(f"WARN eco {d}: {e}")
            continue
        out += [baris_eco(d, r) for r in rows if r.get("eventName")]
        time.sleep(0.2)
    if len(out) < 5:
        raise ValueError("kalender ekonomi kosong")
    return sorted(out, key=lambda r: r["at"] or r["d"])
