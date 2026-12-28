"""Compare two editions of the same national CDC NREVSS weeks, offline."""
import argparse
import csv
from datetime import date, timedelta
from fractions import Fraction
import hashlib
from io import StringIO
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "src"))
from compare_snapshots import compare_slot
from csv_export import spreadsheet_safe_rows
from public_audit import audit_snapshot, load_snapshot
from snapshot_contract import validate_manifest

SERIES = ("HMPV", "Adenovirus", "PIV")
WEEKS = tuple((date(2026, 1, 3) + timedelta(weeks=i)).isoformat() for i in range(41))
RELEASES = (("earlier", "old"), ("later", "new"))


def audited_slots(rows, manifest):
    """Use the public contract and additionally require this study's calendar."""
    captured = validate_manifest(manifest)
    selection = manifest["selection"]
    if (selection["first_week_end"] != WEEKS[0] or selection["last_week_end"] != WEEKS[-1]
            or set(selection["pathogens"]) != set(SERIES)):
        raise ValueError("expected all three series and 41 Saturdays from 2026-01-03 to 2026-10-10")
    slots = {}
    for slot in audit_snapshot(rows, selection)["slots"]:
        key = (slot["pathogen"], slot["week_end"])
        if slot["status"] == "invalid":
            raise ValueError(f"{key}: {slot['finding']}")
        if slot["posted_date"] and slot["posted_date"] > captured.date().isoformat():
            raise ValueError(f"{key}: posting date after capture")
        # A missing percentage is expected for a documented 0/0. Preserve
        # those two observed counts without filling in any suppressed fields.
        if slot["status"] == "unavailable":
            record = rows[slot["source_line"] - 2]
            if record["tests"] == record["detections"] == "0":
                slot.update(tests=0, detections=0)
        if slot["tests"] == 0:
            slot["status"] = "zero_tests"
        slots[key] = slot
    return captured, slots


def weekly_change(old, new):
    row = compare_slot(old, new)
    if old["posted_date"] and new["posted_date"] and old["posted_date"] > new["posted_date"]:
        raise ValueError(f"{row['pathogen']} {row['week_end']}: posting dates reversed")
    for which, slot in (("old", old), ("new", new)):
        row[which + "_detections"] = slot["detections"]
        row[which + "_percent_pos"] = slot["reported_percent_positive"]

    row["paired"] = row["old_status"] == row["new_status"] == "usable"
    row["in_first_38"] = row["week_end"] <= WEEKS[37]
    row["posted_date_only"] = (
        row["paired"] and row["posted_date_changed"] is True and not row["changed_fields"]
    )
    row["same_percent_changed_counts"] = (
        row["paired"] and (row["test_delta"] != 0 or row["detection_delta"] != 0)
        and row["old_percent_pos"] == row["new_percent_pos"]
    )
    return row


def pool(rows, release, which, captured):
    paired = [r for r in rows if r["paired"]]
    detections = sum(r[which + "_detections"] for r in paired)
    tests = sum(r[which + "_tests"] for r in paired)
    return {
        "pathogen": rows[0]["pathogen"], "release": release, "retrieved_at_utc": captured,
        "first_week_end": rows[0]["week_end"], "last_week_end": rows[-1]["week_end"],
        "requested_weeks": len(rows),
        "available_weeks": sum(r[which + "_status"] == "usable" for r in rows),
        "paired_weeks": len(paired), "excluded_weeks": len(rows) - len(paired),
        "complete": len(paired) == len(rows),
        "detections": detections if paired else None, "tests": tests if paired else None,
        "percent": Fraction(100 * detections, tests) if tests else None,
    }


def difference(a, b):
    return a - b if a is not None and b is not None else None


def contrasts(cells):
    """Four cells in percent units. Every difference below is in percentage points."""
    full, short = cells["earlier", 41], cells["earlier", 38]
    new_full, new_short = cells["later", 41], cells["later", 38]
    a, b = full["percent"], new_full["percent"]
    c, d = short["percent"], new_short["percent"]
    rev41, rev38 = difference(b, a), difference(d, c)
    tail = full["paired_weeks"] - short["paired_weeks"]
    # If the two windows contain exactly the same usable weeks, there is no
    # observed tail to remove. Do not imply a measured zero window effect.
    early = difference(c, a) if tail else None
    late = difference(d, b) if tail else None
    interaction = difference(late, early)
    net = first_release = first_window = None
    if interaction is not None:
        net = d - a
        first_release = rev41 + late
        first_window = early + rev38
        if not (first_release == first_window == net and interaction == rev38 - rev41):
            raise ArithmeticError("inconsistent two-way comparison")
    return {
        "pathogen": full["pathogen"], "complete": full["complete"],
        "paired_first_38": short["paired_weeks"], "paired_last_3": tail,
        "revision_41_pp": rev41, "revision_38_pp": rev38,
        "earlier_window_pp": early, "later_window_pp": late, "interaction_pp": interaction,
        "net_pp": net, "release_first_pp": first_release, "window_first_pp": first_window,
    }


