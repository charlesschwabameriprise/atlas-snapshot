import json, unittest
import atlas_extra as x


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


if __name__ == "__main__":
    unittest.main()
