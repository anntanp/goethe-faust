#!/usr/bin/env python3
"""count_ddbedm2014_elements: how many Goethe-Faust records still use the DDB-EDM elements described in 2014.

Usage:   python scripts/count_ddbedm2014_elements.py [INPUT] --out-dir DIR [--limit N] [--dry-run] [--force]
Inputs:  INPUT, the corpus as gzipped JSONL, one DDB record per line; default
         data/items-all-goethe-faust.json.gz in this project (about 284 MB compressed).
Outputs: two CSV files in DIR (written atomically via .tmp, refused if present unless --force):
           ddbedm2014-elements-by-sector.csv   records per sector using each 2014 element, and the share
           mapping-version-by-sector.csv       records per sector and properties.mapping-version,
                                               with the first and last ingest-date
         Exit codes: 0 success, 1 failure (missing input, unwritable output, malformed record), 2 usage error.
Deps:    Python 3.9+, standard library only.
Assumes: - The 2014 elements are those Rühle, Schulze & Büchner (2014, DC-2014, `ruehle2014ddbedm`) list
           as DDB-specific (red) or not yet implemented by Europeana (green) and that the 2026 DDB JSON
           schema still contains (gemea/data/schema/json_schema_paths.csv, checked 2026-11-22).
         - An element counts as used when its path holds a non-empty value; lists and single objects
           are both handled, since the JSON has both forms (e.g. Event and Event[]).
         - The sector is the first URI in provider-info.domains[], as in analyse_items.py; labels are the
           English skos:prefLabel of each concept at ddb.vocnet.org (fetched 2026-11-22), except sectors 3
           and 5, which use Ann's preferred labels (gemea/data/reference/ddb-sectors-preferred.csv, 2026-11-29).
         - A domain value that is not a vocnet URI (e.g. the literal "Museum") keeps its value as the code
           and gets the label "(not a sector URI)"; it is not folded into a sector.
         - A gzip stream cannot seek, so an interrupted run restarts from the beginning; one pass over the
           Goethe-Faust corpus takes a few minutes. Counters are bounded by sectors x elements x versions,
           not by the number of records.
Written for the TGDK paper (onto-engg-review §4.4, item 2), 2026-11-22.
"""

import argparse
import csv
import gzip
import json
import logging
import os
import resource
import sys
from collections import Counter, defaultdict
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_INPUT = PROJECT_DIR / "data" / "items-all-goethe-faust.json.gz"
ELEMENTS_CSV = "ddbedm2014-elements-by-sector.csv"
VERSIONS_CSV = "mapping-version-by-sector.csv"

SECTOR_LABELS = {
    "http://ddb.vocnet.org/sparte/sparte001": "Archive",
    "http://ddb.vocnet.org/sparte/sparte002": "Library",
    "http://ddb.vocnet.org/sparte/sparte003": "Monument Preservation",
    "http://ddb.vocnet.org/sparte/sparte004": "Research",
    "http://ddb.vocnet.org/sparte/sparte005": "Multimedia Library",
    "http://ddb.vocnet.org/sparte/sparte006": "Museum",
    "http://ddb.vocnet.org/sparte/sparte007": "Other",
}
NO_SECTOR = "(none)"
NOT_A_SECTOR_URI = "(not a sector URI)"

# element name -> list of alternative paths into the record; "red" = DDB-specific in 2014,
# "green" = in EDM but not implemented by Europeana in 2013 (ruehle2014ddbedm, §4, pp. 29-30)
ELEMENTS = {
    "hierarchyType": ("red", [["edm", "RDF", "ProvidedCHO", "hierarchyType"],
                              ["edm", "RDF", "PhysicalThing", "hierarchyType"]]),
    "hierarchyPosition": ("red", [["edm", "RDF", "ProvidedCHO", "hierarchyPosition"],
                                  ["edm", "RDF", "PhysicalThing", "hierarchyPosition"]]),
    "aggregationEntity": ("red", [["edm", "RDF", "ProvidedCHO", "aggregationEntity"],
                                  ["edm", "RDF", "PhysicalThing", "aggregationEntity"]]),
    "aggregator": ("red", [["edm", "RDF", "Aggregation", "aggregator"]]),
    "P11_had_participant": ("red", [["edm", "RDF", "Event", "P11_had_participant"]]),
    "PhysicalThing": ("green", [["edm", "RDF", "PhysicalThing"]]),
    "Event": ("green", [["edm", "RDF", "Event"]]),
}
ANY_RED = "any red-list element"

log = logging.getLogger("count_ddbedm2014_elements")


def die(message: str, code: int = 1) -> None:
    """Print an error with a fix hint to stderr and exit."""
    print(f"ERROR: {message}", file=sys.stderr)
    sys.exit(code)


def is_filled(value) -> bool:
    """True when a JSON value carries content (not None, empty string, list or dict)."""
    if value is None:
        return False
    if isinstance(value, (str, list, dict)):
        return len(value) > 0
    return True


def values_at(node, path: list):
    """Yield every value found at path, descending into lists along the way."""
    if not path:
        yield node
        return
    if isinstance(node, list):
        for item in node:
            yield from values_at(item, path)
        return
    if isinstance(node, dict) and path[0] in node:
        yield from values_at(node[path[0]], path[1:])


def has_any_path(record: dict, paths: list) -> bool:
    """True when at least one of the paths holds a non-empty value."""
    return any(is_filled(value) for path in paths for value in values_at(record, path))


