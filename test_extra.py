import json, unittest
from datetime import datetime
import atlas_extra as x
import atlas_perusahaan as ap
import atlas_pasar as am
import atlas_dunia as ad
import atlas_onchain as ao
ao.time = type("Waktu", (), {"sleep": staticmethod(lambda *_: None), "time": staticmethod(__import__("time").time)})


class T(unittest.TestCase):
    def test_candle_koin_basi_ditolak(self):
        import time, atlas_dunia as ad
        b = lambda umur, c: [[int(time.time()) - (umur + 9 - i) * 86400, c, c, c, c, 1] for i in range(10)]
        self.assertEqual([ad.cocok_koin(b(0, 10), 10), ad.cocok_koin(b(30, 10), 10), ad.cocok_koin(b(0, 10), 50), ad.cocok_koin([], 1)], [True, False, False, False])

    def test_nama_candle_bentrok(self):
        import atlas_dunia as ad
        self.assertEqual([ad.nama_candle(k) for k in ("ZS", "BR", "AAPL")], ["ZS-US", "BR-US", "AAPL"])

    def test_rapikan_batang_rusak(self):
        import atlas_extra as x
        self.assertEqual(x.rapikan([[1, 5, 6, 4, 5.5, 9], [2, 0, 0, 0, 6.1, 0], [3, 5, 5.2, 4.9, 5.4, 1]]), [[1, 5, 6, 4, 5.5, 9], [3, 5, 5.4, 4.9, 5.4, 1]])

    def test_kode_komoditas_tidak_menabrak_saham(self):
        import json, atlas_dunia as ad
        saham = {r[0] for r in json.load(open("dat/pasar.json"))["rows"]}
        self.assertEqual([k for k in ad.KOMO if k in saham], [])

    def test_dunia_kode_unik_dan_berkas_aman(self):
        D = ad.daftar()
        self.assertGreater(len(D), 230)
        self.assertEqual(D["7203.JP"][1], "7203.T")
        self.assertTrue(all(__import__("re").fullmatch(r"[A-Z0-9-]{1,14}", ad.berkas(k)) for k in D))

    def test_lapkeu_susun(self):
        import atlas_lapkeu as l
        r = lambda v, e="2025-12-31": {"cik": 1, "end": e, "val": v}
        o = l.susun({"AAA": 1, "BBB": 2}, [("rev", 0, [r(90)]), ("rev", 1, [r(100)]), ("ni", 0, [r(9)]), ("cfo", 0, [r(20)]), ("capex", 0, [r(5)])], [("ta", 0, [r(500), r(1, "2025-09-30")])])
        self.assertEqual(o, {"AAA": {"d": ["2025-12-31"], "rev": [100], "ni": [9], "cfo": [20], "capex": [-5], "ta": [500], "fcf": [15]}})

    def test_cot(self):
        f = ("open_interest_all", "noncomm_positions_long_all", "noncomm_positions_short_all", "comm_positions_long_all", "comm_positions_short_all", "nonrept_positions_long_all", "nonrept_positions_short_all")
        b = lambda d, v: {"cftc_contract_market_code": "088691", "report_date_as_yyyy_mm_dd": d + "T00:00:00.000", **{k: str(v + i) for i, k in enumerate(f)}}
        d = ad.urai_cot([b("2026-12-22", 10), b("2026-12-15", 5), {"cftc_contract_market_code": "088691", "report_date_as_yyyy_mm_dd": "2026-12-29"}, {"cftc_contract_market_code": "x"}])
        self.assertEqual([r[0] for r in d["XAU"]], ["2026-12-15", "2026-12-22"])
        self.assertEqual(d["XAU"][-1][1:4], [10, 11, 12])

    def test_fred_lewati_titik_kosong(self):
        self.assertEqual(x.parse_fred("observation_date,DGS10\n2026-12-24,4.9\n2026-12-25,.\n2026-12-28,5.0\n"), [("2026-12-24", 4.9), ("2026-12-28", 5.0)])

    def test_yoy_pakai_bulan_sama_walau_ada_bulan_bolong(self):
        rows = [("2025-11-01", 100.0), ("2026-01-01", 101.0), ("2026-11-01", 103.7)]
        self.assertEqual(x.yoy(rows), 3.7)
        self.assertIsNone(x.yoy(rows[1:]))

    def test_neraca_fed_juta_dan_miliar(self):
        self.assertEqual(x.tril(6750000), 6.75)
        self.assertEqual(x.tril(870.4), 0.87)

    def test_fomc(self):
        h = "<h4>2027 FOMC Meetings</h4><b>January</b> 26-27 <b>March</b> 16-17* <b>April/May</b> 30-1 (January 25-26, 2028.) <h4>2028 FOMC Meetings</h4>"
        self.assertEqual(x.parse_fomc(h), ["2027-01-27", "2027-03-17", "2027-05-01"])

    def test_13f_gabung_baris_dan_buang_opsi(self):
        row = "<infoTable><nameOfIssuer>APPLE INC</nameOfIssuer><titleOfClass>COM</titleOfClass><cusip>037833100</cusip><value>%d</value><shrsOrPrnAmt><sshPrnamt>%d</sshPrnamt></shrsOrPrnAmt>%s</infoTable>"
        b = ("<informationTable xmlns='http://www.sec.gov/edgar/document/thirteenf/informationtable'>" + row % (10, 1, "") + row % (20, 2, "") + row % (99, 9, "<putCall>Put</putCall>") + "</informationTable>").encode()
        self.assertEqual(x.parse_13f(b)["037833100"]["usd"], 30)

    def test_sumber_mati_pakai_isi_lama_dengan_tanggal_lama(self):
        def mati(*a, **k): raise OSError("mati")
        asli, x.get = x.get, mati
        x._FRED.clear()
        try:
            core = {"yf": type("Y", (), {"Ticker": staticmethod(mati)}), "STOCKS": [], "fetch_series": lambda *a, **k: None}
            lama = {"updated_at": "2020-01-01T00:00:00Z", "stocks": [1], "ext": {"oas": {"at": "2020-01-01T00:00:00Z", "data": [7]}}}
            snap = {"updated_at": "2026-12-30T00:00:00Z", "stocks": []}
            x.build(core, snap, lama)
        finally:
            x.get = asli
        self.assertEqual(snap["stocks"], [1])
        self.assertEqual(snap["ext"]["oas"]["data"], [7])
        self.assertEqual(snap["sources"]["oas"]["ok"], False)
        self.assertEqual(snap["sources"]["oas"]["at"], "2020-01-01T00:00:00Z")
        json.dumps(snap)


    def test_rss_atom_dan_rdf(self):
        r = b"<rss><channel><item><title>A &amp;amp; B</title><link>https://a.b/1</link><pubDate>Wed, 30 Dec 2026 19:43:41 GMT</pubDate></item><item><title>jahat</title><link>javascript:1</link><pubDate>Wed, 30 Dec 2026 19:43:41 GMT</pubDate></item></channel></rss>"
        a = b"<feed xmlns='http://www.w3.org/2005/Atom'><entry><title>C</title><link href='https://a.b/2'/><updated>2026-12-30T10:00:00+07:00</updated></entry></feed>"
        self.assertEqual([(q[0], q[1]) for q in ap.parse_rss(r)], [("A & B", "https://a.b/1")])
        self.assertEqual(ap.parse_rss(a)[0][2].strftime(x.FMT), "2026-12-30T03:00:00Z")

    def test_tabel_laporan_urut_dan_kosong_jadi_none(self):
        import pandas as pd
        df = pd.DataFrame({pd.Timestamp("2026-01-31"): [10.0, None], pd.Timestamp("2025-01-31"): [5.0, 2.0]}, index=["Total Revenue", "Gross Profit"])
        self.assertEqual(ap.tabel([(df, ap.IS)], 5), {"d": ["2025-01-31", "2026-01-31"], "rev": [5.0, 10.0], "gp": [2.0, None]})


    def test_kalender_jam_new_york_dan_mundur_sehari(self):
        r = ap.baris_eco("2027-01-01", {"gmt": "08:30", "country": "United States", "eventName": "Initial Jobless Claims", "actual": "&nbsp;", "consensus": "188K", "previous": "181K"})
        self.assertEqual((r["at"], r["a"], r["f"]), ("2026-12-31T13:30:00Z", None, "188K"))
        self.assertEqual(ap.baris_eco("2026-07-10", {"gmt": "08:30", "eventName": "x"})["at"], "2026-07-09T12:30:00Z")
        self.assertIsNone(ap.baris_eco("2026-07-10", {"gmt": "All Day", "eventName": "x"})["at"])


    def test_peluang_bunga(self):
        # Rapat 27 Jan, Februari tanpa rapat: kontrak Februari langsung memberi suku bunga sesudah rapat
        r = am.peluang({"2027-01": 95.86, "2027-02": 95.735, "2027-03": 95.70}, ["2027-01-27", "2027-03-17"], 4.14)
        self.assertEqual((r[0]["pasca"], r[0]["langkah"]), (4.265, 0.5))
        # Rapat 17 Mar: rata-rata 31 hari 4.30 = 17 hari di 4.265 + 14 hari sesudahnya
        self.assertAlmostEqual(r[1]["pasca"], (4.30 * 31 - 4.265 * 17) / 14, 2)

    def test_kode_kontrak_loncat_tahun(self):
        self.assertEqual(am.kode_kontrak("GC", "CMX", 2, (1, 3), datetime(2026, 12, 30)), [("2027-02", "GCG27.CMX"), ("2027-04", "GCJ27.CMX")])

    def test_bis_flat(self):
        t = "FREQ:Frequency,REF_AREA:Reference area,TIME_PERIOD:Time,OBS_VALUE:Value\nM: Monthly,US: United States,2026-11,4.125\nD: Daily,US: United States,2026-11-02,4.1\n"
        self.assertEqual(am.urai_bis(t, "2020-01"), {"US": {"2026-11": 4.125}})

    def test_seri_yoy_dan_selisih(self):
        self.assertEqual(am.ubah_seri([("2025-01-01", 100.0), ("2026-01-01", 103.0)], "yoy"), [("2026-01-01", 3.0)])
        self.assertEqual(am.ubah_seri([("a", 5.0), ("b", 7.5)], "diff"), [("b", 2.5)])

    def test_baris_saham_nasdaq(self):
        r = am.baris_saham({"symbol": "NVDA", "name": "NVIDIA Corporation Common Stock", "lastsale": "$136.67", "pctchange": "-2.46%", "volume": "153690037", "marketCap": "3280080000000.00", "sector": "Technology", "industry": "Semiconductors", "country": "United States"})
        self.assertEqual(r[:6], ["NVDA", "NVIDIA Corporation", 136.67, -2.46, 153690037, 3280080])


    def test_pasar_memakai_harga_sesi_terakhir(self):
        r = ["NVDA", "NVIDIA", 140.11, -1.227, 136197242, 3363000, "Technology", "", ""]
        basi = ["OLD", "Old Co", 10.0, 1.0, 5, 100, "", "", ""]
        out, sesi = am.segarkan([r, basi], {"NVDA": ("2026-12-30", 136.67, 140.12, 153690037.0), "OLD": ("2026-12-29", 10.0, 9.9, 5.0)})
        self.assertEqual((sesi, len(out), out[0][:5]), ("2026-12-30", 1, ["NVDA", "NVIDIA", 136.67, -2.462, 153690037]))
        self.assertEqual(out[0][5], round(3363000 * 136.67 / 140.11))
        self.assertTrue(am.BUKAN_SAHAM.search("Skydance Corporation Warrants to Purchase"))
        self.assertFalse(am.BUKAN_SAHAM.search("United Airlines Holdings"))


