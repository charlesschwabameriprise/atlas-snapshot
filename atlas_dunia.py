"""Aset tambahan: saham IDX dan bursa dunia, indeks, komoditas, kurs, ETF; posisi spekulan CFTC; isi ETF; 250 koin CoinGecko.
Semua ditulis ke dat/ (dan candle ke ohlc/), supaya snapshot utama tetap kecil. Yang gagal diambil dibiarkan kosong, tidak ditebak."""
import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor

import atlas_extra as x
from atlas_pasar import ETF, g6, simpan

IDX = """BRIS BBTN BDMN BNGA NISP PNBN BTPS ARTO BJBR BJTM MEGA BNLI EXCL ISAT TOWR TBIG MTEL EMTK SCMA MNCN ACES MAPI MAPA ERAA LPPF RALS MIDI MYOR
ULTJ ROTI SIDO CMRY JPFA GGRM HMSP WIIM CLEO GOOD ADMR AADI PTBA ITMG INDY HRUM BUMI BYAN DOID ENRG MEDC ELSA AKRA RAJA ESSA PGEO DEWA DSSA INCO TINS
MBMA NCKL BRMS ARCI PSAB SMGR INTP INKP TKIM ISSP JSMR WIKA PTPP ADHI SSIA BSDE CTRA PWON SMRA LPKR PANI CBDK DMAS KIJA AUTO DRMA SMSM GJTL AALI LSIP
SSMS DSNG TAPG SIMP HEAL MIKA SILO PRDA BUKA DCII MTDL BIRD ASSA GIAA TMAS SMDR CUAN PTRO WIFI BELI AVIA MARK IMPC FILM MSIN""".split()
# akhiran Yahoo -> kode negara di terminal
BURSA = {"T": "JP", "HK": "HK", "SS": "CH", "SZ": "CH", "KS": "KS", "TW": "TT", "NS": "IN", "SI": "SP", "AX": "AU", "PA": "FP", "DE": "GR", "AS": "NA",
         "SW": "SW", "L": "LN", "CO": "DC", "MC": "SM", "MI": "IM", "SR": "AB", "SA": "BZ", "TO": "CN", "KL": "MK", "BK": "TB"}
