# What changed when CDC updated the same 41 weeks?

**The later counts lowered human metapneumovirus (HMPV) positivity by 0.0371 percentage points.** Ending the window three weeks earlier raised it by 0.1870 points in the October download and 0.2063 points in December. The choice of weeks had the larger effect in this example.

[Offline report](results/report.html) · [Pooled counts](results/windows.csv) · [All differences](results/contrasts.csv) · [Weekly changes](results/weekly_changes.csv) · [Reproduce the study](#reproduce-the-study)

![HMPV positivity fell by 0.0371 and 0.0178 points between downloads for 41 and 38 weeks, respectively. Dropping three weeks raised it by 0.1870 and 0.2063 points in the two downloads.](results/hmpv.svg)

## HMPV in four calculations

Read across a row to change the download while keeping the weeks fixed. Read down a column to remove the last three weeks while keeping the download fixed. Each percentage uses total positive tests divided by total tests. Differences are in percentage points.

| Weeks ending in 2026 | October 20 download | December 28 download | December minus October |
|---|---:|---:|---:|
| January 3 to October 10 · 41 weeks | 24,375 / 791,964 = **3.0778%** | 24,514 / 806,202 = **3.0407%** | −0.0371 |
| January 3 to September 19 · 38 weeks | 24,015 / 735,578 = **3.2648%** | 24,051 / 740,716 = **3.2470%** | −0.0178 |
| Shorter minus longer | +0.1870 | +0.2063 | **+0.0193** |

The December file contains 139 more positive tests and 14,238 more tests overall for the same 41 weeks. The denominator grew faster in relative terms, so the pooled percentage fell. The last three weeks account for 360 positives in 56,386 tests in October and 463 positives in 65,486 tests in December. Both fractions are lower than the rates for the first 38 weeks.

**Two ways to check the arithmetic.** Start at the October 41-week estimate and end at the December 38-week estimate.

- Change the download first. The revision of −0.037114 plus the December window change of +0.206316 gives **+0.169202** points.
- Change the window first. The October window change of +0.186988 plus the 38-week revision of −0.017786 gives **+0.169202** points.

The change in the window effect is +0.019328 points. Equivalently, subtract the 41-week revision from the 38-week revision. The [calculation](release_windows.py) checks both identities with exact fractions before rounding for display. A mismatch stops the run.

## Does the result depend on the virus?

All 41 expected weeks were available and paired for each series. Each 38-week comparison retained all 38 requested weeks. No weeks were excluded for missing, suppressed or unusable values. The 38-week window deliberately omits September 26, October 3 and October 10.

| Series | Revision over 41 weeks | Revision over 38 weeks | Shorter minus longer in October | Shorter minus longer in December | Change in window effect |
|---|---:|---:|---:|---:|---:|
| HMPV | −0.037114 | −0.017786 | +0.186988 | +0.206316 | +0.019328 |
| Adenovirus | +0.020675 | +0.005555 | −0.009843 | −0.024964 | −0.015120 |
| Parainfluenza viruses (PIV) | +0.008384 | −0.002374 | +0.017450 | +0.006692 | −0.010758 |

For PIV the sign reversed. The later file gave slightly higher positivity over all 41 weeks and slightly lower positivity over the first 38. These are descriptive differences in the reported tests. Their size or sign alone says little about disease in the population.

## What the weekly rows reveal

The total tests changed in **123 of 123** series-week pairs. Positive detections changed in 15 of 41 weeks for each virus. In **67 pairs**, revised counts left the displayed percentage unchanged, including 25 HMPV, 21 adenovirus and 21 PIV pairs.

| Example | Earlier record | Later record | Interpretation |
|---|---|---|---|
| Observed HMPV, week ending September 19 | 139 / 19,596 · 0.71% | 147 / 20,688 · 0.71% | Both counts changed. The percentage rounded to the same value. |
| Synthetic repost, same observation week | 5 / 100 · 5.00% · posted October 16 | 5 / 100 · 5.00% · posted December 18 | Only the posting date changed. No measured count revision. |

**No date-only change occurred in the saved pair.** The [test fixture](../../tests/test_release_windows.py) separately exercises that case. The publication date in the dataset cannot tell us when a laboratory submitted its results.

## Methods and limits

**Source.** CDC's [NREVSS dataset rgnm-fkqb](https://data.cdc.gov/Laboratory-Surveillance/Percent-positivity-of-respiratory-viruses-by-nucle/rgnm-fkqb/about_data) contains aggregate nucleic acid amplification test (NAAT) counts. The [CDC overview](https://www.cdc.gov/nrevss/php/dashboard/index.html) describes voluntary laboratory reporting. The [October 20](../../data/public/manifest.json) and [December 28](../../data/public-2026-12-28/manifest.json) downloads used the same query. The datasets were posted on October 16 and December 18, respectively. The [December field definitions](../../data/public-2026-12-28/source_metadata.json) identify the week-ending Saturday, tests, detections, weekly percentage and publication date. The compact October metadata omit those descriptions.

**Fixed calendar.** Use the national Combined Type records, with no state, for each virus separately. The [original October audit](../../docs/denominator-visualization.md) applied a 28-day rule that left September 19 as its last eligible Saturday. We keep that date fixed for December. Applying the rule again from December would change the comparison.

**Matching and validation.** The [repository loader](../../src/public_audit.py) checks each file against its manifest, byte length, SHA-256 digests, dataset identity and column contract. The study requires strictly ordered capture times and identical selections. It matches by dataset, geographic scope, subtype, pathogen and week. It rejects duplicate keys, observations outside the calendar, reversed posting dates within a pair, invalid counts and percentage discrepancies beyond the [audit tolerance](../../docs/public-data-methods.md). A checksum can identify changed bytes relative to the manifest. It cannot authenticate files and a manifest replaced together.

**Coverage.** The 41-week calendar exists independently of the rows. Each window uses the intersection of eligible weeks across both downloads. An absent record, suppression (`*`), unavailable value (`.` or blank) and zero tests have separate statuses. A zero detection count with positive tests contributes normally. For zero tests there is no defined weekly percentage. An empty paired set produces blank totals and percentages. If the last three weeks have no paired observations, the study leaves the window effects and both paths undefined. Partial results carry coverage flags and apply only to retained weeks.

**Weighting.** Pooled percent = 100 × sum of detections / sum of tests. Never average weekly percentages or combine denominators across viruses. Each test receives equal weight within its series. Multiple tests can come from one person. Counts do not establish laboratory coverage, the number of people infected or prevalence. Two downloads cannot establish how many revisions occurred between them, when they happened, why they happened or whether either figure is final.

## Reproduce the study

From the repository root, use Python 3.12 or later. The analysis and tests run offline using the standard library.

```sh
python3.12 src/validate_snapshot.py --snapshot data/public
python3.12 src/validate_snapshot.py --snapshot data/public-2026-12-28
python3.12 studies/release-windows/release_windows.py --check
python3.12 -m unittest discover -s tests -v
```

To generate a separate copy, choose a new directory. The command refuses to overwrite a directory or write into either input.

```sh
python3.12 studies/release-windows/release_windows.py --output my-results/release-windows
```

Open `my-results/release-windows/report.html` locally with its neighboring files intact. Tab to the three tables and use left and right arrows to scroll on small screens. GitHub may display HTML source in the file viewer. The Markdown tables above remain readable there.

To use another compatible pair, supply `--earlier PATH --later PATH` with `--output`. Preserve both originals and label the new comparison with its actual capture dates. The `--check` mode rebuilds the bundled files in memory and compares every byte, including the input fingerprints. A failed validation or mismatch exits with status 2.

| File | What to check |
|---|---|
| [Weekly changes](results/weekly_changes.csv) | Every expected pair, both statuses, counts, reported percentages, posting dates, later-minus-earlier deltas and pairing flags. Count deltas are blank for unpaired weeks. Only paired values can establish a date-only change. |
| [Windows](results/windows.csv) | Requested weeks, eligible weeks in each download, paired weeks, excluded weeks, complete coverage flag and pooled counts for all 12 cells. |
| [Contrasts](results/contrasts.csv) | Signed effects in percentage points, both paths and the direct net change. CSV percentages and differences are rounded once to 12 decimal places. |
| [Provenance](results/provenance.json) | Source selection, retrieval times, posting dates and SHA-256 fingerprints for both manifests, metadata files and CSVs. |
| [Report](results/report.html) and [figure](results/hmpv.svg) | Keyboard-accessible comparisons and HMPV changes on a common scale. |

CDC provides the unedited source records. Use of these data and links implies no endorsement by CDC, ATSDR, HHS or the US government. See [CDC's reuse guidance](https://www.cdc.gov/other/agencymaterials.html).
