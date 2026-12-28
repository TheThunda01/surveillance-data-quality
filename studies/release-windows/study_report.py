"""Static, offline views of the same exact release-window calculations."""
from datetime import date
from fractions import Fraction
from html import escape
from math import ceil, floor, log10

NAMES = {"HMPV": "Human metapneumovirus", "Adenovirus": "Adenovirus",
         "PIV": "Parainfluenza viruses"}


def display(x, signed=True, digits=4):
    if x is None:
        return "Unavailable"
    sign = "+" if signed and x > 0 else "−" if x < 0 else ""
    # Preserve direction even if the displayed decimal would be zero.
    magnitude = abs(x)
    text = format(magnitude, f".{digits}f")
    if magnitude and not round(magnitude, digits):
        text = format(magnitude, ".2e")
    return sign + text


def capture_dates(provenance):
    return [date.fromisoformat(provenance[key]["retrieved_at_utc"][:10]).isoformat()
            for key in ("earlier", "later")]


def figure(result, provenance):
    """A single linear axis for both comparisons. Bar lengths start at zero."""
    row = result["contrasts"][0]
    early, late = capture_dates(provenance)
    bars = [
        ("All 41 weeks", row["revision_41_pp"], 145),
        ("First 38 weeks", row["revision_38_pp"], 186),
        (f"Download of {early}", row["earlier_window_pp"], 282),
        (f"Download of {late}", row["later_window_pp"], 323),
    ]
    values = [v for _, v, _ in bars if v is not None] + [0]
    lo, hi = min(values), max(values)
    rough = (hi - lo) / 6 or 1
    unit = Fraction(10) ** floor(log10(rough))
    step = next(unit * i for i in (1, 2, 5, 10, 20) if unit * i >= rough)
    left, right = min(-1, floor(lo / step)), max(1, ceil(hi / step))

    def x(value):
        return 285 + float((value / step - left) / (right - left)) * 465

    coverage = ("All requested weeks were usable in both downloads." if row["complete"] else
                f'Partial coverage. Matched {row["paired_first_38"]}/38 early weeks and '
                f'{row["paired_last_3"]}/3 final weeks.')
    description = " ".join(f"{label} {display(value)}." for label, value, _ in bars)
    svg = [f"""<svg xmlns="http://www.w3.org/2000/svg" width="940" height="450"
 viewBox="0 0 940 450" role="img" aria-labelledby="title description">
<title id="title">How two choices changed HMPV positivity</title>
<desc id="description">Changes in percentage points. Later minus earlier download, then
shorter minus longer window. {description} {coverage}</desc>
<rect width="940" height="450" fill="#ffffff"/>
<g font-family="Arial, Helvetica, sans-serif" fill="#142e44">
<text x="28" y="41" font-size="28" font-weight="bold">How two choices changed HMPV positivity</text>
<text x="28" y="73" font-size="17">Change in percentage points · National tests · Weeks ending January 3 to October 10, 2026</text>
<text x="28" y="110" font-size="18" font-weight="bold" fill="#254d8b">Change the download · {late} minus {early}, same weeks</text>
<text x="28" y="247" font-size="18" font-weight="bold" fill="#00685d">Drop the last three weeks · First 38 minus all 41, same download</text>"""]
    for tick in range(left, right + 1):
        pos = x(tick * step)
        color = "#52697c" if tick == 0 else "#dbe3ea"
        label = "0" if not tick else f"{float(tick * step):.4g}".replace("-", "−")
        svg.append(f'<path d="M{pos:.2f} 124v83 M{pos:.2f} 261v84" stroke="{color}"/>')
        svg.append(f'<text x="{pos:.2f}" y="369" text-anchor="middle" font-size="15">{label}</text>')
    for i, (label, value, y) in enumerate(bars):
        color = "#305da1" if i < 2 else "#007468"
        svg.append(f'<text x="28" y="{y+6}" font-size="17">{label}</text>')
        if value is not None:
            start, end = sorted((x(0), x(value)))
            svg.append(f'<rect x="{start:.2f}" y="{y-10}" width="{end-start:.2f}" height="20" fill="{color}"/>')
        svg.append(f'<text x="912" y="{y+6}" font-size="18" font-weight="bold" text-anchor="end">{display(value)}</text>')
    svg.append(f"""<path d="M28 387H912" stroke="#cdd8de"/>
<text x="28" y="411" font-size="15">{coverage} The two downloads cannot explain why counts changed.</text>
<text x="28" y="434" font-size="14">CDC NREVSS · rgnm-fkqb · Independent analysis of reported tests. No government endorsement implied.</text>
</g></svg>""")
    return "\n".join(svg) + "\n"


