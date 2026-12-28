"""Check the two CDC captures against raw counts and exercise incomplete pairs."""
import csv
from fractions import Fraction
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'studies/release-windows'))
from release_windows import analyze, load_snapshot

EARLIER = ROOT / 'data/public'
LATER = ROOT / 'data/public-2026-12-28'
SERIES = ['HMPV', 'Adenovirus', 'PIV']


def hmpv(rows):
    return [row for row in rows if row['pathogen'] == 'HMPV']


class ReleaseWindowTests(unittest.TestCase):
    def setUp(self):
        self.old, self.first = load_snapshot(EARLIER)
        self.new, self.last = load_snapshot(LATER)

    def study(self):
        return analyze(self.old, self.first, self.new, self.last)

    def test_all_cells_and_paths_from_raw_csv(self):
        result = self.study()
        self.assertEqual([r['pathogen'] for r in result['contrasts']], SERIES)
        self.assertEqual(len(result['weeks']), 123)
        self.assertEqual(len(result['windows']), 12)
        cells = {(r['pathogen'], r['release'], r['requested_weeks']): r
                 for r in result['windows']}
        for release, directory in [('earlier', EARLIER), ('later', LATER)]:
            with (directory / 'nrevss_national_2026.csv').open(newline='', encoding='utf-8') as f:
                rows = list(csv.DictReader(f))
            for pathogen in SERIES:
                for n, end in [(38, '2026-09-19'), (41, '2026-10-10')]:
                    selected = [r for r in rows if r['pathogen'] == pathogen
                                and '2026-01-03' <= r['mmwrweek_end'][:10] <= end]
                    self.assertEqual(len(selected), n)
                    positives = sum(int(r['detections']) for r in selected)
                    tests = sum(int(r['tests']) for r in selected)
                    cell = cells[pathogen, release, n]
                    self.assertEqual((cell['available_weeks'], cell['paired_weeks'],
                                      cell['excluded_weeks']), (n, n, 0))
                    self.assertEqual((cell['detections'], cell['tests']), (positives, tests))
                    self.assertEqual(cell['percent'], Fraction(100 * positives, tests))

        for row in result['contrasts']:
            a, b, c, d = (cells[row['pathogen'], release, n]['percent']
                          for release in ('earlier', 'later') for n in (41, 38))
            self.assertEqual(row['revision_41_pp'], c - a)
            self.assertEqual(row['revision_38_pp'], d - b)
            self.assertEqual(row['earlier_window_pp'], b - a)
            self.assertEqual(row['later_window_pp'], d - c)
            self.assertEqual(row['interaction_pp'], (d - c) - (b - a))
            self.assertEqual(row['interaction_pp'], (d - b) - (c - a))
            self.assertEqual(row['release_first_pp'], (c - a) + (d - c))
            self.assertEqual(row['window_first_pp'], (b - a) + (d - b))
            self.assertEqual(row['net_pp'], d - a)

        for release, n, positives, tests in [
            ('earlier', 41, 24375, 791964), ('later', 41, 24514, 806202),
            ('earlier', 38, 24015, 735578), ('later', 38, 24051, 740716),
        ]:
            cell = cells['HMPV', release, n]
            self.assertEqual((cell['detections'], cell['tests']), (positives, tests))

    def test_revisions_hidden_by_rounded_percentages(self):
        weeks = self.study()['weeks']
        self.assertFalse(any(r['posted_date_only'] for r in weeks))
        self.assertEqual(sum(r['same_percent_changed_counts'] for r in weeks), 67)
        row = next(r for r in hmpv(weeks) if r['week_end'] == '2026-09-19')
        self.assertTrue(row['same_percent_changed_counts'])
        self.assertEqual((row['detection_delta'], row['test_delta']), (8, 1092))

    def test_synthetic_reposting_changes_only_date(self):
        hmpv(self.old)[0].update(tests='100', detections='5', percent_pos='5.00')
        self.new = [dict(row, posted='2026-12-18T00:00:00.000') for row in self.old]
        result = self.study()
        for row in result['weeks']:
            self.assertTrue(row['posted_date_only'])
            self.assertFalse(row['same_percent_changed_counts'])
            self.assertEqual((row['detection_delta'], row['test_delta']), (0, 0))
        for row in result['contrasts']:
            self.assertEqual((row['revision_38_pp'], row['revision_41_pp'],
                              row['interaction_pp']), (0, 0, 0))

    def test_only_shared_usable_weeks_contribute_to_either_release(self):
        # Lose one earlier week, three later weeks and one later tail week.
        earlier, later = hmpv(self.old), hmpv(self.new)
        self.old.remove(earlier[0])
        later[1].update(tests='*', detections='*', percent_pos='*')
        later[2].update(tests='.')
        later[3].update(tests='0', detections='0', percent_pos='0.00')
        later[4].update(detections='0', percent_pos='0.00')
        self.new.remove(later[-1])
        result = self.study()
        weeks = hmpv(result['weeks'])
        self.assertEqual(weeks[0]['old_status'], 'absent_from_extract')
        self.assertEqual([r['new_status'] for r in weeks[1:4]],
                         ['suppressed', 'unavailable', 'zero_tests'])
        self.assertEqual(weeks[-1]['new_status'], 'absent_from_extract')
        self.assertTrue(weeks[4]['paired'])  # Measured zero detections.
        for row in weeks[:4] + weeks[-1:]:
            self.assertFalse(row['paired'])
            self.assertIsNone(row['test_delta'])
            self.assertIsNone(row['detection_delta'])
        for cell in hmpv(result['windows']):
            n = cell['requested_weeks']
            excluded = 4 if n == 38 else 5
            is_earlier = cell['release'] == 'earlier'
            self.assertEqual(cell['available_weeks'], n - (1 if is_earlier else excluded - 1))
            self.assertEqual(cell['paired_weeks'], n - excluded)
            self.assertEqual(cell['excluded_weeks'], excluded)
            expected = (earlier if is_earlier else later)[4:min(n, 40)]
            for key in ('detections', 'tests'):
                self.assertEqual(cell[key], sum(int(r[key]) for r in expected))

    def test_zero_tests_with_undefined_percentage_and_suppressed_pair(self):
        for capture in (self.old, self.new):
            rows = hmpv(capture)
            rows[0].update(tests='0', detections='0', percent_pos='.')
            rows[1].update(tests='*', detections='*', percent_pos='*')
        zero, hidden = hmpv(self.study()['weeks'])[:2]
        self.assertEqual((zero['old_status'], zero['old_tests'], zero['new_detections']),
                         ('zero_tests', 0, 0))
        self.assertIsNone(zero['old_percent_pos'])
        self.assertFalse(zero['paired'])
        self.assertFalse(hidden['posted_date_only'])
        self.assertIsNone(hidden['new_tests'])

    def test_no_overlap_makes_percent_and_contrasts_undefined(self):
        self.new = [r for r in self.new if r['pathogen'] != 'HMPV']
        result = self.study()
        for cell in hmpv(result['windows']):
            self.assertEqual(cell['paired_weeks'], 0)
            self.assertIsNone(cell['percent'])
        row = hmpv(result['contrasts'])[0]
        for key in ('revision_41_pp', 'revision_38_pp', 'earlier_window_pp', 'later_window_pp',
                    'interaction_pp', 'net_pp', 'release_first_pp', 'window_first_pp'):
            self.assertIsNone(row[key])

    def test_shuffled_inputs_preserve_calculations(self):
        baseline = self.study()
        self.old.reverse()
        self.new = self.new[1:] + self.new[:1]
        reordered = self.study()
        for table in ('windows', 'contrasts'):
            self.assertEqual(baseline[table], reordered[table])

    def test_duplicate_or_out_of_scope_observations_are_rejected(self):
        bad_rows = [dict(self.new[0], **changes) for changes in
                    ({'level': 'State'}, {'state': 'NM'}, {'subtype': 'Other'},
                     {'mmwrweek_end': '2026-01-04T00:00:00.000'},
                     {'mmwrweek_end': '2026-10-17T00:00:00.000'})]
        for row in bad_rows + [self.new[1]]:
            with self.subTest(row=row), self.assertRaises(ValueError):
                analyze(self.old, self.first, [row, *self.new[1:]], self.last)

    def test_incompatible_manifests_and_dates_are_rejected(self):
        narrower = dict(self.last['selection'], first_week_end='2026-01-10')
        for change in ({'dataset_id': 'other'}, {'selection': narrower},
                       {'retrieved_at_utc': '2026-10-19T12:00:00+00:00'}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                analyze(self.old, self.first, self.new, {**self.last, **change})
        self.new = [dict(row, posted='2026-10-15T00:00:00.000') for row in self.new]
        with self.assertRaises(ValueError):
            self.study()
