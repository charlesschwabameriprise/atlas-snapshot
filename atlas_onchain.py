"""Data untuk layar visual: on-chain BTC dan ETH sejak awal, DeFi, sebaran node Bitcoin, ekonomi dan produksi komoditas semua negara, bencana alam.
Tiap deret diambil sendiri-sendiri. Yang gagal tetap memakai isi lama dari putaran sebelumnya, tidak ditebak."""
import csv
import io
import json
import time
from datetime import datetime, timezone

import atlas_extra as x
from atlas_dunia import lama
from atlas_pasar import g6, simpan

HARI = 86400
CM = "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics"
# kunci pendek -> metrik Coin Metrics (edisi komunitas)
METRIK = {"px": "PriceUSD", "mvrv": "CapMVRVCur", "mc": "CapMrktCurUSD", "adr": "AdrActCnt", "tx": "TxCnt", "fee": "FeeTotNtv", "hr": "HashRate", "iss": "IssTotUSD", "sup": "SplyCur",
          "xin": "FlowInExUSD", "xout": "FlowOutExUSD", "xsup": "SplyExNtv", "bal": "AdrBalCnt", "roi1y": "ROI1yr"}
BC = {"px": "market-price", "mvrv": "mvrv", "hr": "hash-rate", "rev": "miners-revenue", "adr": "n-unique-addresses", "tx": "n-transactions", "feeusd": "transaction-fees-usd",
      "vol": "estimated-transaction-volume-usd", "utxo": "utxo-count", "diff": "difficulty", "nvts": "nvts", "sup": "total-bitcoins"}


