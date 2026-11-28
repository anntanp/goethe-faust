#!/usr/bin/env python3
"""count_dc_relation: how the Goethe-Faust records fill dc:relation, with text or with a URI.

Usage:   python scripts/count_dc_relation.py [INPUT] --out-dir DIR [--limit N] [--dry-run] [--force]
Inputs:  INPUT, the corpus as gzipped JSONL, one DDB record per line (fetched from the DDB API); default
         data/items-all-goethe-faust.json.gz in this project (about 284 MB compressed).
Outputs: two CSV files in DIR (written atomically via .tmp, refused if present unless --force):
           dc-relation-by-sector.csv            per sector: records, records with dc:relation, values,
                                                text and URI values, records with text / URI / both
           dc-relation-by-mapping-version.csv   the same record counts per properties.mapping-version
         Exit codes: 0 success, 1 failure (missing input, unwritable output, malformed record), 2 usage error.
Deps:    Python 3.9+, standard library only; reuses helpers of count_ddbedm2014_elements.py (same folder).
Assumes: - dc:relation is the key `relation` under edm.RDF.ProvidedCHO; a single object and a list are
           both handled, as is a ProvidedCHO given as a list.
         - A value is a URI value when its `resource` starts with http:// or https://, otherwise a text
           value when its `$` (or the bare string) is not empty; empty entries are not counted.
           Other `resource` forms (internal ids, urn:) count as "other".
         - The sector is the first URI in provider-info.domains[] (as count_ddbedm2014_elements.py).
         - A gzip stream cannot seek, so an interrupted run restarts from the beginning; one pass takes a
           few minutes. Counters are bounded by sectors and mapping versions, not by the number of records.
Written for the quality entry `DDBEDM-19 dc:relation as text` (GeMeA structural inventory), 2026-11-28.
"""

import argparse
import gzip
import json
import logging
import os
import sys
from collections import Counter
from pathlib import Path

from count_ddbedm2014_elements import die, sector_label, sector_of, write_csv

PROJECT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_INPUT = PROJECT_DIR / "data" / "items-all-goethe-faust.json.gz"
SECTOR_CSV = "dc-relation-by-sector.csv"
VERSION_CSV = "dc-relation-by-mapping-version.csv"
NO_VERSION = "(none)"
RECORD_COUNTERS = ["records", "records_with_relation", "records_with_text_value",
                   "records_with_uri_value", "records_with_text_and_uri"]
VALUE_COUNTERS = ["relation_values", "text_values", "uri_values", "other_values"]

log = logging.getLogger("count_dc_relation")


def as_list(value) -> list:
    """Return value as a list: None -> [], a single item -> [item]."""
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def relation_entries(record: dict) -> list:
    """All dc:relation entries of a record's ProvidedCHO node(s)."""
    rdf = (record.get("edm") or {}).get("RDF") or {}
    entries = []
    for cho in as_list(rdf.get("ProvidedCHO")):
        if isinstance(cho, dict):
            entries.extend(as_list(cho.get("relation")))
    return entries


def value_kind(entry) -> str:
    """Classify one dc:relation entry: 'uri', 'text', 'other' or '' for an empty entry."""
    if isinstance(entry, str):
        return "text" if entry.strip() else ""
    if not isinstance(entry, dict):
        return ""
    resource = (entry.get("resource") or "").strip()
    if resource.startswith(("http://", "https://")):
        return "uri"
    if resource:
        return "other"
    return "text" if str(entry.get("$") or "").strip() else ""


def count_record(record: dict, by_sector: Counter, by_version: Counter) -> None:
    """Add one record to the per-sector and per-mapping-version counters."""
    kinds = Counter(kind for kind in map(value_kind, relation_entries(record)) if kind)
    sector = sector_of(record)
    version = (record.get("properties") or {}).get("mapping-version") or NO_VERSION
    flags = {
        "records": True,
        "records_with_relation": bool(kinds),
        "records_with_text_value": kinds["text"] > 0,
        "records_with_uri_value": kinds["uri"] > 0,
        "records_with_text_and_uri": kinds["text"] > 0 and kinds["uri"] > 0,
    }
    for name, hit in flags.items():
        if hit:
            by_sector[(sector, name)] += 1
            by_version[(version, name)] += 1
    by_sector[(sector, "relation_values")] += sum(kinds.values())
    by_sector[(sector, "text_values")] += kinds["text"]
    by_sector[(sector, "uri_values")] += kinds["uri"]
    by_sector[(sector, "other_values")] += kinds["other"]


