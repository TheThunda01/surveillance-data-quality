# Weekly test counts and pooled positivity

The shaded dates on the weekly charts show which observations the longest exclusion window drops. For the October 20 download, the 28-day cutoff drops three observed weeks. HMPV pooled positivity then rises by 0.187 percentage points, while 92.9% of tests remain in the denominator.

Read across each row. The left panel shows weekly test counts. The right panel shows how much pooled positivity changes and what share of that category’s tests remain in each window.

![Reported denominators and observation-window sensitivity](figures/denominator-context/denominator-context.svg)

## Check the HMPV calculation

Filter the [archived CDC rows](../data/public/nrevss_national_2026.csv) to `pathogen = HMPV`. Sum `detections` and `tests` separately before dividing. This gives each reported test equal weight, even when the weekly totals differ.

- All 41 weeks give 100 × 24,375 / 791,964 = **3.078%**.
- The cutoff date was September 22, 2026, 28 days before the [October 20 download](../data/public/manifest.json). The last eligible week ended September 19. The 38 eligible weeks give 100 × 24,015 / 735,578 = **3.265%**.
- Subtracting the eligible counts from the full counts leaves 360 positive tests out of 56,386 in the three excluded weeks, or **0.638%**.

The [window comparison](../results_public/trailing_window_sensitivity.csv) subtracts the full-window percentage from each shorter-window percentage before rounding. The HMPV change is **+0.187 percentage points**. The [release and window study](../studies/release-windows/README.md) repeats both calculations for the same dates in the December 28 download. See the [source methods](public-data-methods.md) and [original report](../results_public/report.md).

## When a change rounds to zero

The [PIV rows](../results_public/trailing_window_sensitivity.csv) illustrate why precision matters. At seven days the count is unchanged. At 14 days, 22,563 of 858,407 tests were positive, compared with 23,015 of 875,604 in the full window. Their percentages differ by about **+0.00000212 percentage points**. The report shows extra digits when rounding would hide the direction. This describes the arithmetic alone.

The figure checks that each series includes the same exclusion windows. A missing row would otherwise make two panels appear comparable while using different cutoffs.

## Reproduction and checks

The audit remains dependency-free. Use a separate optional plotting environment with Python 3.12 or later:

```sh
python -m pip install -r requirements-visualization.txt
python src/plot_denominator_context.py --input-dir results_public --output-dir docs/figures/denominator-context
python -m unittest discover -s tests -v
```

The plot command writes SVG, PNG, and `provenance.json` with source hashes and the plotting version. It can replace those three files in a recognized generated bundle, including the documented destination above. It rejects input directories, repository source/result locations, unrelated provenance files, linked output files, and paths through links or junctions before plotting. The captured input and historical reports remain unchanged. The SVG can be edited in Inkscape; regenerate its numerical content from the script.

Before plotting, the script checks unique weekly identities, explicit calendar slots, recognized availability states, valid usable counts, and every sensitivity table count, ratio, and percentage-point change against the weekly audit. Exclusion-day labels and their cutoff dates must imply one common analysis date, and a zero-day baseline must cover the full weekly table. Unusable observations remain gaps, and undefined ratios remain blank; neither becomes a zero. These consistency checks cannot authenticate the source or establish epidemiological validity.

The October 27 Windows check also identified a checkout issue: Git converted the captured metadata JSON to CRLF, breaking its exact-byte fingerprint. The captured JSON files now have an explicit `-text` attribute, retaining their original bytes without changing the manifest or weakening verification. A Windows CI job exercises a fresh checkout with automatic line-ending conversion enabled and runs the snapshot preflight and test suite.