class OnChain(unittest.TestCase):
    def test_turunan(self):
        S = {"px": {h: 100.0 + h for h in range(1500)}, "mvrv": {h: 2.0 for h in range(1500)}, "iss": {h: 10.0 for h in range(1500)}, "xin": {5: 3.0}, "xout": {5: 1.0}}
        r = ao.turunan(S)
        self.assertAlmostEqual(r["s200"][1499], 100 + 1499 - 99.5)
        self.assertEqual(r["rp"][10], 55.0)
        self.assertAlmostEqual(r["puell"][1400], 1.0)
        self.assertEqual(r["xnet"], {5: 2.0})
        self.assertNotIn("xin", r)
        o = ao.padat({"a": {h: 1.0 for h in range(2000)}})
        self.assertEqual(o["t"][-1], 1999)
        self.assertLess(len(o["t"]), 1000)

    def test_owid(self):
        t, y, d = ao.urai_owid("Entity,Code,Year,Oil\nA,AAA,2023,5\nA,AAA,2024,7\nDunia,,2024,99\nB,BBB,2010,4\n")
        self.assertEqual((t, y, d), ("Oil", 2024, {"AAA": 7.0}))

    def test_node(self):
        n, t = ao.urai_node({"nodes": {"a": ["v", "s", 1, 1, 1, "h", "c", "US", 40.1, -75.2, "z"], "b": ["v", "s", 1, 1, 1, "h", None, None, 0.0, 0.0, None]}})
        self.assertEqual(n, {"US": 1, "Tor": 1})
        self.assertEqual(t, [[40, -75, 1]])
        self.assertEqual(ao.urai_koordinat({"coordinates": [[40.1, -75.2], [39.9, -74.9], [0, 0]]}), [[40, -75, 2]])


if __name__ == "__main__":
    unittest.main()
