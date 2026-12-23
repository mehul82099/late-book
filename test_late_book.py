import io
import json
import os
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

import late_book as lb


class BookCase(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.path = os.path.join(self.dir, "book.json")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                code = lb.main(["--data", self.path] + list(args))
            except SystemExit as exc:
                code = exc.code if isinstance(exc.code, int) else 2
        return code, out.getvalue(), err.getvalue()

    def add(self, route="Route 4", on="2026-12-14", due="07:15", at="07:18", note=None):
        args = ["run", route, "--on", on, "--due", due, "--at", at]
        if note:
            args += ["--note", note]
        return self.run_cli(*args)


class TestRun(BookCase):
    def test_run_line_late(self):
        code, out, err = self.add(at="07:31")
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertEqual(out, "r1 Route 4 on 2026-12-14: due 07:15, arrived 07:31, 16 min late\n")

    def test_run_line_early(self):
        _, out, _ = self.add(at="07:05")
        self.assertIn("10 min early", out)

    def test_run_line_on_time(self):
        _, out, _ = self.add(at="07:15")
        self.assertIn("on time", out)

    def test_bad_time(self):
        code, _, err = self.add(due="7.15")
        self.assertEqual(code, 2)
        self.assertIn("needs a 24-hour time", err)

    def test_impossible_time(self):
        code, _, err = self.add(due="25:00")
        self.assertEqual(code, 2)
        self.assertIn("needs a 24-hour time", err)

    def test_bad_date(self):
        code, _, err = self.add(on="14-12-2026")
        self.assertEqual(code, 2)
        self.assertIn("YYYY-MM-DD", err)

    def test_route_required(self):
        code, _, err = self.run_cli("run", "   ", "--on", "2026-12-14", "--due", "07:15", "--at", "07:20")
        self.assertEqual(code, 2)
        self.assertIn("needs a route name", err)

    def test_midnight_crossing(self):
        _, out, _ = self.add(due="23:50", at="00:10")
        self.assertIn("20 min late", out)

    def test_note_kept(self):
        self.add(note="driver did not call")
        with open(self.path, encoding="utf-8") as handle:
            book = json.load(handle)
        self.assertEqual(book["runs"]["r1"]["note"], "driver did not call")


class TestReport(BookCase):
    def setUp(self):
        super().setUp()
        for on, at in [("2026-12-14", "07:18"), ("2026-12-15", "07:34"), ("2026-12-16", "07:26"),
                       ("2026-12-17", "07:12"), ("2026-12-18", "07:41")]:
            self.add(on=on, at=at)
        for on, at in [("2026-12-14", "08:02"), ("2026-12-15", "08:03"), ("2026-12-16", "08:05"),
                       ("2026-12-17", "08:01"), ("2026-12-18", "08:09")]:
            self.add(route="Route 7", due="08:00", on=on, at=at)

    def test_rows(self):
        code, out, _ = self.run_cli("report", "--from", "2026-12-14", "--to", "2026-12-18")
        self.assertEqual(code, 0)
        self.assertIn("r1 2026-12-14 Route 4: due 07:15, arrived 07:18, 3 min late", out)
        self.assertIn("r4 2026-12-17 Route 4: due 07:15, arrived 07:12, 3 min early", out)

    def test_route_summary_and_chronic(self):
        _, out, _ = self.run_cli("report", "--from", "2026-12-14", "--to", "2026-12-18")
        self.assertIn("Route 4: 5 runs, 2 on time, 3 late, average 11 min late, median 11 min late, worst 26 min late  CHRONIC", out)
        self.assertIn("Route 7: 5 runs, 4 on time, 1 late, average 4 min late, median 3 min late, worst 9 min late", out)

    def test_totals(self):
        _, out, _ = self.run_cli("report", "--from", "2026-12-14", "--to", "2026-12-18")
        self.assertIn("10 runs, 6 on time, 4 late, average 8 min late, worst 26 min late", out)

    def test_range_filters(self):
        _, out, _ = self.run_cli("report", "--from", "2026-12-15", "--to", "2026-12-16")
        self.assertNotIn("r1 ", out)
        self.assertIn("4 runs,", out)

    def test_empty_range(self):
        _, out, _ = self.run_cli("report", "--from", "2026-01-01", "--to", "2026-01-31")
        self.assertEqual(out, "report 2026-01-01 to 2026-01-31: no runs in this range\n")

    def test_reversed_range(self):
        code, _, err = self.run_cli("report", "--from", "2026-12-18", "--to", "2026-12-14")
        self.assertEqual(code, 2)
        self.assertIn("is before --from", err)

    def test_median_even_count(self):
        self.assertEqual(lb.median([1, 2, 3, 4]), 3)
        self.assertEqual(lb.median([5]), 5)
        self.assertEqual(lb.median([]), 0)


class TestStorage(BookCase):
    def test_corrupt_file(self):
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write("{oops")
        code, _, err = self.run_cli("report", "--from", "2026-12-14", "--to", "2026-12-18")
        self.assertEqual(code, 2)
        self.assertIn("not valid JSON", err)

    def test_wrong_version(self):
        with open(self.path, "w", encoding="utf-8") as handle:
            json.dump({"version": 2}, handle)
        code, _, err = self.run_cli("report", "--from", "2026-12-14", "--to", "2026-12-18")
        self.assertEqual(code, 2)
        self.assertIn("version 1 expected", err)

    def test_failed_replace_keeps_the_old_file(self):
        self.add()
        with open(self.path, encoding="utf-8") as handle:
            before = handle.read()
        real_replace = os.replace

        def boom(src, dst):
            raise OSError("disk full")

        os.replace = boom
        try:
            code, _, err = self.add(on="2026-12-15", at="07:20")
        finally:
            os.replace = real_replace
        self.assertEqual(code, 2)
        self.assertIn("disk full", err)
        with open(self.path, encoding="utf-8") as handle:
            self.assertEqual(handle.read(), before)
        self.assertEqual([n for n in os.listdir(self.dir) if n.startswith(".late-book-")], [])


if __name__ == "__main__":
    unittest.main()