def urai_cm(rows, m):
    """[{time, metrik}] -> {hari: nilai}"""
    o = {}
    for r in rows:
        v = r.get(m)
        if v not in (None, ""):
            o[int(datetime.strptime(r["time"][:10], "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp() // HARI)] = float(v)
    return o


def seri_cm(aset, m):
    u, o = f"{CM}?assets={aset}&metrics={m}&frequency=1d&page_size=10000&paging_from=start", {}
    for _ in range(3):
        j = x.get_json(u)
        o.update(urai_cm(j.get("data") or [], m))
        u = j.get("next_page_url")
        if not u:
            break
    return o


def urai_bc(j):
    o = {}
    for q in j.get("values") or []:
        if q.get("y") is not None:
            o[int(q["x"] // HARI)] = float(q["y"])
    return o


def rata(d, hari, n, kali=1):
    """Rata-rata bergerak n hari atas kamus {hari: nilai}; kosong bila jendelanya belum penuh 90%."""
    o, t, k = {}, 0.0, 0
    for h in hari:
        if h in d:
            t += d[h]
            k += 1
        if h - n in d:
            t -= d[h - n]
            k -= 1
        if k >= n * 0.9:
            o[h] = t / k * kali
    return o


def turunan(S):
    """Model harga dan indikator siklus yang dihitung dari deret mentah."""
    p = {h: v for h, v in S.get("px", {}).items() if v > 0}
    if len(p) < 400:
        return S
    hari = list(range(min(p), max(p) + 1))
    for k, n, m in (("s200", 200, 1), ("w200", 1400, 1), ("pi111", 111, 1), ("pi350", 350, 2)):
        S[k] = rata(p, hari, n, m)
    S["mayer"] = {h: p[h] / v for h, v in S["s200"].items() if h in p}
    if S.get("mvrv"):
        S["rp"] = {h: p[h] / v for h, v in S["mvrv"].items() if h in p and v > 0}
    u = S.get("iss") or S.get("rev") or {}
    r = rata(u, hari, 365)
    S["puell"] = {h: u[h] / v for h, v in r.items() if h in u and v > 0}
    if S.get("hr"):
        S["hr30"], S["hr60"] = rata(S["hr"], hari, 30), rata(S["hr"], hari, 60)
    if S.get("xin") and S.get("xout"):
        S["xnet"] = {h: S["xin"][h] - S["xout"][h] for h in S["xin"] if h in S["xout"]}
        for k in ("xin", "xout"):
            S.pop(k)
    puncak = 0
    S["dd"] = {}
    for h in hari:
        if h in p:
            puncak = max(puncak, p[h])
            S["dd"][h] = (p[h] / puncak - 1) * 100
    return S


def padat(S):
    """Sumbu waktu bersama: mingguan untuk masa lama, harian untuk 800 hari terakhir."""
    akhir = max(max(d) for d in S.values() if d)
    awal = min(min(d) for d in S.values() if d)
    t = [h for h in range(awal, akhir + 1) if h > akhir - 800 or (akhir - h) % 7 == 0]
    return {"t": t, "s": {k: [g6(d[h]) if h in d else None for h in t] for k, d in S.items() if d}}


def b_onchain():
    n = {}
    for s in ("BTC", "ETH"):
        S, asal = {}, {}
        for k, m in METRIK.items():
            try:
                d = seri_cm(s.lower(), m)
                if len(d) > 200:
                    S[k], asal[k] = d, "Coin Metrics"
            except Exception as e:
                print(f"WARN onchain {s} {m}: {type(e).__name__} {e}"[:200])
            time.sleep(0.8)
        if s == "BTC":
            for k, c in BC.items():
                if k in S:
                    continue
                try:
                    d = urai_bc(x.get_json(f"https://api.blockchain.info/charts/{c}?timespan=all&sampled=false&format=json"))
                    if len(d) > 200:
                        S[k], asal[k] = d, "Blockchain.com"
                except Exception as e:
                    print(f"WARN onchain {c}: {type(e).__name__} {e}"[:200])
                time.sleep(1)
        if "px" not in S:
            print(f"WARN onchain {s}: harga tidak ada, berkas lama dipakai")
            continue
        o = padat(turunan(S))
        simpan(f"dat/onchain_{s}.json", {"at": x.NOW.strftime(x.FMT), "asal": asal, **o})
        n[s] = [len(o["t"]), len(o["s"])]
    if not n:
        raise ValueError("on-chain kosong")
    return n


def jarang(l, harian=400):
    """[[detik, nilai]] -> mingguan untuk masa lama, harian di ujung."""
    return [[int(t) // HARI, g6(v)] for i, (t, v) in enumerate(l) if len(l) - i <= harian or (len(l) - i) % 7 == 0]


def b_defi2():
    L, o = "https://api.llama.fi/", lama("dat/defi.json")

    def coba(k, f):
        try:
            v = f()
            if v:
                o[k] = v
        except Exception as e:
            print(f"WARN defi {k}: {type(e).__name__} {e}"[:200])

    hist = lambda c="": jarang([[q["date"], q["tvl"]] for q in x.get_json(L + "v2/historicalChainTvl" + c)])
    coba("tvl", hist)
    rantai = sorted(x.get_json(L + "v2/chains"), key=lambda q: -(q.get("tvl") or 0))
    coba("rantai", lambda: [[q["name"], g6(q["tvl"]), q.get("tokenSymbol")] for q in rantai[:40]])
    coba("per", lambda: {q["name"]: hist("/" + q["name"].replace(" ", "%20")) for q in rantai[:7]})
    coba("stabil", lambda: jarang([[q["date"], q["totalCirculatingUSD"].get("peggedUSD", 0)] for q in x.get_json("https://stablecoins.llama.fi/stablecoincharts/all")]))
    for k, u in (("dex", "overview/dexs"), ("biaya", "overview/fees")):
        def ambil():
            j = x.get_json(L + u + "?excludeTotalDataChartBreakdown=true")
            return {"h": jarang(j["totalDataChart"]), "top": [[q["name"], q.get("category"), g6(q.get("total24h")), g6(q.get("total7d")), g6(q.get("total30d")), q.get("change_7d")]
                                                               for q in sorted(j["protocols"], key=lambda q: -(q.get("total24h") or 0))[:30]]}
        coba(k, ambil)
    coba("prot", lambda: [[q["name"], q.get("category"), g6(q["tvl"]), g6(q.get("change_1d")), g6(q.get("change_7d"))] for q in
                          sorted((q for q in x.get_json(L + "protocols") if q.get("category") != "CEX" and q.get("tvl")), key=lambda q: -q["tvl"])[:60]])
    o["at"] = x.NOW.strftime(x.FMT)
    simpan("dat/defi.json", o)
    return [k for k in o if k != "at"]


def urai_node(j):
    neg, titik = {}, {}
    for v in (j.get("nodes") or {}).values():
        v = list(v) + [None] * 13
        c, la, lo = v[7], v[8], v[9]
        neg[c or "Tor"] = neg.get(c or "Tor", 0) + 1
        if (la or lo) and isinstance(la, (int, float)) and isinstance(lo, (int, float)):
            k = (round(la), round(lo))
            titik[k] = titik.get(k, 0) + 1
    return neg, [[a, b, n] for (a, b), n in titik.items()]


def urai_koordinat(j):
    """Bitnodes ?field=coordinates -> [[lat, lon, jumlah]] per satu derajat"""
    o = {}
    for q in j.get("coordinates") or []:
        if len(q) >= 2 and (q[0] or q[1]):
            k = (round(q[0]), round(q[1]))
            o[k] = o.get(k, 0) + 1
    return [[a, b, n] for (a, b), n in o.items()]


def b_node():
    """Node Bitcoin (Bitnodes) dan node Lightning per negara (mempool.space). Kalau Bitnodes tidak memberi negara, peta memakai titik lokasinya."""
    U = "https://bitnodes.io/api/v1/snapshots/latest/"
    j = x.get_json(U)
    neg, t = urai_node(j)
    n = sum(neg.values())
    if n < 1000:
        raise ValueError("node kosong")
    if len(neg) < 5:
        print("INFO bentuk node:", str(next(iter(j["nodes"].values())))[:200], [k for k in j if k != "nodes"])
        neg = {}
        try:
            t = urai_koordinat(x.get_json(U + "?field=coordinates"))
        except Exception as e:  # noqa: BLE001
            print("WARN node koordinat:", type(e).__name__, str(e)[:120])
    ln = {}
    try:
        ln = {q["iso"]: [q["count"], round(float(q.get("capacity") or 0) / 1e8)] for q in x.get_json("https://mempool.space/api/v1/lightning/nodes/countries") if q.get("iso")}
    except Exception as e:  # noqa: BLE001
        print("WARN node lightning:", type(e).__name__, str(e)[:120])
    if not neg and not ln:
        raise ValueError("lokasi node kosong")
    simpan("dat/node.json", {"at": x.NOW.strftime(x.FMT), "tinggi": j.get("latest_height"), "n": n, "neg": neg, "titik": t, "ln": ln})
    return [n, len(neg), len(t), len(ln)]


IMF = {"gdp": "NGDP_RPCH", "cpi": "PCPIPCH", "un": "LUR", "debt": "GGXWDG_NGDP", "ca": "BCA_NGDPD", "size": "NGDPD", "cap": "NGDPDPC", "pop": "LP"}
OWID = {"oil": "oil-production-by-country", "gas": "gas-production-by-country", "coal": "coal-production-by-country", "gold": "gold-production-by-country gold-mine-production mine-production-gold", "silver": "silver-production silver-mine-production mine-production-silver", "copper": "copper-production copper-production-by-country mine-production-copper", "nickel": "nickel-production-by-country nickel-mine-production mine-production-nickel",
        "lithium": "lithium-production", "wheat": "wheat-production", "maize": "maize-production", "rice": "rice-production", "coffee": "coffee-bean-production", "cocoa": "cocoa-bean-production",
        "palm": "palm-oil-production", "soy": "soybean-production", "sugar": "sugar-cane-production", "elec": "electricity-generation"}


def urai_owid(teks):
    """CSV grapher -> (judul kolom, tahun, {ISO3: nilai tahun terakhir})"""
    r = csv.reader(io.StringIO(teks))
    h = next(r)
    o, thn = {}, {}
    for b in r:
        if len(b) > 3 and len(b[1]) == 3 and b[3] not in ("", None):
            y = int(b[2][:4])
            if y >= thn.get(b[1], 0):
                thn[b[1]], o[b[1]] = y, g6(float(b[3]))
    ak = max(thn.values())
    return h[3], ak, {k: v for k, v in o.items() if thn[k] >= ak - 2 and v > 0}


def b_negara():
    o = lama("dat/negara.json")
    o.setdefault("d", {})
    o.setdefault("prod", {})
    th = x.NOW.year
    for k, kode in IMF.items():
        try:
            v = (x.get_json(f"https://www.imf.org/external/datamapper/api/v1/{kode}").get("values") or {}).get(kode) or {}
            z = {n: [None if q.get(str(y)) is None else g6(q[str(y)]) for y in range(th - 5, th + 3)] for n, q in v.items() if len(n) == 3}
            z = {n: q for n, q in z.items() if any(a is not None for a in q)}
            if len(z) > 50:
                o["d"][k] = z
        except Exception as e:
            print(f"WARN negara {k}: {type(e).__name__} {e}"[:200])
        time.sleep(0.4)
    for k, slug in OWID.items():
        for g in slug.split():
            try:
                t, y, d = urai_owid(x.get(f"https://ourworldindata.org/grapher/{g}.csv?csvType=full&useColumnShortNames=false").decode("utf-8-sig"))
                if len(d) > 5:
                    o["prod"][k] = {"t": t, "y": y, "d": d}
                    break
            except Exception as e:
                print(f"WARN produksi {g}: {type(e).__name__} {e}"[:200])
            time.sleep(0.4)
    if not o["d"]:
        raise ValueError("negara kosong")
    o["y0"], o["at"] = th - 5, x.NOW.strftime(x.FMT)
    simpan("dat/negara.json", o)
    return [len(o["d"]), len(o["prod"])]


def b_bumi():
    o = lama("dat/bumi.json")
    try:
        j = x.get_json("https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/4.5_week.geojson")
        o["gempa"] = [[round(q["geometry"]["coordinates"][0], 2), round(q["geometry"]["coordinates"][1], 2), q["properties"]["mag"], q["properties"]["place"], q["properties"]["time"] // 1000,
                       round(q["geometry"]["coordinates"][2]), q["properties"].get("url")] for q in j["features"]]
    except Exception as e:
        print(f"WARN gempa: {type(e).__name__} {e}"[:200])
    try:
        l = []
        for q in x.get_json("https://eonet.gsfc.nasa.gov/api/v3/events?status=open&days=30&limit=400").get("events") or []:
            g = [z for z in q.get("geometry") or [] if z.get("type") == "Point"]
            if g:
                l.append([round(g[-1]["coordinates"][0], 2), round(g[-1]["coordinates"][1], 2), q["categories"][0]["id"], q["title"], g[-1]["date"][:16], [[round(a, 1) for a in z["coordinates"][:2]] for z in g[-30:]]])
        o["alam"] = l
    except Exception as e:
        print(f"WARN alam: {type(e).__name__} {e}"[:200])
    if not (o.get("gempa") or o.get("alam")):
        raise ValueError("bumi kosong")
    o["at"] = x.NOW.strftime(x.FMT)
    simpan("dat/bumi.json", o)
    return [len(o.get("gempa") or []), len(o.get("alam") or [])]


TENOR = {"1M": "DGS1MO", "3M": "DGS3MO", "6M": "DGS6MO", "1Y": "DGS1", "2Y": "DGS2", "3Y": "DGS3", "5Y": "DGS5", "7Y": "DGS7", "10Y": "DGS10", "20Y": "DGS20", "30Y": "DGS30"}


def b_kurva():
    """Kurva imbal hasil AS mingguan lima tahun, untuk permukaan 3D."""
    D = {}
    for k, sid in TENOR.items():
        D[k] = dict(x.parse_fred(x.get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}&cosd={x.NOW.year - 5}-01-01").decode()))
        time.sleep(0.3)
    t = sorted(D["10Y"])
    t = [q for i, q in enumerate(t) if (len(t) - 1 - i) % 5 == 0]
    simpan("dat/kurva.json", {"at": x.NOW.strftime(x.FMT), "tenor": list(TENOR), "t": t, "v": [[D[k].get(q) for k in TENOR] for q in t]})
    return [len(t)]


def pasang(block):
    block("kurva_hist", "FRED", 11.4, b_kurva)
    block("onchain", "Coin Metrics / Blockchain.com", 5.4, b_onchain)
    block("defi2", "DefiLlama", 5.4, b_defi2)
    block("node2", "Bitnodes / mempool.space", 11.4, b_node)
    block("negara", "IMF WEO / Our World in Data", 71, b_negara)
    block("bumi", "USGS / NASA EONET", 0.4, b_bumi)
