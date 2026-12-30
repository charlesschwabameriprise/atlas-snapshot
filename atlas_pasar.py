"""Data pasar tahap dua: seluruh saham AS, intraday, musiman, opsi, futures bulanan, peluang suku bunga The Fed, kalender korporasi,
proyeksi IMF, bunga bank sentral, lelang obligasi, dan sejarah makro. Yang besar ditulis ke dat/ dan opt/, yang kecil ikut snapshot."""
import csv
import io
import json
import math
import os
import re
import time
import zipfile
from calendar import monthrange
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

import atlas_extra as x

BLN = "FGHJKMNQUVXZ"  # kode bulan futures


def simpan(path, isi):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(isi, f, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def g6(v):
    try:
        v = float(v)
        return float(f"{v:.6g}") if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------- seluruh saham AS
def baris_saham(r):
    m = x.money
    return [r["symbol"].strip().replace("/", "-"), re.sub(r"\s+(Common Stock|Common Shares|Ordinary Shares?|American Depositary Shares?|Class [A-C]).*$", "", r.get("name") or "").strip()[:34],
            m(r.get("lastsale") or ""), m((r.get("pctchange") or "").replace("%", "")), int(m(r.get("volume") or "") or 0),
            round((m(r.get("marketCap") or "") or 0) / 1e6), r.get("sector") or "", r.get("industry") or "", r.get("country") or ""]


BUKAN_SAHAM = re.compile(r"\b(Warrants?|Units?|Rights?|Preferred|Notes? due|Debentures?|Subordinated|Preference|% )\b", re.I)


def segarkan(rows, harga):
    """Daftar Nasdaq telat satu sesi. harga: {simbol: (tanggal, tutup, tutup_sebelumnya, volume)}; saham yang tidak punya harga sesi terakhir dibuang."""
    if not harga:
        return rows, None
    sesi = max(h[0] for h in harga.values())
    out = []
    for r in rows:
        h = harga.get(r[0])
        if h and h[0] == sesi and h[2]:
            out.append([r[0], r[1], g6(h[1]), round((h[1] / h[2] - 1) * 100, 3), int(h[3]), round(r[5] * h[1] / r[2]) if r[2] else r[5], *r[6:]])
    return out, sesi


def harga_harian(yf, syms):
    out = {}
    for i in range(0, len(syms), 400):
        df = yf.download(syms[i:i + 400], period="5d", interval="1d", group_by="ticker", auto_adjust=False, progress=False, threads=True)
        for k in syms[i:i + 400]:
            try:
                h = df[k][["Close", "Volume"]].dropna()
                if len(h) > 1:
                    out[k] = (h.index[-1].strftime("%Y-%m-%d"), float(h["Close"].iloc[-1]), float(h["Close"].iloc[-2]), float(h["Volume"].iloc[-1]))
            except Exception:
                pass
    return out


def b_pasar(yf):
    rows = x.get_json("https://api.nasdaq.com/api/screener/stocks?tableonly=true&limit=25&offset=0&download=true", x.NAS)["data"]["rows"]
    semua = [baris_saham(r) for r in rows if r.get("symbol") and "^" not in r["symbol"] and not BUKAN_SAHAM.search(r.get("name") or "")]
    semua = sorted((r for r in semua if r[2] and r[3] is not None and r[5] > 0), key=lambda r: -r[5])[:1500]
    if len(semua) < 1000:
        raise ValueError(f"cuma {len(semua)} saham")
    baru, sesi = segarkan(semua, harga_harian(yf, [r[0] for r in semua]))
    if len(baru) < 1000:
        raise ValueError(f"harga Yahoo cuma {len(baru)} saham")
    baru.sort(key=lambda r: -r[5])
    naik, turun = sum(r[3] > 0 for r in baru), sum(r[3] < 0 for r in baru)
    simpan("dat/pasar.json", {"at": x.NOW.strftime(x.FMT), "sesi": sesi, "kol": ["sym", "name", "last", "pct", "vol", "mcap_m", "sector", "industry", "country"],
                              "n": len(baru), "naik": naik, "turun": turun, "rows": baru})
    return [len(baru), naik, turun]


# ---------------------------------------------------------------- intraday dan musiman
def b_intra(yf, syms):
    """Batang 15 menit, 5 hari terakhir. Satu unduhan untuk semua simbol."""
    unduh = lambda d, **a: yf.download(list(d.values()), period="5d", interval="15m", group_by="ticker", auto_adjust=False, progress=False, threads=True, **a)
    fut = {k: t for k, t in syms.items() if t.endswith("=F")}
    df, df2 = unduh({k: t for k, t in syms.items() if k not in fut}), None
    # Yahoo sering kosong untuk futures dengan period=5d: coba rentang tanggal, lalu satu bulan
    for cara in ({"start": (x.NOW - timedelta(days=6)).strftime("%Y-%m-%d")}, {"period": "1mo"}) if fut else ():
        df2 = yf.download(list(fut.values()), interval="15m", group_by="ticker", auto_adjust=False, progress=False, threads=True, prepost=True, **cara)
        if df2 is not None and len(df2):
            print(f"OK   futures 15 menit lewat {list(cara)[0]}: {len(df2)} batang")
            df2 = df2[df2.index >= df2.index[-1] - timedelta(days=5)]
            break
        print(f"WARN futures 15 menit kosong lewat {list(cara)[0]}")
    out = {}
    for k, t in syms.items():
        try:
            h = (df2 if k in fut else df)[t]
            h = h[h["Close"].notna()]
            b = [[int(d.timestamp()) // 60, g6(r["Close"]), int(r["Volume"] or 0) if r["Volume"] == r["Volume"] else 0] for d, r in h.iterrows()]
            if len(b) > 5:
                out[k] = b
        except Exception as e:
            print(f"WARN intraday {k}: {type(e).__name__}")
    if len(out) < 10:
        raise ValueError(f"cuma {len(out)} simbol")
    simpan("dat/intra.json", {"at": x.NOW.strftime(x.FMT), "menit": 15, "d": out})
    return list(out)


def b_musim(yf, syms):
    """Harga penutupan bulanan sampai 20 tahun, untuk pola musiman."""
    df = yf.download(list(syms.values()), period="20y", interval="1mo", group_by="ticker", auto_adjust=True, progress=False, threads=True)
    out = {}
    for k, t in syms.items():
        try:
            h = df[t]
            h = h[h["Close"].notna()]
            per = {d.strftime("%Y-%m"): g6(r["Close"]) for d, r in h.iterrows()}
            if len(per) >= 24:
                out[k] = [min(per), [per.get(b) for b in bulan(min(per), max(per))]]
        except Exception as e:
            print(f"WARN musiman {k}: {type(e).__name__}")
    if len(out) < 10:
        raise ValueError(f"cuma {len(out)} simbol")
    simpan("dat/musim.json", {"at": x.NOW.strftime(x.FMT), "d": out})
    return list(out)


def bulan(a, b):
    y, m = map(int, a.split("-"))
    out = []
    while f"{y}-{m:02d}" <= b:
        out.append(f"{y}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


# ---------------------------------------------------------------- opsi
def b_opsi(yf, syms, spot):
    """Empat jatuh tempo, 15 harga pelaksanaan di tiap sisi. Kolom: strike, call[bid ask last vol oi iv], put[sama]."""
    os.makedirs("opt", exist_ok=True)
    hari = x.NOW.date()

    def satu(k):
        tk = yf.Ticker(k)
        exp = [e for e in tk.options if (date.fromisoformat(e) - hari).days >= 1]
        pilih = []
        for target in (5, 21, 45, 100):
            e = min(exp, key=lambda q: abs((date.fromisoformat(q) - hari).days - target), default=None)
            if e and e not in pilih:
                pilih.append(e)
        s, out = spot.get(k), []
        for e in pilih:
            c = tk.option_chain(e)
            f = lambda d: {float(r["strike"]): [g6(r["bid"]), g6(r["ask"]), g6(r["lastPrice"]), int(r["volume"]) if r["volume"] == r["volume"] else 0,
                                                int(r["openInterest"]) if r["openInterest"] == r["openInterest"] else 0, round(float(r["impliedVolatility"]) * 100, 1)] for _, r in d.iterrows()}
            C, P = f(c.calls), f(c.puts)
            ks = sorted(set(C) | set(P))
            s = s or (c.underlying or {}).get("regularMarketPrice")
            i = min(range(len(ks)), key=lambda j: abs(ks[j] - s))
            out.append({"e": e, "cv": sum(v[3] for v in C.values()), "pv": sum(v[3] for v in P.values()), "co": sum(v[4] for v in C.values()),
                        "po": sum(v[4] for v in P.values()), "r": [[q, C.get(q), P.get(q)] for q in ks[max(0, i - 15):i + 16]]})
        if not out:
            raise ValueError("tidak ada jatuh tempo")
        simpan(f"opt/{k}.json", {"sym": k, "at": x.NOW.strftime(x.FMT), "px": g6(s), "exp": out})
        return k

    ada = []
    with ThreadPoolExecutor(4) as ex:
        for k, f in [(k, ex.submit(satu, k)) for k in syms]:
            try:
                ada.append(f.result())
            except Exception as e:
                print(f"WARN opsi {k}: {type(e).__name__}: {str(e)[:80]}")
    if not ada:
        raise ValueError("opsi kosong")
    return ada


# ---------------------------------------------------------------- futures bulanan dan peluang suku bunga
KONTRAK = {"WTI": ("CL", "NYM", 12, range(12)), "BRENT": ("BZ", "NYM", 9, range(12)), "NG": ("NG", "NYM", 12, range(12)), "XAU": ("GC", "CMX", 6, (1, 3, 5, 7, 9, 11)),
           "XAG": ("SI", "CMX", 5, (2, 4, 6, 8, 11)), "HG": ("HG", "CMX", 6, (2, 4, 6, 8, 11)), "ZC": ("ZC", "CBT", 6, (2, 4, 6, 8, 11)), "ZW": ("ZW", "CBT", 6, (2, 4, 6, 8, 11)),
           "ZS": ("ZS", "CBT", 6, (0, 2, 4, 6, 7, 8, 10)), "FF": ("ZQ", "CBT", 13, range(12))}


def kode_kontrak(akar, bursa, n, boleh, mulai):
    y, m, out = mulai.year, mulai.month - 1, []
    while len(out) < n:
        if m in boleh:
            out.append((f"{y}-{m + 1:02d}", f"{akar}{BLN[m]}{y % 100:02d}.{bursa}"))
        m += 1
        if m > 11:
            y, m = y + 1, 0
    return out


def b_kurva(yf):
    smua = {k: kode_kontrak(*v, x.NOW) for k, v in KONTRAK.items()}
    df = yf.download([t for l in smua.values() for _, t in l], period="1mo", interval="1d", group_by="ticker", auto_adjust=False, progress=False, threads=True)
    out = {}
    for k, l in smua.items():
        baris = []
        for b, t in l:
            try:
                c = df[t]["Close"].dropna()
                if len(c) and (x.NOW.date() - c.index[-1].date()).days < 8:
                    baris.append([b, g6(c.iloc[-1]), g6(c.iloc[-6]) if len(c) > 5 else None, g6(c.iloc[0]) if len(c) > 12 else None])
            except Exception:
                pass
        if len(baris) > 1:
            out[k] = baris
    if len(out) < 3:
        raise ValueError(f"cuma {list(out)}")
    return out


def peluang(ff, rapat, efektif):
    """Suku bunga tersirat sesudah tiap rapat FOMC dari kontrak fed funds 30 hari (100 - harga = rata-rata sebulan).
    ff: {"YYYY-MM": harga}; rapat: tanggal keputusan. Rapat di akhir bulan memakai kontrak bulan berikutnya bila bulan itu tanpa rapat."""
    out, pra, bln_rapat = [], efektif, {r[:7] for r in rapat}
    for r in sorted(rapat):
        y, m, d = map(int, r.split("-"))
        ini, nx = f"{y}-{m:02d}", (f"{y + 1}-01" if m == 12 else f"{y}-{m + 1:02d}")
        N = monthrange(y, m)[1]
        if nx in ff and nx not in bln_rapat:
            pasca = 100 - ff[nx]
        elif ini in ff and N - d >= 5:
            pasca = ((100 - ff[ini]) * N - pra * d) / (N - d)
        else:
            break
        out.append({"d": r, "pra": round(pra, 3), "pasca": round(pasca, 3), "langkah": round((pasca - pra) / 0.25, 3), "kum": round((pasca - efektif) / 0.25, 3)})
        pra = pasca
    return out


# ---------------------------------------------------------------- kalender korporasi
def b_ipo():
    out = {"up": [], "priced": [], "filed": []}
    for i in (0, 1):
        t = x.NOW + timedelta(days=28 * i)
        d = x.get_json(f"https://api.nasdaq.com/api/ipo/calendar?date={t:%Y-%m}", x.NAS).get("data") or {}
        ambil = lambda *k: next((v for v in (d.get(k[0]) or {},) for _ in [0] if v), {})
        for r in ((ambil("upcoming").get("upcomingTable") or {}).get("rows") or []):
            out["up"].append([r.get("expectedPriceDate"), r.get("proposedTickerSymbol"), r.get("companyName"), r.get("proposedExchange"), r.get("proposedSharePrice"), r.get("sharesOffered"), r.get("dollarValueOfSharesOffered")])
        for r in (ambil("priced").get("rows") or []):
            out["priced"].append([r.get("pricedDate"), r.get("proposedTickerSymbol"), r.get("companyName"), r.get("proposedExchange"), r.get("proposedSharePrice"), r.get("sharesOffered"), r.get("dollarValueOfSharesOffered")])
        for r in (ambil("filed").get("rows") or []):
            out["filed"].append([r.get("filedDate"), r.get("proposedTickerSymbol"), r.get("companyName"), None, None, None, r.get("dollarValueOfSharesOffered")])
    iso = lambda s: datetime.strptime(s, "%m/%d/%Y").strftime("%Y-%m-%d") if s and re.match(r"\d+/\d+/\d{4}$", s) else s
    for k in out:
        lihat, l = set(), []
        for r in out[k]:
            r[0] = iso(r[0])
            if (r[2], r[0]) not in lihat:
                lihat.add((r[2], r[0]))
                l.append(r)
        out[k] = sorted(l, key=lambda r: r[0] or "", reverse=k != "up")[:60]
    if not any(out.values()):
        raise ValueError("kalender IPO kosong")
    return out


def b_aksi():
    """Laba, dividen, dan stock split 12 hari ke depan (perusahaan di atas 2 miliar dolar untuk laba)."""
    laba, dvd, split = [], [], []
    for i in range(-1, 12):
        t = x.NOW + timedelta(days=i)
        if t.weekday() > 4:
            continue
        d = t.strftime("%Y-%m-%d")
        try:
            for r in ((x.get_json(f"https://api.nasdaq.com/api/calendar/earnings?date={d}", x.NAS).get("data") or {}).get("rows")) or []:
                mc = x.money(r.get("marketCap") or "") or 0
                if mc >= 2e9:
                    laba.append([d, r["symbol"], (r.get("name") or "")[:38], {"time-pre-market": "Bef-mkt", "time-after-hours": "Aft-mkt"}.get(r.get("time"), ""), x.money(r.get("epsForecast") or ""), x.money(r.get("lastYearEPS") or ""), int(x.money(r.get("noOfEsts") or "") or 0), round(mc / 1e9, 1), r.get("fiscalQuarterEnding")])
            for r in (((x.get_json(f"https://api.nasdaq.com/api/calendar/dividends?date={d}", x.NAS).get("data") or {}).get("calendar") or {}).get("rows")) or []:
                dvd.append([d, r.get("symbol"), (r.get("companyName") or "")[:38], r.get("dividend_Rate"), r.get("indicated_Annual_Dividend"), r.get("record_Date"), r.get("payment_Date")])
        except Exception as e:
            print(f"WARN aksi {d}: {type(e).__name__}: {e}")
        time.sleep(0.25)
    try:
        for r in ((x.get_json("https://api.nasdaq.com/api/calendar/splits", x.NAS).get("data") or {}).get("rows")) or []:
            split.append([r.get("executionDate"), r.get("symbol"), (r.get("name") or "")[:38], r.get("ratio")])
    except Exception as e:
        print(f"WARN split: {e}")
    if not laba and not dvd:
        raise ValueError("kalender korporasi kosong")
    laba.sort(key=lambda r: (r[0], -r[7]))
    simpan("dat/aksi.json", {"at": x.NOW.strftime(x.FMT), "laba": laba, "dvd": dvd[:700], "split": split[:80]})
    return [len(laba), len(dvd), len(split)]


# ---------------------------------------------------------------- makro
IMF = {"gdp": "NGDP_RPCH", "cpi": "PCPIPCH", "un": "LUR", "debt": "GGXWDG_NGDP", "ca": "BCA_NGDPD", "bal": "GGXCNL_NGDP", "size": "NGDPD"}
NEGARA = "USA CHN DEU JPN IND GBR FRA ITA CAN BRA RUS KOR AUS ESP MEX IDN TUR NLD SAU CHE POL TWN SWE ARG SGP MYS THA VNM PHL ZAF EURO".split()


def b_imf():
    y0, out = x.NOW.year - 4, {}
    for k, kode in IMF.items():
        v = (x.get_json(f"https://www.imf.org/external/datamapper/api/v1/{kode}").get("values") or {}).get(kode) or {}
        for n in NEGARA:
            r = [v.get(n, {}).get(str(y)) for y in range(y0, y0 + 9)]
            if any(q is not None for q in r):
                out.setdefault(n, {})[k] = [None if q is None else round(q, 1 if k == "size" else 2) for q in r]
        time.sleep(0.3)
    if len(out) < 10:
        raise ValueError("IMF kosong")
    return {"y0": y0, "d": out}


NM_BIS = {"US": "United States", "XM": "Euro Area", "GB": "United Kingdom", "JP": "Japan", "CA": "Canada", "AU": "Australia", "NZ": "New Zealand", "CH": "Switzerland", "SE": "Sweden", "NO": "Norway", "DK": "Denmark",
          "CN": "China", "IN": "India", "ID": "Indonesia", "KR": "South Korea", "TH": "Thailand", "MY": "Malaysia", "PH": "Philippines", "HK": "Hong Kong", "BR": "Brazil", "MX": "Mexico", "CL": "Chile", "CO": "Colombia",
          "PE": "Peru", "ZA": "South Africa", "TR": "Turkiye", "SA": "Saudi Arabia", "IL": "Israel", "PL": "Poland", "CZ": "Czechia", "HU": "Hungary", "RO": "Romania", "RU": "Russia"}


def urai_bis(teks, mulai):
    d = {}
    for r in csv.DictReader(io.StringIO(teks)):
        r = {k.split(":")[0].strip(): v for k, v in r.items() if k}
        a, t = (r.get("REF_AREA") or "").split(":")[0].strip(), r.get("TIME_PERIOD") or ""
        if (r.get("FREQ") or "").split(":")[0].strip() == "M" and a in NM_BIS and t >= mulai and r.get("OBS_VALUE") not in ("", None, "NaN"):
            d.setdefault(a, {})[t] = float(r["OBS_VALUE"])
    return d


def b_bunga():
    mulai = (x.NOW - timedelta(days=6 * 366)).strftime("%Y-%m")
    z = zipfile.ZipFile(io.BytesIO(x.get("https://data.bis.org/static/bulk/WS_CBPOL_csv_flat.zip", timeout=90)))
    d = urai_bis(z.read(z.namelist()[0]).decode("utf-8-sig"), mulai)
    if len(d) < 10:
        raise ValueError(f"cuma {len(d)} bank sentral")
    out = []
    for a, v in d.items():
        b = sorted(v)
        ubah = next((i for i in range(len(b) - 1, 0, -1) if abs(v[b[i]] - v[b[i - 1]]) > 0.004), None)
        out.append({"c": a, "n": NM_BIS[a], "at": b[-1], "h": [b[0], [v.get(q) for q in bulan(b[0], b[-1])]], "ubah": [b[ubah], round(v[b[ubah]] - v[b[ubah - 1]], 2)] if ubah else None})
    return sorted(out, key=lambda r: list(NM_BIS).index(r["c"]))


FRED_H = {"CPI YoY": ("CPIAUCSL", "yoy"), "Core CPI YoY": ("CPILFESL", "yoy"), "Core PCE YoY": ("PCEPILFE", "yoy"), "PPI Commodities YoY": ("PPIACO", "yoy"), "Unemployment Rate": ("UNRATE", ""), "Nonfarm Payrolls Chg K": ("PAYEMS", "diff"),
          "Avg Hourly Earnings YoY": ("CES0500000003", "yoy"), "Real GDP QoQ SAAR": ("A191RL1Q225SBEA", ""), "Retail Sales YoY": ("RSAFS", "yoy"), "Industrial Production YoY": ("INDPRO", "yoy"), "Housing Starts K": ("HOUST", ""),
          "Consumer Sentiment": ("UMCSENT", ""), "Initial Claims K": ("ICSA", "k"), "Fed Funds Rate": ("FEDFUNDS", ""), "10Y Treasury": ("GS10", ""), "2Y Treasury": ("GS2", ""), "10Y Breakeven": ("T10YIEM", ""), "M2 YoY": ("M2SL", "yoy"),
          "Fed Balance Sheet T": ("WALCL", "t"), "30Y Mortgage": ("MORTGAGE30US", ""), "HY OAS": ("BAMLH0A0HYM2", ""), "Personal Saving Rate": ("PSAVERT", ""), "Durable Goods YoY": ("DGORDER", "yoy"), "Job Openings K": ("JTSJOL", "")}


def ubah_seri(rows, cara):
    if cara == "yoy":
        p = dict(rows)
        return [(d, round((v / p[k] - 1) * 100, 2)) for d, v in rows for k in [f"{int(d[:4]) - 1}{d[4:]}"] if p.get(k)]
    if cara == "diff":
        return [(b[0], round(b[1] - a[1], 1)) for a, b in zip(rows, rows[1:])]
    return [(d, round(v / {"k": 1e3, "t": 1e6}.get(cara, 1), 3)) for d, v in rows]


def b_makro_h():
    mulai, out = f"{x.NOW.year - 11}-01-01", {}
    for k, (sid, cara) in FRED_H.items():
        x._FRED.pop(sid, None)  # blok lain menyimpan versi 800 hari
        r = x.fred_try(sid, 4400)
        if not r:
            continue
        per = {}
        for d, v in ubah_seri(r, cara):
            if d >= mulai:
                per[d[:7]] = v  # nilai terakhir di tiap bulan
        if len(per) > 6:
            out[k] = {"id": sid, "d": [[a, b] for a, b in sorted(per.items())]}
    if len(out) < 6:
        raise ValueError("FRED kosong")
    simpan("dat/makro.json", {"at": x.NOW.strftime(x.FMT), "d": out})
    return list(out)


def b_nyfed():
    d = x.get_json("https://markets.newyorkfed.org/api/rates/all/latest.json")["refRates"]
    return [{"k": r["type"], "d": r["effectiveDate"], "v": r["percentRate"], "p1": r.get("percentPercentile1"), "p99": r.get("percentPercentile99"), "vol": r.get("volumeInBillions")} for r in d if r.get("percentRate") is not None]


def b_lelang():
    """TreasuryDirect dulu; kalau kosong pakai FiscalData, yang kadang tertinggal beberapa minggu (tanggal tiap lelang ikut ditampilkan)."""
    f = lambda v: float(v) if v not in (None, "null", "") else None
    try:
        j = x.get_json(f"https://www.treasurydirect.gov/TA_WS/securities/search?format=json&dateFieldName=auctionDate&startDate={x.NOW - timedelta(days=45):%m/%d/%Y}&endDate={x.NOW:%m/%d/%Y}")
        out = [[r["auctionDate"][:10], r.get("type") or r.get("securityType"), r.get("term") or r.get("securityTerm"), f(r.get("highYield")) or f(r.get("highInvestmentRate")), f(r.get("bidToCoverRatio")), f(r.get("offeringAmount")),
                (r.get("issueDate") or "")[:10], r.get("cusip")] for r in j if r.get("auctionDate")]
    except Exception as e:
        print(f"WARN TreasuryDirect: {type(e).__name__}: {e}")
        out = []
    if not out:
        j = x.get_json("https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/od/auctions_query?sort=-auction_date&format=json&page%5Bnumber%5D=1&page%5Bsize%5D=80"
                       "&fields=auction_date,issue_date,security_type,security_term,high_yield,high_investment_rate,bid_to_cover_ratio,offering_amt,cusip")
        out = [[r["auction_date"], r["security_type"], r["security_term"], f(r["high_yield"]) or f(r["high_investment_rate"]), f(r["bid_to_cover_ratio"]), f(r["offering_amt"]), r["issue_date"], r["cusip"]] for r in j.get("data") or []]
    out = sorted((r for r in out if r[3] is not None), key=lambda r: r[0], reverse=True)[:70]
    if not out:
        raise ValueError("lelang kosong")
    return out


ETF = {"SPY": "S&P 500", "QQQ": "Nasdaq 100", "IWM": "Russell 2000", "DIA": "Dow Jones", "VTI": "US Total Market", "RSP": "S&P 500 Equal Wt", "VEA": "Developed ex-US", "VWO": "Emerging Markets", "EEM": "MSCI EM", "EFA": "MSCI EAFE",
       "EWJ": "Japan", "FXI": "China Large-Cap", "MCHI": "MSCI China", "KWEB": "China Internet", "EWT": "Taiwan", "EWY": "South Korea", "INDA": "India", "EIDO": "Indonesia", "EWZ": "Brazil", "EWG": "Germany", "EWU": "United Kingdom", "VGK": "Europe",
       "SMH": "Semiconductors", "SOXX": "PHLX Semi", "IGV": "Software", "ARKK": "ARK Innovation", "XBI": "Biotech", "KRE": "Regional Banks", "ITB": "Homebuilders", "JETS": "Airlines", "XOP": "Oil & Gas E&P", "GDX": "Gold Miners", "URA": "Uranium", "LIT": "Lithium",
       "TLT": "UST 20Y+", "IEF": "UST 7-10Y", "SHY": "UST 1-3Y", "TIP": "TIPS", "LQD": "IG Corporate", "HYG": "HY Corporate", "EMB": "EM USD Bonds", "AGG": "US Aggregate", "BIL": "T-Bill 1-3M", "MUB": "Municipals",
       "GLD": "Gold", "SLV": "Silver", "USO": "WTI Oil", "UNG": "Natural Gas", "DBA": "Agriculture", "CPER": "Copper", "IBIT": "Bitcoin", "ETHA": "Ethereum", "UUP": "US Dollar", "VNQ": "US REITs", "SCHD": "US Dividend", "MTUM": "Momentum", "QUAL": "Quality", "VLUE": "Value", "USMV": "Low Volatility"}

# simbol tambahan untuk grafik harian: kripto dan indeks dunia
CANDLE = {**{c: c + "-USD" for c in ("BTC", "ETH", "SOL", "BNB", "XRP", "DOGE", "ADA", "LINK", "AVAX", "DOT", "LTC")}, "UKX": "^FTSE", "DAX": "^GDAXI", "CAC": "^FCHI", "KOSPI": "^KS11", "NIFTY": "^NSEI",
          "AS51": "^AXJO", "STI": "^STI", "NZDUSD": "NZDUSD=X", "SMH": "SMH", "EEM": "EEM", "EIDO": "EIDO", "IEF": "IEF", "GDX": "GDX"}
OPSI = "SPY QQQ IWM NVDA AAPL MSFT AMZN GOOGL META TSLA AMD AVGO TSM MU NFLX PLTR COIN MSTR INTC ORCL JPM BAC XOM GLD TLT CRWD PANW ARM QCOM LLY".split()


def pasang(core, yf, block, ext, us, idx, lain):
    harga = {r.get("symbol"): r.get("value") for r in ((ext.get("us_ext") or {}).get("data") or [])}
    jam = x.NOW.hour  # di luar jam bursa datanya tidak berubah, jadi jarang diambil supaya repo tidak bengkak
    block("pasar1500", "Nasdaq / Yahoo", 0.9 if 13 <= jam <= 22 else 5.5, lambda: b_pasar(yf))
    aset = {**{k: t for k, t in lain.items() if not k.endswith("USDT")}, **us, **idx, **CANDLE}
    block("intra", "Yahoo", 1.9 if 1 <= jam <= 22 else 5.5, lambda: b_intra(yf, aset))
    block("musim", "Yahoo", 71, lambda: b_musim(yf, aset))
    block("candle2", "Yahoo", 5.5, lambda: x.b_ohlc(yf, CANDLE))
    block("opsi", "Yahoo", 2.9, lambda: b_opsi(yf, OPSI, harga))
    block("etf", "Yahoo", 0.9, lambda: x.b_series(core, [(s, n, s) for s, n in ETF.items()]))
    block("kurva_fut", "Yahoo / CME", 2.9, lambda: b_kurva(yf))
    block("ipo", "Nasdaq", 11.5, b_ipo)
    block("aksi", "Nasdaq", 11.5, b_aksi)
    block("imf", "IMF WEO", 167, b_imf)
    block("bunga", "BIS", 23.5, b_bunga)
    block("makro_10y", "FRED", 11.5, b_makro_h)
    block("nyfed", "New York Fed", 5.5, b_nyfed)
    block("lelang", "US Treasury", 5.5, b_lelang)

    def wirp():
        ff = {b: p for b, p, *_ in ext["kurva_fut"]["data"]["FF"]}
        efektif, hari = ext["fred"]["data"]["DFF"]["value"], x.NOW.strftime("%Y-%m-%d")
        r = peluang(ff, [d for d in ext["fomc"]["data"] if d >= hari], efektif)
        if not r:
            raise ValueError("kontrak fed funds kosong")
        return {"efektif": efektif, "rapat": r}
    block("wirp", "CME via Yahoo", 2.9, wirp)