SAHAM = """7203.T 6758.T 8306.T 6861.T 9984.T 8035.T 7974.T 9983.T 6501.T 4063.T 0700.HK 9988.HK 3690.HK 1810.HK 1211.HK 0939.HK 1299.HK 0005.HK 0388.HK
0941.HK 600519.SS 300750.SZ 601398.SS 601857.SS 005930.KS 000660.KS 373220.KS 005380.KS 2330.TW 2317.TW 2454.TW RELIANCE.NS TCS.NS HDFCBANK.NS INFY.NS
ICICIBANK.NS D05.SI O39.SI U11.SI BHP.AX CBA.AX CSL.AX MC.PA OR.PA RMS.PA TTE.PA AIR.PA SU.PA SAP.DE SIE.DE ALV.DE DTE.DE MBG.DE VOW3.DE RHM.DE ASML.AS
NESN.SW RO.SW NOVN.SW AZN.L SHEL.L HSBA.L ULVR.L BP.L RIO.L GSK.L NOVO-B.CO SAN.MC ITX.MC ENI.MI RACE.MI UCG.MI 2222.SR VALE3.SA PETR4.SA RY.TO SHOP.TO
1155.KL PTT.BK""".split()
INDEKS = {"SPTSX": ("S&P/TSX Canada", "^GSPTSE"), "MEXBOL": ("IPC Mexico", "^MXX"), "IBEX": ("IBEX 35 Spain", "^IBEX"), "FTSEMIB": ("FTSE MIB Italy", "FTSEMIB.MI"),
          "AEX": ("AEX Netherlands", "^AEX"), "SMI": ("SMI Switzerland", "^SSMI"), "OMX": ("OMX Stockholm 30", "^OMX"), "SXXP": ("STOXX Europe 600", "^STOXX"),
          "FBMKLCI": ("FBM KLCI Malaysia", "^KLSE"), "SETIDX": ("SET Thailand", "^SET.BK"), "PCOMP": ("PSEi Philippines", "PSEI.PS"), "NZSE50": ("NZX 50", "^NZ50"),
          "TA125": ("TA-125 Israel", "^TA125.TA"), "XU100": ("BIST 100 Turkey", "XU100.IS"), "SASEIDX": ("Tadawul Saudi", "^TASI.SR"), "MERVAL": ("Merval Argentina", "^MERV"),
          "SENSEX": ("BSE Sensex", "^BSESN"), "HSCEI": ("HS China Ent.", "^HSCE"), "KOSDAQ": ("KOSDAQ", "^KQ11"), "W5000": ("Wilshire 5000", "^W5000"),
          "MID": ("S&P MidCap 400", "^MID"), "SML": ("S&P SmallCap 600", "^SP600"), "OEX": ("S&P 100", "^OEX"), "NYA": ("NYSE Composite", "^NYA"),
          "TRAN": ("Dow Transports", "^DJT"), "UTIL": ("Dow Utilities", "^DJU"), "BKX": ("KBW Bank", "^BKX"),
          # Negara yang indeksnya tidak tersedia gratis memakai ETF negaranya, dalam dolar
          "EPOL": ("Poland (ETF EPOL, USD)", "EPOL"), "EZA": ("South Africa (ETF EZA, USD)", "EZA"), "ECH": ("Chile (ETF ECH, USD)", "ECH"), "EPU": ("Peru (ETF EPU, USD)", "EPU"), "VNM": ("Vietnam (ETF VNM, USD)", "VNM"), "QAT": ("Qatar (ETF QAT, USD)", "QAT"), "UAE": ("UAE (ETF UAE, USD)", "UAE"), "KWT": ("Kuwait (ETF KWT, USD)", "KWT"), "NORW": ("Norway (ETF NORW, USD)", "NORW"), "EDEN": ("Denmark (ETF EDEN, USD)", "EDEN"), "EFNL": ("Finland (ETF EFNL, USD)", "EFNL"), "EWO": ("Austria (ETF EWO, USD)", "EWO"), "EWK": ("Belgium (ETF EWK, USD)", "EWK"), "GREK": ("Greece (ETF GREK, USD)", "GREK"), "EIRL": ("Ireland (ETF EIRL, USD)", "EIRL"), "COLO": ("Colombia (ETF COLO, USD)", "COLO"), "THD": ("Thailand (ETF THD, USD)", "THD"), "EPHE": ("Philippines (ETF EPHE, USD)", "EPHE"), "KSA": ("Saudi Arabia (ETF KSA, USD)", "KSA"), "ARGT": ("Argentina (ETF ARGT, USD)", "ARGT"),
          "ES1": ("S&P 500 E-mini Fut", "ES=F"), "NQ1": ("Nasdaq-100 E-mini Fut", "NQ=F"), "YM1": ("Dow E-mini Fut", "YM=F"), "RTY1": ("Russell 2000 Fut", "RTY=F"),
          "ZT1": ("UST 2Y Note Fut", "ZT=F"), "ZF1": ("UST 5Y Note Fut", "ZF=F"), "ZN1": ("UST 10Y Note Fut", "ZN=F"), "ZB1": ("UST 30Y Bond Fut", "ZB=F")}
# Akhiran 1 = kontrak terdekat; tanpa itu SM, LH, dan CC menabrak saham SM Energy, Labcorp, dan koin Canton
KOMO = {"RB1": ("RBOB Gasoline", "RB=F", "USD/gal"), "HO1": ("Heating Oil", "HO=F", "USD/gal"), "SB1": ("Sugar No.11", "SB=F", "USd/lb"), "CC1": ("Cocoa", "CC=F", "USD/t"),
        "CT1": ("Cotton No.2", "CT=F", "USd/lb"), "LC1": ("Live Cattle", "LE=F", "USd/lb"), "LH1": ("Lean Hogs", "HE=F", "USd/lb"), "FC1": ("Feeder Cattle", "GF=F", "USd/lb"),
        "BO1": ("Soybean Oil", "ZL=F", "USd/lb"), "SM1": ("Soybean Meal", "ZM=F", "USD/st"), "OAT1": ("Oats", "ZO=F", "USd/bu"), "RR1": ("Rough Rice", "ZR=F", "USD/cwt"),
        "ALU1": ("Aluminum", "ALI=F", "USD/t"), "OJ1": ("Orange Juice", "OJ=F", "USd/lb"), "KW1": ("KC HRW Wheat", "KE=F", "USd/bu")}
