import json, unittest
import atlas_extra as x
import atlas_perusahaan as ap


class T(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