def cell(row):
    if row["percent"] is None:
        return "<td>Unavailable<small>No paired weeks</small></td>"
    return (f'<td>{display(row["percent"], signed=False)}%'
            f'<small>{row["detections"]:,} / {row["tests"]:,}</small></td>')


def column_date(iso_date):
    when = date.fromisoformat(iso_date)
    month = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()[when.month - 1]
    return f'<time datetime="{iso_date}">{month} {when.day}<small>{when.year}</small></time>'


def section(result, row, dates):
    name = row["pathogen"]
    cells = [w for w in result["windows"] if w["pathogen"] == name]
    weeks = [w for w in result["weeks"] if w["pathogen"] == name]
    hidden = sum(w["same_percent_changed_counts"] for w in weeks)
    date_only = sum(w["posted_date_only"] for w in weeks)
    header = NAMES[name] if name == NAMES[name] else f"{NAMES[name]} ({name})"
    lines = [f'<section id="{name}"><h2>{header}</h2>']
    if row["complete"]:
        full, short = row["revision_41_pp"], row["revision_38_pp"]
        if full * short < 0:
            finding = "The direction of the revision changes when the last three weeks are removed."
        elif row["earlier_window_pp"] * row["later_window_pp"] > 0:
            verb = "raised" if row["earlier_window_pp"] > 0 else "lowered"
            finding = f"Dropping the final three weeks {verb} pooled positivity in both downloads."
        else:
            finding = "Compare the effects of dropping the final three weeks across downloads."
        lines.append(f"<p>{finding} Both downloads cover all 41 weeks.</p>")
    else:
        lines.append('<p class="warn">Partial coverage. Both columns use only weeks with usable '
                     'counts and positive test totals in both downloads. See the weekly CSV for exclusions.</p>')
    lines.append(f"""<div class="scroll" tabindex="0" role="region" aria-label="{name} comparison">
<table><caption>Positivity and positive tests / total tests</caption>
<thead><tr><th scope="col">Weeks ending in 2026</th><th scope="col">{column_date(dates[0])}</th>
<th scope="col">{column_date(dates[1])}</th><th scope="col">Later − earlier<small>points</small></th></tr></thead><tbody>""")
    for n, end in ((41, "Oct 10"), (38, "Sep 19")):
        early, late = [c for c in cells if c["requested_weeks"] == n]
        change = display(row[f"revision_{n}_pp"])
        lines.append(f"""<tr><th scope="row">Jan 3 – <span>{end}</span><small>{early['paired_weeks']} of {n} weeks paired</small></th>
{cell(early)}{cell(late)}<td>{change}</td></tr>""")
    lines.append(f"""<tr><th scope="row">Shorter − longer<small>points</small></th>
<td>{display(row['earlier_window_pp'])}</td><td>{display(row['later_window_pp'])}</td>
<td>{display(row['interaction_pp'])}<small>Change in effect</small></td></tr>
</tbody></table></div>""")
    if row["net_pp"] is not None:
        lines.append(f"""<p>From the earlier 41-week estimate to the later 38-week estimate,
switching the download first gives <strong>{display(row['release_first_pp'], digits=6)}</strong> points.
Switching the window first gives <strong>{display(row['window_first_pp'], digits=6)}</strong> points.</p>""")
    else:
        lines.append("<p>Both paths require paired weeks in the first 38 and in the final three.</p>")
    paired = sum(r["paired"] for r in weeks)
    if paired:
        lines.append(f"<p>The displayed percentage stayed the same despite revised counts in "
                 f"<strong>{hidden}</strong> of {paired} paired weeks. "
                 f"The posting date was the only recorded change in <strong>{date_only}</strong> weeks.</p>")
    example = next((r for r in weeks if r["same_percent_changed_counts"]
                    and r["detection_delta"] and r["test_delta"]), None)
    if example:
        lines.append(f"""<p>For the week ending {example['week_end']}, the counts changed from
{example['old_detections']:,} / {example['old_tests']:,} to {example['new_detections']:,} / {example['new_tests']:,}.
Both downloads showed {example['new_percent_pos']:.2f}%.</p>""")
    lines.append("</section>")
    return "\n".join(lines)