KURS = {**{p: p + "=X" for p in "EURJPY GBPJPY EURGBP EURCHF AUDJPY CHFJPY CADJPY EURAUD GBPAUD AUDNZD EURIDR SGDIDR".split()},
        **{"USD" + c: c + "=X" for c in "DKK CZK HUF ILS SAR AED EGP NGN PKR BDT CLP COP PEN ARS RUB KZT CNH KWD QAR LKR RON".split()}}
# CFTC, laporan Legacy Futures Only
COT = {"088691": "XAU", "084691": "XAG", "085692": "HG", "076651": "XPT", "075651": "XPD", "067651": "WTI", "023651": "NG", "111659": "RB1", "022651": "HO1",
       "002602": "ZC", "001602": "ZW", "005602": "ZS", "083731": "KC", "080732": "SB1", "073732": "CC1", "033661": "CT1", "057642": "LC1", "054642": "LH1", "007601": "BO1",
       "099741": "EURUSD", "096742": "GBPUSD", "097741": "USDJPY", "092741": "USDCHF", "090741": "USDCAD", "232741": "AUDUSD", "112741": "NZDUSD", "095741": "USDMXN",
       "098662": "DXY", "13874A": "SPX", "209742": "NDX", "239742": "RUT", "124603": "DJI", "1170E1": "VIX", "042601": "US2Y", "044601": "US5Y", "043602": "US10Y",
       "020601": "US30Y", "133741": "BTC", "146021": "ETH"}


def daftar():
    """kode terminal -> (nama bawaan, kode Yahoo, kelas, satuan)"""
    o = {k: (None, k + ".JK", "idx", "IDR") for k in IDX}
    for t in SAHAM:
        a, b = t.rsplit(".", 1)
        o[f"{a}.{BURSA[b]}"] = (None, t, "saham", None)
    # Isi ETF dunia ikut dipantau, supaya tiap baris isi dana punya harga
    for e in lama("dat/isi_etf.json").get("d", {}).values():
        for q in e.get("isi", []):
            m = re.fullmatch(r"([A-Z0-9-]{1,12})\.([A-Z]{1,2})", q[0].replace(".KQ", ".KS"))
            if m and m[2] in BURSA:
                o.setdefault(f"{m[1]}.{BURSA[m[2]]}", (q[1], m[0], "saham", None))
    o.update({k: (n, t, "indeks", None) for k, (n, t) in INDEKS.items()})
    o.update({k: (n, t, "komo", u) for k, (n, t, u) in KOMO.items()})
    o.update({k: (k[:3] + "/" + k[3:], t, "fx", None) for k, t in KURS.items()})
    return o


def berkas(k):
    return k.replace(".", "-")


def ringkas(core, tutup, vol):
    """Angka turunan dari harga penutupan; rumusnya sama dengan aset utama."""
    p, last, a = core["pct_chg"], tutup[-1], tutup[-252:]
    ref = lambda n: tutup[-1 - n] if len(tutup) > n else None
    hi, lo = max(a), min(a)
    s50 = sum(tutup[-50:]) / 50 if len(tutup) >= 50 else None
    s200 = sum(tutup[-200:]) / 200 if len(tutup) >= 200 else None
    v20 = [v for v in vol[-21:-1] if v]
    return {"value": g6(last), "pct": p(last, ref(1)), "pct_5d": p(last, ref(5)), "pct_30d": p(last, ref(21)), "pct_90d": p(last, ref(63)),
            "pct_1y": p(last, ref(251)) if len(tutup) > 251 else None, "rsi_14": core["calc_rsi_14"](tutup), "vol_30d": core["calc_vol"](tutup, 30),
            "high_52w": g6(hi), "low_52w": g6(lo), "pos_52w": round((last - lo) / (hi - lo) * 100, 1) if hi > lo else None, "dd_52w_pct": p(last, hi),
            "sma_50": g6(s50) if s50 else None, "sma_200": g6(s200) if s200 else None, "vs_sma50_pct": p(last, s50) if s50 else None,
            "vs_sma200_pct": p(last, s200) if s200 else None, "vol": int(vol[-1] or 0), "rvol": round(vol[-1] / (sum(v20) / len(v20)), 2) if v20 and vol[-1] else None,
            "sparkline": [g6(v) for v in tutup[-30:]]}