def analyze(old_rows, old_manifest, new_rows, new_manifest):
    earlier, old = audited_slots(old_rows, old_manifest)
    later, new = audited_slots(new_rows, new_manifest)
    if earlier >= later:
        raise ValueError("capture timestamps must be strictly increasing")
    if old_manifest["selection"] != new_manifest["selection"]:
        raise ValueError("both releases must have the same selection")

    result = {"weeks": [], "windows": [], "contrasts": []}
    for pathogen in SERIES:
        weeks = [weekly_change(old[pathogen, w], new[pathogen, w]) for w in WEEKS]
        result["weeks"].extend(weeks)
        cells = {}
        for n in (41, 38):
            for (release, which), manifest in zip(RELEASES, (old_manifest, new_manifest)):
                cells[release, n] = pool(weeks[:n], release, which, manifest["retrieved_at_utc"])
        result["windows"].extend(cells.values())
        result["contrasts"].append(contrasts(cells))
    return result


def as_csv(rows):
    stream = StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
    writer.writeheader()
    for row in spreadsheet_safe_rows(rows):
        # Only the export rounds. Keep negative differences numeric in spreadsheets.
        writer.writerow({k: format(v, ".12f") if isinstance(v, Fraction) else v
                         for k, v in row.items()})
    return stream.getvalue()


def build(earlier, later):
    from study_report import figure, report

    old_rows, old_meta = load_snapshot(earlier)
    new_rows, new_meta = load_snapshot(later)
    result = analyze(old_rows, old_meta, new_rows, new_meta)
    provenance = {"dataset_id": old_meta["dataset_id"], "source": old_meta["source"],
                  "source_page": old_meta["source_page"], "selection": old_meta["selection"]}
    for (release, which), directory, meta in zip(RELEASES, (earlier, later), (old_meta, new_meta)):
        provenance[release] = {
            "retrieved_at_utc": meta["retrieved_at_utc"], "download_url": meta["download_url"],
            "posted_dates": sorted({r[which + "_posted_date"] for r in result["weeks"]
                                    if r[which + "_posted_date"]}),
            "manifest_sha256": hashlib.sha256((directory / "manifest.json").read_bytes()).hexdigest(),
            "data_sha256": meta["sha256"], "metadata_sha256": meta["metadata_sha256"],
        }
    return {
        "weekly_changes.csv": as_csv(result["weeks"]),
        "windows.csv": as_csv(result["windows"]),
        "contrasts.csv": as_csv(result["contrasts"]),
        "provenance.json": json.dumps(provenance, indent=2) + "\n",
        "hmpv.svg": figure(result, provenance),
        "report.html": report(result, provenance),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--earlier", type=Path, default=ROOT / "data/public")
    parser.add_argument("--later", type=Path, default=ROOT / "data/public-2026-12-28")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output", type=Path, help="write the comparison to a new directory")
    mode.add_argument("--check", action="store_true", help="reproduce the bundled results in memory")
    args = parser.parse_args()
    try:
        files = build(args.earlier, args.later)
        if args.check:
            changed = [name for name, body in files.items()
                       if (HERE / "results" / name).read_bytes() != body.encode("utf-8")]
            if changed:
                raise ValueError(f"reference mismatch in {', '.join(changed)}")
            print("All six study outputs match the saved comparison byte for byte.")
        else:
            if any(args.output.resolve().is_relative_to(p.resolve())
                   for p in (args.earlier, args.later)):
                raise ValueError("output must be outside both snapshots")
            args.output.mkdir(parents=True, exist_ok=False)
            for name, body in files.items():
                (args.output / name).write_bytes(body.encode("utf-8"))
            print(f"Comparison saved to {args.output / 'report.html'}")
    except (OSError, ValueError, csv.Error, KeyError, ArithmeticError) as error:
        parser.exit(2, f"release comparison failed: {error}\n")


if __name__ == "__main__":
    main()