def report(result, provenance):
    dates = capture_dates(provenance)
    hmpv = result["contrasts"][0]
    if hmpv["complete"]:
        lead = (f"For human metapneumovirus (HMPV), the later download changed 41-week positivity by "
                f"<strong>{display(hmpv['revision_41_pp'])}</strong> percentage points. "
                f"Dropping the last three weeks changed it by "
                f"<strong>{display(hmpv['earlier_window_pp'])}</strong> points in the first download "
                f"and <strong>{display(hmpv['later_window_pp'])}</strong> in the second.")
    else:
        lead = "HMPV coverage is incomplete. Check the paired weeks in each table before comparing values."
    sections = "\n".join(section(result, row, dates) for row in result["contrasts"])
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Release revisions and reporting windows | CDC NREVSS study</title>
<style>
*{{box-sizing:border-box}} body{{margin:0 auto;max-width:990px;padding:1.25rem;
font:1rem/1.55 system-ui,sans-serif;color:#152f46;background:#fff;font-variant-numeric:tabular-nums}}
h1,h2{{line-height:1.2;letter-spacing:-.03em}} h1{{font-size:clamp(1.9rem,4vw,2.7rem);margin:.6em 0}}
header b{{color:#00685d;letter-spacing:.08em;font-size:.86rem}}
section,footer{{border-top:1px solid #b8c8d2;margin-top:1.6rem;padding-top:.6rem}}
p{{max-width:82ch}} nav{{display:flex;gap:.5rem 1.4rem;flex-wrap:wrap;margin:1.2rem 0}}
main>a{{display:block}} a{{color:#155198;text-underline-offset:3px}} :focus-visible{{outline:3px solid #ae4900;outline-offset:3px}}
.scroll{{overflow:auto}} img{{display:block;width:100%}}
table{{border-collapse:collapse;width:100%;min-width:630px;font-size:1.08rem}}
caption{{text-align:left;padding:.4rem 0;color:#40576b}}
th,td{{padding:.7rem .8rem;text-align:right;border-bottom:1px solid #c9d5df}}
th:first-child{{text-align:left}} th span{{white-space:nowrap}} thead{{background:#eef3f9}} tbody tr:last-child{{background:#e6f4ef}}
small{{display:block;font-size:.88rem;color:#3c5365;font-weight:400}}
.warn{{border-left:4px solid #a94011;padding-left:1em}} footer{{font-size:.93rem}}
@media(max-width:700px){{
body{{padding:.9rem}}header b{{font-size:.75rem}}nav{{gap:.4rem .9rem}}
table{{font-size:.86rem;table-layout:fixed;min-width:335px}}caption{{font-size:.94rem}}
th,td{{padding:.55rem .2rem}}small{{font-size:.77rem}}th:first-child{{width:26%}}
}}
@media print{{section,.scroll{{break-inside:avoid}}nav{{display:none}}img,table{{min-width:0}}body{{font-size:10pt}}table{{font-size:10pt}}}}
</style></head>
<body><header><b>NATIONAL LABORATORY DATA · 2026</b>
<h1>Did the counts change, or did the window change?</h1>
<p>{lead}</p>
<p>Read across a row to compare downloads for the same weeks. Read down a column to see
what happens when the window ends on September 19 instead of October 10. The last cell
shows how much the window effect changed between downloads.</p></header>
<nav aria-label="Study sections"><a href="#HMPV">HMPV</a><a href="#Adenovirus">Adenovirus</a>
<a href="#PIV">PIV</a><a href="#data">Data and methods</a></nav>
<main><a href="hmpv.svg" aria-label="Open the full-size HMPV figure">
<img alt="Four HMPV differences on a shared percentage-point scale. The next table gives the values." src="hmpv.svg"></a>
{sections}
</main><footer id="data"><h2>Data and methods</h2>
<p>For each virus, divide the total positive tests by the total tests on paired weeks and multiply by 100.
The tables show percentage-point differences, calculated before rounding. Each path goes from the
upper left estimate to the lower right. The calculation checks both paths with exact fractions.</p>
<p>These national Combined Type records count tests. They cannot establish population prevalence,
the timing of revisions or why reports changed. The column dates identify downloads.
The weekly CSV lists CDC publication dates separately.</p>
<nav aria-label="Local study files"><a href="windows.csv">Pooled counts</a><a href="contrasts.csv">Differences</a>
<a href="weekly_changes.csv">Weekly records</a><a href="provenance.json">Input details</a>
<a href="hmpv.svg">Full-size figure</a></nav>
<p>CDC provides the <a href="{escape(provenance['source_page'])}">original NREVSS data</a>.
This independent analysis and its links imply no endorsement by CDC, ATSDR, HHS or the US government.</p>
</footer></body></html>
"""