def lama(f):
    try:
        with open(f) as h:
            return json.load(h)
    except Exception:
        return {}


def b_dunia(core, yf):
    D, out = daftar(), {}
    dasar, tik = lama("dat/dunia_info.json").get("d", {}), [v[1] for v in D.values()]
    tulis = not os.path.exists("ohlc/ZB1.json") or time.time() - (lama("ohlc/ZB1.json").get("s") or 0) > 23 * 3600
    df = yf.download(tik, period="2y", interval="1d", group_by="ticker", auto_adjust=False, progress=False, threads=True)
    for k, (nama, t, kls, sat) in D.items():
        try:
            h = df[t]
            h = h[h["Close"].notna()]
            if len(h) < 30:
                print(f"WARN dunia {k}: {len(h)} batang")
                continue
            r = ringkas(core, [float(v) for v in h["Close"]], [float(v) if v == v else 0 for v in h["Volume"]])
            thn = [float(v) for d, v in zip(h.index, h["Close"]) if d.year < h.index[-1].year]
            i = dasar.get(k) or {}
            out[k] = {"name": nama or i.get("name") or k, "kls": kls, "tgl": h.index[-1].strftime("%Y-%m-%d"), **r, "ytd_pct": core["pct_chg"](r["value"], thn[-1]) if thn else None,
                      **({"cur": sat} if sat else {}), **{a: b for a, b in i.items() if b is not None and a != "name"}}
            if tulis or not os.path.exists(f"ohlc/{berkas(k)}.json"):
                bars = x.rapikan([[int(d.timestamp()) // 86400 * 86400] + [g6(q[c]) for c in ("Open", "High", "Low", "Close")] + [int(q["Volume"]) if q["Volume"] == q["Volume"] else 0] for d, q in h.iterrows()])
                simpan(f"ohlc/{berkas(k)}.json", {"sym": k, "at": x.NOW.strftime(x.FMT), "s": int(time.time()), "src": "Yahoo", "bars": bars})
        except Exception as e:
            print(f"WARN dunia {k}: {type(e).__name__} {e}")
    if len(out) < len(D) // 2:
        raise ValueError(f"cuma {len(out)} dari {len(D)}")
    simpan("dat/dunia.json", {"at": x.NOW.strftime(x.FMT), "d": out})
    return len(out), len(D)


def b_info(core, yf):
    """Nama lengkap, valuasi, dan profil singkat saham tambahan."""
    def satu(q):
        k, (_n, t, _k, _s) = q
        try:
            tk = yf.Ticker(t)
            i = tk.info or {}
            nm = (i.get("longName") or i.get("shortName") or "").replace("PT ", "").replace(" Tbk", "").replace("(Persero)", "").strip()
            if not nm:
                return None
            return k, {"name": nm[:40], **core["fetch_fundamentals"](tk), "industri": i.get("industry"), "web": i.get("website"), "kota": i.get("city"), "negara": i.get("country"),
                       "emp": i.get("fullTimeEmployees"), "profil": (i.get("longBusinessSummary") or "")[:700] or None}
        except Exception as e:
            print(f"WARN info {k}: {type(e).__name__}")
    with ThreadPoolExecutor(5) as ex:
        o = dict(r for r in ex.map(satu, [q for q in daftar().items() if q[1][2] in ("idx", "saham")]) if r)
    if len(o) < 60:
        raise ValueError(f"cuma {len(o)}")
    simpan("dat/dunia_info.json", {"at": x.NOW.strftime(x.FMT), "d": o})
    return len(o), 0


def urai_cot(rows):
    """Baris Socrata -> {kode: [[tanggal, OI, spek_long, spek_short, dagang_long, dagang_short, kecil_long, kecil_short], ...]} urut lama ke baru"""
    o = {}
    f = ("open_interest_all", "noncomm_positions_long_all", "noncomm_positions_short_all", "comm_positions_long_all", "comm_positions_short_all", "nonrept_positions_long_all", "nonrept_positions_short_all")
    for r in rows:
        k = COT.get((r.get("cftc_contract_market_code") or "").strip())
        if k and all(r.get(c) not in (None, "") for c in f):
            o.setdefault(k, {})[r["report_date_as_yyyy_mm_dd"][:10]] = [int(float(r[c])) for c in f]
    return {k: [[d, *v] for d, v in sorted(q.items())] for k, q in o.items()}


def b_cot():
    import urllib.parse as u
    dari = f"{x.NOW.year - 3}-{x.NOW:%m-%d}"
    q = {"$where": f"cftc_contract_market_code in({','.join(repr(k) for k in COT)}) and report_date_as_yyyy_mm_dd > '{dari}'", "$limit": "20000", "$order": "report_date_as_yyyy_mm_dd"}
    d = urai_cot(x.get_json("https://publicreporting.cftc.gov/resource/6dca-aqww.json?" + u.urlencode(q)))
    if len(d) < 15:
        raise ValueError(f"cuma {len(d)} pasar")
    simpan("dat/cot.json", {"at": x.NOW.strftime(x.FMT), "d": d})
    return len(d), max(v[-1][0] for v in d.values())


def b_isi_etf(yf):
    def satu(s):
        try:
            t = yf.Ticker(s)
            i, o = t.info or {}, {}
            o.update(n=i.get("longName"), kat=i.get("category"), kel=i.get("fundFamily"), aum=i.get("totalAssets"), nav=i.get("navPrice"), er=i.get("netExpenseRatio"),
                     yl=i.get("yield"), beta=i.get("beta3Year"), y3=i.get("threeYearAverageReturn"), y5=i.get("fiveYearAverageReturn"), pe=i.get("trailingPE"), adv=i.get("averageVolume"),
                     mulai=i.get("fundInceptionDate"), ket=(i.get("longBusinessSummary") or "")[:600] or None)
            try:
                f = t.funds_data
                h = f.top_holdings
                o["isi"] = [[str(a), str(r["Name"]), round(float(r["Holding Percent"]) * 100, 2)] for a, r in h.iterrows()]
                o["sek"] = {a: round(float(b) * 100, 1) for a, b in (f.sector_weightings or {}).items() if b}
                o["kls"] = {a: round(float(b) * 100, 1) for a, b in (f.asset_classes or {}).items() if b}
            except Exception as e:
                print(f"WARN isi {s}: {type(e).__name__}")
            return s, {a: b for a, b in o.items() if b not in (None, [], {})}
        except Exception as e:
            print(f"WARN etf {s}: {type(e).__name__}")
    with ThreadPoolExecutor(5) as ex:
        d = dict(r for r in ex.map(satu, dict.fromkeys([*ETF, *(f"XL{c}" for c in "KFIEVYPUBC"), "XLRE", *x.STYLE, "VXX", "FBTC"])) if r)
    if sum(bool(v.get("aum")) for v in d.values()) < 20:
        raise ValueError("isi ETF kosong")
    simpan("dat/isi_etf.json", {"at": x.NOW.strftime(x.FMT), "d": d})
    return len(d), sum(bool(v.get("isi")) for v in d.values())


def b_koin():
    j = x.get_json("https://api.coingecko.com/api/v3/coins/markets?vs_currency=usd&order=market_cap_desc&per_page=250&page=1&sparkline=false&price_change_percentage=1h,24h,7d,30d,200d,1y")
    if len(j) < 100:
        raise ValueError("koin kosong")
    c = lambda q, p: g6(q.get(f"price_change_percentage_{p}_in_currency"))
    rows = [[q["id"], q["symbol"].upper(), q["name"], q["market_cap_rank"], g6(q["current_price"]), q["market_cap"], q["fully_diluted_valuation"], q["total_volume"], q["circulating_supply"],
             q["total_supply"], q["max_supply"], g6(q["ath"]), (q["ath_date"] or "")[:10], g6(q["atl"]), (q["atl_date"] or "")[:10], c(q, "1h"), c(q, "24h"), c(q, "7d"), c(q, "30d"), c(q, "200d"), c(q, "1y")] for q in j]
    simpan("dat/koin.json", {"at": x.NOW.strftime(x.FMT), "rows": rows})
    return len(rows), rows[0][1]


def urai_koin(j):
    m, L, kom, dev = j.get("market_data") or {}, j.get("links") or {}, j.get("community_data") or {}, j.get("developer_data") or {}
    tk = [[t["market"]["name"], t["base"][:12] + "/" + t["target"][:12], g6((t.get("converted_last") or {}).get("usd")), round((t.get("converted_volume") or {}).get("usd") or 0), t.get("bid_ask_spread_percentage") and round(t["bid_ask_spread_percentage"], 3), t.get("trust_score")] for t in (j.get("tickers") or [])[:30]]
    return {"id": j["id"], "n": j["name"], "ket": ((j.get("description") or {}).get("en") or "").replace("\r\n", " ")[:1200], "kat": [k for k in (j.get("categories") or []) if k][:8], "algo": j.get("hashing_algorithm"),
            "blok": j.get("block_time_in_minutes"), "lahir": j.get("genesis_date"), "web": next((u for u in L.get("homepage") or [] if u), None), "wp": L.get("whitepaper") or None,
            "kode": next((u for u in (L.get("repos_url") or {}).get("github") or [] if u), None), "up": j.get("sentiment_votes_up_percentage"), "bintang": dev.get("stars"), "garpu": dev.get("forks"),
            "komit": dev.get("commit_count_4_weeks"), "reddit": kom.get("reddit_subscribers") or None, "tvl": ((m.get("total_value_locked") or {}) or {}).get("usd"), "pasar": tk}


def b_koin_rinci():
    """Profil tiap koin, dicicil 5 per putaran karena jatah gratis CoinGecko kecil."""
    semua, koin, t = lama("dat/koin_rinci.json").get("d", {}), lama("dat/koin.json").get("rows", [])[:80], time.time()
    antre = sorted((r for r in koin if t - (semua.get(r[1], {}).get("t") or 0) > 20 * 3600), key=lambda r: (semua.get(r[1], {}).get("t") or 0, r[3] or 999))[:5]
    n = 0
    for r in antre:
        time.sleep(13)
        try:
            semua[r[1]] = {**urai_koin(x.get_json(f"https://api.coingecko.com/api/v3/coins/{r[0]}?localization=false&tickers=true&market_data=true&community_data=true&developer_data=true&sparkline=false")), "t": int(t)}
            n += 1
        except Exception as e:
            print(f"WARN koin {r[1]}: {e}")
            break
    if antre and not n:
        raise ValueError("profil koin gagal")
    if n:
        simpan("dat/koin_rinci.json", {"at": x.NOW.strftime(x.FMT), "d": semua})
    return len(semua), n


BENTROK = set("ES NQ YM RTY ZN CL GC ZC ZS ZW TW BR".split())  # harus sama dengan BENTROK di terminal


def nama_candle(sym):
    """Saham yang kodenya sama dengan komoditas/futures (ZS, ES) disimpan sebagai ZS-US."""
    return f"{sym}-US" if sym in BENTROK else sym


def batang(h):
    return x.rapikan([[int(d.timestamp()) // 86400 * 86400] + [g6(float(q[c])) for c in ("Open", "High", "Low", "Close")] + [int(q["Volume"]) if q["Volume"] == q["Volume"] else 0] for d, q in h.iterrows() if q["Close"] == q["Close"]])


def b_candle_luas(core, yf, maks=420):
    """Candle 2 tahun untuk semua saham di pasar.json. Berkas besar digilir, dat/harian.json menyambung sesi terbaru untuk semuanya."""
    P = lama("dat/pasar.json"); S, H = [r[0] for r in P.get("rows", [])], lama("dat/harian.json")
    inti = {f[:-5] for f in os.listdir("ohlc") if f.endswith(".json")}
    berkas_ = {s: nama_candle(s) for s in S}
    umur = lambda f: os.path.exists(f) and '"luas":1' in open(f).read(120)
    antre = []
    for s in S:
        f = f"ohlc/{berkas_[s]}.json"
        if berkas_[s] not in inti:
            antre.append((0, s))
        elif umur(f):
            antre.append((json.loads(open(f).read())["s"], s))
    sesi_baru, t = H.get("sesi") != P.get("sesi"), time.time()
    kosong = [s for a, s in sorted(antre) if a == 0]
    giliran = kosong[:maks] or ([s for a, s in sorted(antre) if t - a > 6 * 86400][:320] if sesi_baru else [])
    luas = [s for _, s in antre]
    n = 0
    if giliran:
        df = yf.download(giliran, period="2y", interval="1d", group_by="ticker", auto_adjust=False, progress=False, threads=True)
        for s in giliran:
            try:
                b = batang(df[s])
                if len(b) < 5:
                    continue
                simpan(f"ohlc/{berkas_[s]}.json", {"luas": 1, "sym": s, "at": x.NOW.strftime(x.FMT), "s": int(t), "src": "Yahoo", "bars": b})
                n += 1
            except Exception as e:
                print(f"WARN candle {s}: {type(e).__name__} {e}")
    if sesi_baru and luas:
        df, d = yf.download(luas, period="1mo", interval="1d", group_by="ticker", auto_adjust=False, progress=False, threads=True), {}
        for s in luas:
            try:
                b = batang(df[s])[-12:]
                if b:
                    d[berkas_[s]] = b
            except Exception:
                pass
        if len(d) > len(luas) // 2:
            simpan("dat/harian.json", {"at": x.NOW.strftime(x.FMT), "sesi": P.get("sesi"), "d": d})
    return len(luas) - len(kosong) + n, len(kosong) - n


def cocok_koin(b, harga):
    """Harga akhirnya harus dekat harga sekarang dan tidak basi: kode koin sering dipakai dua koin, dan koin yang dicabut dari bursa berhenti di tengah jalan."""
    return bool(b) and len(b) > 5 and abs(b[-1][4] / harga - 1) < .25 and time.time() - b[-1][0] < 4 * 86400


def b_candle_inti(yf):
    """Kurs, ETF, indeks, dan volatilitas yang tampil di terminal tapi belum punya berkas candle."""
    T = {k: t for k, _, t in x.FX_EXT + x.INDEX_EXT} | {k: k for k in ETF} | {q["sym"]: "^" + q["sym"] for q in lama("atlas_snapshot.json").get("ext", {}).get("vol_idx", {}).get("data", [])}
    T = {k: t for k, t in T.items() if not os.path.exists(f"ohlc/{k}.json") or "\"inti\":1" in open(f"ohlc/{k}.json").read(120)}
    antre = {k: t for k, t in T.items() if time.time() - (lama(f"ohlc/{k}.json").get("s") or 0) > 20 * 3600}
    n = 0
    if antre:
        df = yf.download(list(antre.values()), period="2y", interval="1d", group_by="ticker", auto_adjust=False, progress=False, threads=True)
        for k, t in antre.items():
            try:
                b = batang(df[t])
                if len(b) > 5:
                    simpan(f"ohlc/{k}.json", {"inti": 1, "sym": k, "at": x.NOW.strftime(x.FMT), "s": int(time.time()), "src": "Yahoo", "bars": b}); n += 1
                else:
                    print(f"WARN candle inti {k}: {len(b)} batang")
            except Exception as e:
                print(f"WARN candle inti {k}: {type(e).__name__} {e}")
    for c in lama("atlas_snapshot.json").get("crypto", []):
        k = c["symbol"]
        if not os.path.exists(f"ohlc/{k}.json") or time.time() - (lama(f"ohlc/{k}.json").get("s") or 9e9) > 20 * 3600:
            src, b = batang_koin([None, k, None, None, c["value"]])
            if b:
                simpan(f"ohlc/{k}.json", {"sym": k, "at": x.NOW.strftime(x.FMT), "s": int(time.time()), "src": src, "bars": b}); n += 1
    return n, len(antre)


def batang_koin(r):
    """Binance dulu, lalu Coinbase, lalu CoinGecko (hanya harga tutup)."""
    sym, cocok = r[1], lambda b: cocok_koin(b, r[4])
    try:
        b = [[int(q[0] // 1000)] + [g6(float(v)) for v in q[1:5]] + [int(float(q[5]))] for q in x.get_json(f"https://data-api.binance.vision/api/v3/klines?symbol={sym}USDT&interval=1d&limit=730")]
        if cocok(b):
            return "Binance", b
    except Exception:
        pass
    try:
        b = [[q[0], g6(q[3]), g6(q[2]), g6(q[1]), g6(q[4]), int(q[5])] for q in reversed(x.get_json(f"https://api.exchange.coinbase.com/products/{sym}-USD/candles?granularity=86400"))]
        if cocok(b):
            return "Coinbase", b
    except Exception:
        pass
    return None, None


def b_koin_candle(yf, maks=130, gecko=8):
    """Candle harian 250 koin terbesar di ohlc/K-<KODE>.json."""
    R, t, n, sisa = [r for r in lama("dat/koin.json").get("rows", []) if re.fullmatch(r"[A-Z0-9]{1,10}", r[1] or "") and r[4]], time.time(), 0, []
    seen = set()
    R = [r for r in R if not (r[1] in seen or seen.add(r[1]))]
    antre = sorted((lama(f"ohlc/K-{r[1]}.json").get("s") or 0, i) for i, r in enumerate(R))
    antre = [R[i] for a, i in antre if t - a > 20 * 3600][:maks]
    with ThreadPoolExecutor(5) as ex:
        hasil = list(ex.map(batang_koin, antre))
    for r, (src, b) in zip(antre, hasil):
        if b:
            simpan(f"ohlc/K-{r[1]}.json", {"sym": r[1], "at": x.NOW.strftime(x.FMT), "s": int(t), "src": src, "bars": b}); n += 1
        else:
            sisa.append(r)
    if sisa:
        df, lagi = yf.download([r[1] + "-USD" for r in sisa], period="2y", interval="1d", group_by="ticker", auto_adjust=False, progress=False, threads=True), []
        for r in sisa:
            try:
                b = batang(df[r[1] + "-USD"])
            except Exception:
                b = None
            if cocok_koin(b, r[4]):
                simpan(f"ohlc/K-{r[1]}.json", {"sym": r[1], "at": x.NOW.strftime(x.FMT), "s": int(t), "src": "Yahoo", "bars": b}); n += 1
            else:
                lagi.append(r)
        sisa = lagi
    for r in sisa[:gecko]:
        time.sleep(9)
        try:
            j = x.get_json(f"https://api.coingecko.com/api/v3/coins/{r[0]}/market_chart?vs_currency=usd&days=365&interval=daily")
            p, v = j["prices"], {int(a) // 86400000: b for a, b in j.get("total_volumes", [])}
            b = [[int(q[0]) // 86400000 * 86400, g6(p[max(0, i - 1)][1]), g6(max(q[1], p[max(0, i - 1)][1])), g6(min(q[1], p[max(0, i - 1)][1])), g6(q[1]), int(v.get(int(q[0]) // 86400000) or 0)] for i, q in enumerate(p)]
            if len(b) > 5:
                simpan(f"ohlc/K-{r[1]}.json", {"sym": r[1], "at": x.NOW.strftime(x.FMT), "s": int(t), "src": "CoinGecko, harga tutup", "tutup": 1, "bars": b}); n += 1
        except Exception as e:
            print(f"WARN candle koin {r[1]}: {e}")
            break
    return n, len(sisa)


def pasang(core, yf, block):
    import atlas_lapkeu as al
    block("lapkeu", "SEC EDGAR XBRL", 71, al.b_lapkeu)
    block("dunia_info", "Yahoo", 23.4, lambda: b_info(core, yf))
    block("dunia", "Yahoo", 0.15, lambda: b_dunia(core, yf))
    block("cot", "CFTC", 11.5, b_cot)
    block("isi_etf", "Yahoo", 23.4, lambda: b_isi_etf(yf))
    block("koin", "CoinGecko", 0.4, b_koin)
    block("candle_luas", "Yahoo", 0.05, lambda: b_candle_luas(core, yf))
    block("candle_inti", "Yahoo", 0.05, lambda: b_candle_inti(yf))
    block("koin_candle", "Binance / Coinbase", 0.05, lambda: b_koin_candle(yf))
    block("koin_rinci", "CoinGecko", 0.4, b_koin_rinci)
