import contextlib
import io
import sys
import tempfile
import unittest
from datetime import date, timedelta
from decimal import Decimal as D
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import sub_spotter as s


def monthly(text, amounts, year=2026, day=5):
    return [s.Payment(date(year + i // 12, i % 12 + 1, day), text, D(a)) for i, a in enumerate(amounts)]


def every(days, text, amounts, start=date(2026, 1, 1)):
    return [s.Payment(start + timedelta(days=days * i), text, D(a)) for i, a in enumerate(amounts)]


def find(payments, until=None):
    return s.find_repeats(payments, until or max(p.date for p in payments))


class Amounts(unittest.TestCase):
    def test_formats(self):
        for text, want in {
            "-12.99": "-12.99", "1,234.56": "1234.56", "1.234,56": "1234.56", "12,5": "12.5",
            "1,00,000.00": "100000.00", "1,234": "1234", "(45.00)": "-45.00", "£9.99": "9.99",
            "Rs.500.00": "500.00", "₹1,200.00 Dr": "-1200.00", "\u22127.50": "-7.50", "20.00-": "-20.00",
            "1 234,50": "1234.50", "1'234.50": "1234.50", ".99": "0.99", "0": "0",
        }.items():
            self.assertEqual(s.parse_amount(text), D(want), text)
        for text in ("", "-", "n/a"):
            self.assertIsNone(s.parse_amount(text), text)


class Dates(unittest.TestCase):
    def test_formats(self):
        for text in ("2027-01-05", "05/01/2027", "05-01-27", "5 Jan 2027", "05-Jan-27", "Jan 5, 2027",
                     "2027-01-05T10:20:30Z", "05.01.2027 09:15", "20270105"):
            fmt, _ = s.choose_date_format([text], "day")
            self.assertEqual(s.read_date(text, fmt), date(2027, 1, 5), text)

    def test_order_worked_out_from_the_file(self):
        self.assertEqual(s.choose_date_format(["01/20/2027", "01/02/2027"]), ("%m/%d/%Y", False))
        self.assertEqual(s.choose_date_format(["05/01/2027", "04/02/2027", "06/03/2027"]), ("%d/%m/%Y", False))
        self.assertEqual(s.choose_date_format(["01/05/2027", "02/04/2027", "03/06/2027"]), ("%m/%d/%Y", False))
        self.assertTrue(s.choose_date_format(["01/02/2027"])[1])


class Finding(unittest.TestCase):
    def test_monthly_with_changing_reference(self):
        pays = [s.Payment(p.date, f"CARD PAYMENT TO STREAMBOX {i}93", p.amount)
                for i, p in enumerate(monthly("x", ["10"] * 6))]
        [r] = find(pays)
        self.assertEqual((r.name, r.cadence.label, r.yearly, r.active), ("Streambox", "monthly", 120, True))

    def test_price_rise(self):
        [r] = find(monthly("Box", ["10", "10", "10", "12", "12"]))
        self.assertEqual(r.change, (D(10), D(12), date(2026, 4, 5)))
        self.assertEqual(r.yearly, 144)

    def test_other_cadences(self):
        for days, n, label in [(7, 6, "weekly"), (14, 5, "fortnightly"), (28, 6, "every 4 weeks"),
                               (91, 4, "quarterly"), (182, 3, "half-yearly"), (365, 2, "yearly")]:
            [r] = find(every(days, "Thing", ["5"] * n))
            self.assertEqual(r.cadence.label, label)

    def test_end_of_month_dates_stay_monthly(self):
        days = [date(2026, 1, 31), date(2026, 2, 28), date(2026, 3, 31), date(2026, 4, 30), date(2026, 5, 31)]
        [r] = find([s.Payment(d, "Rent", D(9)) for d in days])
        self.assertEqual(r.cadence.label, "monthly")

    def test_one_missed_month(self):
        pays = monthly("Gym", ["30"] * 9)
        del pays[4]
        self.assertEqual(len(find(pays)), 1)

    def test_stopped(self):
        [r] = find(monthly("Kit", ["20"] * 4), date(2026, 12, 1))
        self.assertFalse(r.active)

    def test_two_plans_from_one_company(self):
        found = find(monthly("Cloud", ["3"] * 6) + monthly("Cloud", ["8"] * 6, day=20))
        self.assertEqual([r.typical for r in found], [8, 3])

    def test_two_plans_and_one_goes_up(self):
        found = find(monthly("Cloud", ["3"] * 8) + monthly("Cloud", ["8"] * 4 + ["9"] * 4, day=20))
        self.assertEqual([(r.typical, bool(r.change)) for r in found], [(9, True), (3, False)])

    def test_subscription_among_purchases(self):
        shop = [s.Payment(date(2026, m, d), "Shop", D(a)) for m, d, a in
                [(1, 9, "31.20"), (2, 2, "14"), (2, 27, "80.10"), (4, 11, "5.49"), (4, 12, "19")]]
        [r] = find(shop + monthly("Shop", ["7"] * 5, day=17))
        self.assertEqual(r.typical, 7)

    def test_varying_bill(self):
        [r] = find(monthly("Power", ["50", "60", "70", "80"]))
        self.assertTrue(r.varies)
        self.assertEqual(r.typical, 65)

    def test_not_repeats(self):
        self.assertEqual(find(every(7, "Groceries", ["41", "38.2", "77", "12", "59"])), [])
        self.assertEqual(find(monthly("Box", ["10", "10"])), [])
        self.assertEqual(find(every(365, "Hotel", ["90", "240"])), [])
        self.assertEqual(find([s.Payment(date(2026, 1, 1) + timedelta(days=d), "Cafe", D(3))
                               for d in (0, 2, 11, 12, 30, 37)]), [])


class Files(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def write(self, content, name="a.csv", encoding="utf-8"):
        path = self.folder / name
        path.write_bytes(content if isinstance(content, bytes) else content.encode(encoding))
        return str(path)

    def run_main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = s.main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_separate_columns_preamble_and_footer(self):
        path = self.write("Account,XX00\nFrom,1 Jan\n\n"
                          "Txn Date,Narration,Withdrawal Amt.,Deposit Amt.,Closing Balance\n"
                          "05/01/26,UPI/1/BOX,10.00,,90\n13/01/26,PAY,,500.00,590\nTotal,,10,500,\n")
        pays, latest, notes = s.load_statement(path)
        self.assertEqual(pays, [s.Payment(date(2026, 1, 5), "UPI/1/BOX", D("10.00"))])
        self.assertEqual(latest, date(2026, 1, 13))
        self.assertIn("Skipped 1 row ", notes[0])

    def test_semicolons_utf16_and_cp1252(self):
        text = "Date;Description;Amount\n13.01.2026;Café;-1.234,50\n"
        for encoding in ("utf-16", "cp1252", "utf-8-sig"):
            pays, *_ = s.load_statement(self.write(text, encoding=encoding))
            self.assertEqual(pays, [s.Payment(date(2026, 1, 13), "Café", D("1234.50"))])

    def test_dr_cr_column(self):
        path = self.write("Date,Details,Amount,Dr/Cr\n2026-01-05,Box,10,DR\n2026-01-06,Pay,99,CR\n2026-01-07,Pay,9,CR\n")
        self.assertEqual([p.amount for p in s.load_statement(path)[0]], [10])

    def test_dr_cr_after_the_amount(self):
        path = self.write("Date,Details,Amount\n2026-01-05,Box,10.00 Dr\n2026-01-06,Pay,99.00 Cr\n2026-01-07,Pay,9Cr\n")
        self.assertEqual([p.amount for p in s.load_statement(path)[0]], [10])

    def test_card_export_with_positive_spending(self):
        path = self.write("Date,Merchant,Amount\n2026-01-05,A,10\n2026-01-06,B,20\n2026-01-07,Thanks,-30\n")
        pays, _, notes = s.load_statement(path)
        self.assertEqual([p.amount for p in pays], [10, 20])
        self.assertTrue(notes)
        self.assertEqual([p.amount for p in s.load_statement(path, spending="negative")[0]], [30])

    def test_no_headings(self):
        path = self.write("2026-01-05,Box,-10\n2026-01-06,Cup,-3\n")
        self.assertEqual(self.run_main(path)[0], 1)
        pays, *_ = s.load_statement(path, {"date": "1", "description": "2", "amount": "3"})
        self.assertEqual(len(pays), 2)

    def test_unusual_headings(self):
        path = self.write("Quand,Quoi,Combien\n2026-01-05,Box,-10\n")
        pays, *_ = s.load_statement(path, {"date": "Quand", "description": "quoi", "amount": "3"})
        self.assertEqual(len(pays), 1)

    def test_overlapping_files_count_once(self):
        a = self.write("Date,Name,Amount\n2026-01-05,Box,-3\n2026-01-05,Box,-3\n2026-01-09,Cup,-1\n")
        b = self.write("Date,Name,Amount\n2026-01-09,Cup,-1\n2026-02-05,Box,-3\n", "b.csv")
        self.assertEqual(len(s.combine([s.load_statement(f)[0] for f in (a, b)])), 4)

    def test_bad_files_get_plain_messages(self):
        cases = {
            "nothere.csv": "no file called",
            self.write("", "empty.csv"): "is empty",
            self.write(b"PK\x03\x04stuff", "x.xlsx"): "isn't a CSV",
            self.write("hello\nthere\n", "text.csv"): "which column",
            self.write("Date,Description,Amount\n", "only.csv"): "no dates",
            self.write("Date,Description,Amount\nsoon1,Box,-1\n", "dates.csv"): "read the dates",
            self.write("Date,Description,Amount\n2026-01-01,Box,free\n", "am.csv"): "No payments",
            str(self.folder): "Couldn't open",
        }
        for path, message in cases.items():
            code, _, err = self.run_main(path)
            self.assertEqual(code, 1, path)
            self.assertIn(message, err)

    def test_control_characters_removed(self):
        path = self.write("Date,Name,Amount\n2026-01-05,\x1b[2JBox,-3\n")
        self.assertNotIn("\x1b", s.load_statement(path)[0][0].description)

    def test_sample_ignore_and_save(self):
        sample = str(Path(s.__file__).with_name("sample_statement.csv"))
        out_file = str(self.folder / "out.csv")
        code, out, _ = self.run_main(sample, "--ignore", "gym", "--save", out_file)
        self.assertEqual(code, 0)
        self.assertNotIn("Gym", out)
        self.assertIn("went up from 10.99 to 12.99 on 3 Jul 2026", out)
        for shop in ("Greenleaf", "Corner Cup", "City Transit"):
            self.assertNotIn(shop, out)
        self.assertEqual(len(Path(out_file).read_text("utf-8-sig").splitlines()), 8)
        self.assertEqual(self.run_main(sample, "--save", out_file)[0], 1)


if __name__ == "__main__":
    unittest.main()
