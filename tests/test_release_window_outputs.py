"""Exercise the study CLI, checked-in evidence and accessible offline outputs."""
import csv
from io import StringIO
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
STUDY = ROOT / "studies/release-windows"
sys.path.insert(0, str(STUDY))
from release_windows import analyze, as_csv, load_snapshot
from study_report import figure, report


class OutputTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.temp = Path(directory.name)

    def cli(self, *args, code=0):
        proc = subprocess.run([sys.executable, "-B", str(STUDY / "release_windows.py"), *args],
                              cwd=self.temp, text=True, capture_output=True)
        self.assertEqual(proc.returncode, code, proc.stderr)
        return proc

    def test_offline_replay_and_complete_file_set(self):
        self.cli("--check")
        dest = self.temp / "study"
        self.cli("--output", dest)
        names = {"report.html", "hmpv.svg", "weekly_changes.csv", "windows.csv",
                 "contrasts.csv", "provenance.json"}
        self.assertEqual({f.name for f in dest.iterdir()}, names)
        for name in names:
            self.assertEqual((dest / name).read_bytes(), (STUDY / "results" / name).read_bytes())
        meta = json.loads((dest / "provenance.json").read_bytes())
        self.assertEqual(meta["earlier"]["posted_dates"], ["2026-10-16"])
        self.assertEqual(meta["later"]["posted_dates"], ["2026-12-18"])
        chart = ElementTree.parse(dest / "hmpv.svg")
        text = "".join(chart.getroot().itertext())
        page = (dest / "report.html").read_text(encoding="utf-8")
        for value in ("−0.0371", "−0.0178", "+0.1870", "+0.2063"):
            self.assertIn(value, text)
            self.assertIn(value, page)
        self.assertEqual(page.count('<table>'), 3)
        self.assertEqual(page.count('tabindex="0"'), 3)
        self.assertEqual(page.count('scope="row"'), 9)
        self.assertEqual(page.count('scope="col"'), 12)
        self.assertNotIn("<script", page)

    def test_existing_directory_and_nested_outputs_rejected(self):
        source = self.temp / "source"
        shutil.copytree(ROOT / "data/public", source)
        for path in (source / "derived", self.temp):
            self.cli("--earlier", source, "--output", path, code=2)
            self.assertFalse((path / "windows.csv").exists())
        self.assertFalse((source / "derived").exists())

    def test_tampered_capture_never_writes_results(self):
        for name in ("nrevss_national_2026.csv", "source_metadata.json"):
            with self.subTest(name=name):
                source = self.temp / name
                shutil.copytree(ROOT / "data/public-2026-12-28", source)
                data = source / name
                data.write_bytes(b"X" + data.read_bytes()[1:])
                result = self.cli("--later", source, "--output", "out", code=2)
                self.assertIn("SHA-256", result.stderr)
                self.assertFalse((self.temp / "out").exists())

    def test_no_matched_tail_leaves_window_effect_blank(self):
        old, first = load_snapshot(ROOT / "data/public")
        new, last = load_snapshot(ROOT / "data/public-2026-12-28")
        partial = [r for r in new if r["mmwrweek_end"][:10] <= "2026-09-19"]
        result = analyze(old, first, partial, last)
        for row in csv.DictReader(StringIO(as_csv(result["contrasts"]))):
            self.assertEqual(row["paired_last_3"], "0")
            self.assertEqual(row["revision_41_pp"], row["revision_38_pp"])
            self.assertNotEqual(row["revision_41_pp"], "")
            for key in ("earlier_window_pp", "later_window_pp", "interaction_pp", "net_pp"):
                self.assertEqual(row[key], "")

    def test_views_handle_total_loss_of_overlap(self):
        old, first = load_snapshot(ROOT / "data/public")
        _, last = load_snapshot(ROOT / "data/public-2026-12-28")
        result = analyze(old, first, [], last)
        meta = {"earlier": first, "later": last, "source_page": first["source_page"]}
        page = report(result, meta)
        self.assertEqual(page.count("Partial coverage"), 3)
        self.assertEqual(page.count("No paired weeks"), 12)
        self.assertNotIn("0.0000%", page)
        chart = ElementTree.fromstring(figure(result, meta))
        self.assertIn("Partial coverage", "".join(chart.itertext()))
        for row in csv.DictReader(StringIO(as_csv(result["windows"]))):
            self.assertEqual([row[k] for k in ("tests", "detections", "percent")], ["", "", ""])


if __name__ == "__main__":
    unittest.main()
