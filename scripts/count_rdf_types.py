#!/usr/bin/env python3
"""count_rdf_types: how many instances each rdf:type class has in an N-Triples file.

Usage:   python scripts/count_rdf_types.py [INPUT] --out FILE [--limit N] [--dry-run] [--force]
Inputs:  INPUT, an N-Triples file; default output/ddbedm-goethe-faust.nt in this project
         (the Goethe-Faust DDB-EDM export loaded into the SHMARQL store, about 1.3 GB).
Outputs: FILE, a CSV with columns class_iri, instances (sorted by instances, descending), written
         atomically via .tmp and refused if present unless --force.
         Exit codes: 0 success, 1 failure (missing input, unwritable output), 2 usage error.
Deps:    Python 3.9+, standard library only; reuses die() and write_csv() of
         count_ddbedm2014_elements.py (same folder).
Assumes: - One triple per line, as N-Triples requires; lines whose predicate is not rdf:type are skipped.
         - "instances" counts rdf:type triples, so a subject with two classes counts once per class.
         - Objects of rdf:type are IRIs; any other object form is counted as written.
         - One pass reads the whole file (a few minutes); counters are bounded by the number of classes.
           An interrupted run restarts from the beginning.
Written for the colours of the SHMARQL entity graph view (classes of the Goethe-Faust store), 2026-12-04.
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from collections import Counter
from pathlib import Path

from count_ddbedm2014_elements import die, write_csv

PROJECT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_INPUT = PROJECT_DIR / "output" / "ddbedm-goethe-faust.nt"
RDF_TYPE = "<http://www.w3.org/1999/02/22-rdf-syntax-ns#type>"
HEADER = ["class_iri", "instances"]

log = logging.getLogger("count_rdf_types")


def type_object(line: str) -> str | None:
    """The class IRI (without <>) of an rdf:type triple line, or None for any other line."""
    parts = line.split(" ", 2)
    if len(parts) < 3 or parts[1] != RDF_TYPE:
        return None
    obj = parts[2].rstrip()
    if obj.endswith("."):
        obj = obj[:-1].rstrip()
    if obj.startswith("<") and obj.endswith(">"):
        obj = obj[1:-1]
    return obj or None


def count_types(lines, limit: int | None = None) -> Counter:
    """Count rdf:type objects over an iterable of N-Triples lines (at most `limit` lines)."""
    counts: Counter = Counter()
    for number, line in enumerate(lines, start=1):
        if limit is not None and number > limit:
            break
        cls = type_object(line)
        if cls is not None:
            counts[cls] += 1
    return counts


def rows_of(counts: Counter) -> list:
    """CSV rows sorted by instances (descending), then class IRI."""
    return [[cls, n] for cls, n in sorted(counts.items(), key=lambda item: (-item[1], item[0]))]


def parse_args(argv: list) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("input", nargs="?", type=Path, default=DEFAULT_INPUT, help="N-Triples file")
    parser.add_argument("--out", type=Path, required=True, help="CSV file to write")
    parser.add_argument("--limit", type=int, default=None, help="read only the first N lines")
    parser.add_argument("--dry-run", action="store_true", help="count and print, write nothing")
    parser.add_argument("--force", action="store_true", help="overwrite an existing output file")
    return parser.parse_args(argv)


def preflight(args: argparse.Namespace) -> None:
    """Check input, output folder and overwrite guard before reading the file."""
    if not args.input.is_file():
        die(f"{args.input} not found (export the N-Triples file first, or pass INPUT)")
    if args.limit is not None and args.limit < 1:
        die("--limit must be at least 1", code=2)
    if args.dry_run:
        return
    if not args.out.parent.is_dir() or not os.access(args.out.parent, os.W_OK):
        die(f"{args.out.parent} is not a writable folder (create it first)")
    if args.out.exists() and not args.force:
        die(f"{args.out} exists (pass --force to overwrite)")


def main(argv: list | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    args = parse_args(sys.argv[1:] if argv is None else argv)
    preflight(args)
    with open(args.input, encoding="utf-8", errors="replace") as handle:
        counts = count_types(handle, args.limit)
    rows = rows_of(counts)
    for cls, n in rows:
        log.info("%10d  %s", n, cls)
    if args.dry_run:
        log.info("dry run: %s not written", args.out)
        return 0
    write_csv(args.out, HEADER, rows)
    log.info("wrote %d classes to %s", len(rows), args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
