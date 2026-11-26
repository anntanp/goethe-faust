#!/usr/bin/env python3
# Purpose:  For each sector × mediatype, aggregate htype counts from all
#           dctype_sparte*.csv files.
# Usage:    python scripts/count_htype_by_sector.py
# Inputs:   output/dctype_sparte*.csv  (one file per sector)
#           ../gemea/data/reference/ddb-htypes.csv, ddb-sectors.csv, ddb-mediatypes.csv
#           (vocnet labels, code → label_en; GEMEA_ROOT overrides ../gemea)
# Outputs:  output/htype_by_sector.csv
#           Columns: sector, sector_label, mediatype, htype, htype_label, count
# Deps:     stdlib only (csv, os, pathlib, collections, re)

import csv
import os
import re
from collections import defaultdict
from pathlib import Path

ROOT   = Path(__file__).resolve().parents[1]
OUTDIR = ROOT / "output"
OUTPUT = OUTDIR / "htype_by_sector.csv"

# Label lookups: vocnet skos:prefLabel (en), one shared copy in the gemea repo (data/reference/).
# GEMEA_ROOT overrides the default sibling checkout ../gemea.
REFERENCE_DIR = Path(os.environ.get("GEMEA_ROOT", ROOT.parent / "gemea")) / "data" / "reference"


def load_labels(filename: str) -> dict[str, str]:
    """code -> English label from one vocnet lookup in gemea/data/reference/."""
    path = REFERENCE_DIR / filename
    if not path.is_file():
        raise FileNotFoundError(f"{path} missing (set GEMEA_ROOT to the gemea checkout)")
    with path.open(newline="", encoding="utf-8") as fh:
        return {row["code"].strip(): row["label_en"].strip() for row in csv.DictReader(fh)}


SECTOR_RE = re.compile(r"dctype_(sparte\d+)\.csv$")


def load_htype_labels() -> dict[str, str]:
    return load_labels("ddb-htypes.csv")


def main() -> None:
    htype_labels = load_htype_labels()
    sector_labels = load_labels("ddb-sectors.csv")
    mt_labels = {**load_labels("ddb-mediatypes.csv"), "any": "Any"}

    # (sector, mediatype, htype) → count
    agg: dict[tuple, int] = defaultdict(int)

    sector_files = sorted(OUTDIR.glob("dctype_sparte*.csv"))
    if not sector_files:
        raise FileNotFoundError(f"No dctype_sparte*.csv files found in {OUTDIR}")

    for path in sector_files:
        m = SECTOR_RE.search(path.name)
        if not m:
            continue
        sector = m.group(1)
        with path.open(newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                mt    = row["mediatype"].strip()
                htype = row["htype"].strip()
                count = int(row["count"] or 0)
                agg[(sector, mt, htype)] += count

    out_rows = [
        {
            "sector":       sector,
            "sector_label": sector_labels.get(sector, sector),
            "mediatype":    mt_labels.get(mt, mt),
            "htype":        htype,
            "htype_label":  htype_labels.get(htype, ""),
            "count":        count,
        }
        for (sector, mt, htype), count in sorted(
            agg.items(), key=lambda x: (x[0][0], x[0][1], -x[1])
        )
    ]

    fields = ["sector", "sector_label", "mediatype", "htype", "htype_label", "count"]
    with OUTPUT.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(out_rows)

    print(f"Wrote {len(out_rows)} rows → {OUTPUT}")


if __name__ == "__main__":
    main()
