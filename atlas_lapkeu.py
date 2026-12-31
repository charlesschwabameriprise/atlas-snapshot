"""Laporan keuangan tahunan hampir semua saham AS besar, dari XBRL resmi SEC ("frames": satu angka untuk semua perusahaan sekali ambil).
Hasil dat/lapkeu.json: {kode: {d: [akhir tahun buku], rev: [...], ni: [...], ...}}, kuncinya sama dengan co/<KODE>.json bagian "y"."""
import json
from concurrent.futures import ThreadPoolExecutor

import atlas_extra as x
from atlas_pasar import simpan

# kunci -> tag XBRL (yang pertama ada dipakai), tanda
ALIRAN = {"rev": (["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "RevenuesNetOfInterestExpense", "RevenueFromContractWithCustomerIncludingAssessedTax"], 1), "gp": (["GrossProfit"], 1), "rd": (["ResearchAndDevelopmentExpense"], 1),
          "ebit": (["OperatingIncomeLoss"], 1), "int": (["InterestExpense"], 1), "tax": (["IncomeTaxExpenseBenefit"], 1), "ni": (["NetIncomeLoss", "ProfitLoss"], 1), "eps": (["EarningsPerShareDiluted"], 1),
          "da": (["DepreciationDepletionAndAmortization"], 1), "cfo": (["NetCashProvidedByUsedInOperatingActivities"], 1), "capex": (["PaymentsToAcquirePropertyPlantAndEquipment"], -1),
          "div": (["PaymentsOfDividendsCommonStock", "PaymentsOfDividends"], -1), "buy": (["PaymentsForRepurchaseOfCommonStock"], -1)}
NERACA = {"cash": ["CashAndCashEquivalentsAtCarryingValue"], "inv": ["InventoryNet"], "ca": ["AssetsCurrent"], "ta": ["Assets"], "cl": ["LiabilitiesCurrent"], "ltd": ["LongTermDebtNoncurrent", "LongTermDebt"],
          "tl": ["Liabilities"], "re": ["RetainedEarningsAccumulatedDeficit"], "eq": ["StockholdersEquity"]}


def bingkai(tag, masa, sat="USD"):
    try:
        return x.get_json(f"https://data.sec.gov/api/xbrl/frames/us-gaap/{tag}/{sat}/{masa}.json", {"User-Agent": "atlas-snapshot"})["data"]
    except Exception as e:
        if "404" not in str(e):
            print(f"WARN frames {tag} {masa}: {e}")
        return []


def susun(cik, aliran, neraca):
    """aliran: [(kunci, urutan tag, rows)], neraca: [(kunci, urutan tag, rows)]"""
    A, I = {}, {}
    for k, u, rows in aliran:
        for r in rows:
            q = A.setdefault(r["cik"], {}).setdefault(r["end"], {}).setdefault(k, {})
            q[u] = r["val"]
    for k, u, rows in neraca:
        for r in rows:
            I.setdefault(r["cik"], {}).setdefault(r["end"], {}).setdefault(k, {})[u] = r["val"]
    out = {}
    for s, c in cik.items():
        thn = sorted(e for e, q in A.get(c, {}).items() if "ni" in q)[-4:]
        if not thn:
            continue
        o = {"d": thn}
        for k, (_t, tanda) in ALIRAN.items():
            # pendapatan: total bisa ada di dua tag, yang lebih besar adalah totalnya
            v = [(max(q.values()) if k == "rev" else q[min(q)]) if (q := A[c][e].get(k)) else None for e in thn]
            if any(z is not None for z in v):
                o[k] = [None if z is None else z * tanda for z in v]
        for k in NERACA:
            v = [q[min(q)] if (q := I.get(c, {}).get(e, {}).get(k)) else None for e in thn]
            if any(z is not None for z in v):
                o[k] = v
        if "cfo" in o and "capex" in o:
            o["fcf"] = [a + b if a is not None and b is not None else None for a, b in zip(o["cfo"], o["capex"])]
        out[s] = o
    return out


def b_lapkeu():
    with open("cik.json") as f:
        cik = json.load(f)
    T = x.NOW.year
    al = [(k, u, t, f"CY{y}", "USD-per-shares" if k == "eps" else "USD") for k, (tag, _z) in ALIRAN.items() for u, t in enumerate(tag) for y in range(T - 4, T + 1)]
    nr = [(k, u, t, f"CY{y}Q{q}I", "USD") for k, tag in NERACA.items() for u, t in enumerate(tag) for y in range(T - 4, T + 1) for q in (1, 2, 3, 4)]
    with ThreadPoolExecutor(5) as ex:
        a = list(ex.map(lambda j: (j[0], j[1], bingkai(*j[2:])), al))
        b = list(ex.map(lambda j: (j[0], j[1], bingkai(*j[2:])), nr))
    d = susun(cik, a, b)
    if len(d) < 800:
        raise ValueError(f"cuma {len(d)} perusahaan")
    simpan("dat/lapkeu.json", {"at": x.NOW.strftime(x.FMT), "d": d})
    return len(d), len(cik)