def scan(input_path: Path, limit) -> tuple:
    """Stream the gzipped JSONL once and return (by_sector, by_version)."""
    by_sector, by_version = Counter(), Counter()
    with gzip.open(input_path, "rt", encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, start=1):
            if limit is not None and line_number > limit:
                break
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as error:
                die(f"line {line_number} is not valid JSON ({error.msg}); is {input_path} gzipped JSONL?")
            count_record(record, by_sector, by_version)
            if line_number % 20000 == 0:
                log.info("%d records read", line_number)
    return by_sector, by_version


def sector_rows(by_sector: Counter) -> list:
    """One row per sector, sorted by sector URI, then a total row."""
    sectors = sorted({key for key, _ in by_sector})
    columns = RECORD_COUNTERS + VALUE_COUNTERS
    rows = [[sector, sector_label(sector)] + [by_sector[(sector, name)] for name in columns] for sector in sectors]
    rows.append(["(all)", "(all)"] + [sum(by_sector[(sector, name)] for sector in sectors) for name in columns])
    return rows


def version_rows(by_version: Counter) -> list:
    """One row per mapping version, sorted as text."""
    versions = sorted({key for key, _ in by_version})
    return [[version] + [by_version[(version, name)] for name in RECORD_COUNTERS] for version in versions]


def preflight(args) -> None:
    """Check input, output directory and overwrite guard before reading anything."""
    if not args.input.is_file():
        die(f"input not found: {args.input} (expected goethe-faust/data/items-all-goethe-faust.json.gz)")
    with open(args.input, "rb") as handle:
        if handle.read(2) != b"\x1f\x8b":
            die(f"{args.input} is not gzip-compressed; pass the .json.gz corpus file")
    log.info("input %s, %.0f MB", args.input, args.input.stat().st_size / 1e6)
    if args.dry_run:
        return
    if not args.out_dir.is_dir():
        die(f"output directory not found: {args.out_dir} (create it first)")
    if not os.access(args.out_dir, os.W_OK):
        die(f"output directory not writable: {args.out_dir}")
    for name in (SECTOR_CSV, VERSION_CSV):
        if (args.out_dir / name).exists() and not args.force:
            die(f"{args.out_dir / name} exists; pass --force to overwrite")


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Count text and URI values of dc:relation in the Goethe-Faust corpus.")
    parser.add_argument("input", nargs="?", type=Path, default=DEFAULT_INPUT, help="gzipped JSONL corpus")
    parser.add_argument("--out-dir", type=Path, required=True, help="existing directory for the two CSV files")
    parser.add_argument("--limit", type=int, default=None, help="read only the first N lines (for a quick check)")
    parser.add_argument("--dry-run", action="store_true", help="count and report, write nothing")
    parser.add_argument("--force", action="store_true", help="overwrite existing CSV files")
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    preflight(args)
    by_sector, by_version = scan(args.input, args.limit)
    rows = sector_rows(by_sector)
    total = rows[-1]
    log.info("%s records, %s with dc:relation, %s with a text value", total[2], total[3], total[4])
    if args.dry_run:
        log.info("dry run: nothing written")
        return 0
    write_csv(args.out_dir / SECTOR_CSV, ["sector", "sector_label"] + RECORD_COUNTERS + VALUE_COUNTERS, rows)
    write_csv(args.out_dir / VERSION_CSV, ["mapping_version"] + RECORD_COUNTERS, version_rows(by_version))
    log.info("wrote %s and %s", args.out_dir / SECTOR_CSV, args.out_dir / VERSION_CSV)
    return 0


if __name__ == "__main__":
    sys.exit(main())