def sector_of(record: dict) -> str:
    """The first provider domain URI, or NO_SECTOR."""
    domains = (record.get("provider-info") or {}).get("domains") or []
    if isinstance(domains, str):
        domains = [domains]
    return domains[0] if domains else NO_SECTOR


def count_record(record: dict, totals: Counter, element_hits: Counter, versions: dict) -> None:
    """Add one record to the running counters."""
    sector = sector_of(record)
    totals[sector] += 1
    any_red = False
    for name, (colour, paths) in ELEMENTS.items():
        if has_any_path(record, paths):
            element_hits[(sector, name)] += 1
            any_red = any_red or colour == "red"
    if any_red:
        element_hits[(sector, ANY_RED)] += 1

    properties = record.get("properties") or {}
    version = properties.get("mapping-version") or "(none)"
    ingest = properties.get("ingest-date") or ""
    entry = versions[(sector, version)]
    entry["records"] += 1
    if ingest:
        entry["first"] = min(entry["first"], ingest) if entry["first"] else ingest
        entry["last"] = max(entry["last"], ingest) if entry["last"] else ingest


def scan(input_path: Path, limit) -> tuple:
    """Stream the gzipped JSONL once and return (totals, element_hits, versions)."""
    totals, element_hits = Counter(), Counter()
    versions = defaultdict(lambda: {"records": 0, "first": "", "last": ""})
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
            count_record(record, totals, element_hits, versions)
            if line_number % 20000 == 0:
                log.info("%d records read", line_number)
    return totals, element_hits, versions


def sector_label(sector: str) -> str:
    """Ann's label for a sector URI."""
    return SECTOR_LABELS.get(sector, NOT_A_SECTOR_URI if sector != NO_SECTOR else NO_SECTOR)


def element_rows(totals: Counter, element_hits: Counter) -> list:
    """Rows for the elements CSV, one per sector and element, plus an 'all' sector."""
    names = list(ELEMENTS) + [ANY_RED]
    colours = {name: ELEMENTS[name][0] for name in ELEMENTS}
    colours[ANY_RED] = "red"
    rows = []
    for sector in sorted(totals) + ["all"]:
        records = sum(totals.values()) if sector == "all" else totals[sector]
        for name in names:
            if sector == "all":
                hits = sum(count for (s, n), count in element_hits.items() if n == name)
            else:
                hits = element_hits[(sector, name)]
            share = f"{hits / records:.4f}" if records else ""
            code = sector.rsplit("/", 1)[-1] if sector.startswith("http") else sector
            label = "all" if sector == "all" else sector_label(sector)
            rows.append([code, label, records, name, colours[name], hits, share])
    return rows


def version_rows(versions: dict) -> list:
    """Rows for the versions CSV, sorted by sector and version."""
    rows = []
    for (sector, version), entry in sorted(versions.items()):
        code = sector.rsplit("/", 1)[-1] if sector.startswith("http") else sector
        rows.append([code, sector_label(sector), version, entry["records"], entry["first"], entry["last"]])
    return rows


def write_csv(path: Path, header: list, rows: list) -> None:
    """Write rows to path via a .tmp file and an atomic rename."""
    tmp = path.with_name(path.name + ".tmp")
    try:
        with open(tmp, "w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(header)
            writer.writerows(rows)
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()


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
    for name in (ELEMENTS_CSV, VERSIONS_CSV):
        if (args.out_dir / name).exists() and not args.force:
            die(f"{args.out_dir / name} exists; pass --force to overwrite")


def parse_args(argv=None):
    """Command-line arguments."""
    parser = argparse.ArgumentParser(description="Count records using the 2014 DDB-EDM elements, per sector.")
    parser.add_argument("input", type=Path, nargs="?", default=DEFAULT_INPUT,
                        help=f"gzipped JSONL corpus (default: {DEFAULT_INPUT.relative_to(PROJECT_DIR)})")
    parser.add_argument("--out-dir", type=Path, required=True, help="directory for the two CSV files")
    parser.add_argument("--limit", type=int, default=None, help="read only the first N lines (for a trial run)")
    parser.add_argument("--dry-run", action="store_true", help="count and print a summary, write nothing")
    parser.add_argument("--force", action="store_true", help="overwrite existing CSV files")
    args = parser.parse_args(argv)
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be at least 1")
    return args


def main(argv=None) -> int:
    """Entry point."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args(argv)
    preflight(args)

    totals, element_hits, versions = scan(args.input, args.limit)
    if not totals:
        die(f"no records read from {args.input}")
    rows = element_rows(totals, element_hits)
    vrows = version_rows(versions)
    total = sum(totals.values())
    red_all = sum(count for (s, n), count in element_hits.items() if n == ANY_RED)
    log.info("%d records; %d (%.1f%%) use at least one red-list element", total, red_all, 100 * red_all / total)

    if args.dry_run:
        log.info("dry run: nothing written")
    else:
        write_csv(args.out_dir / ELEMENTS_CSV,
                  ["sector_code", "sector_label", "records", "element", "list_2014", "records_with_element", "share"],
                  rows)
        write_csv(args.out_dir / VERSIONS_CSV,
                  ["sector_code", "sector_label", "mapping_version", "records", "first_ingest_date", "last_ingest_date"],
                  vrows)
        log.info("wrote %s and %s", args.out_dir / ELEMENTS_CSV, args.out_dir / VERSIONS_CSV)
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    log.info("peak memory %.0f MB", peak / (1e6 if sys.platform == "darwin" else 1e3))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        log.error("interrupted; nothing was written (a gzip stream restarts from the beginning on rerun)")
        sys.exit(130)
