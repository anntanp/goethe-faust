"""Unit tests for count_ddbedm2014_elements.py. Run: .venv/bin/python -m pytest scripts/tests -q"""

import csv
import gzip
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import count_ddbedm2014_elements as script  # noqa: E402

LIBRARY = "http://ddb.vocnet.org/sparte/sparte002"
ARCHIVE = "http://ddb.vocnet.org/sparte/sparte001"

LIBRARY_WITH_HIERARCHY = {
    "properties": {"mapping-version": "6.18", "ingest-date": "2026-01-07T15:40:43+0100"},
    "provider-info": {"domains": [LIBRARY]},
    "edm": {"RDF": {"ProvidedCHO": {"hierarchyType": "htype_007", "hierarchyPosition": "1"},
                    "Aggregation": {"aggregator": "Deutsche Digitale Bibliothek"}}},
}
ARCHIVE_WITH_EVENT_LIST = {
    "properties": {"mapping-version": "6.17", "ingest-date": "2025-05-01T10:00:00+0200"},
    "provider-info": {"domains": [ARCHIVE]},
    "edm": {"RDF": {"Event": [{"P11_had_participant": [{"resource": "http://d-nb.info/gnd/118540238"}]}],
                    "PhysicalThing": [{"hierarchyType": "htype_018"}]}},
}
PLAIN_RECORD = {
    "properties": {"mapping-version": "6.18", "ingest-date": "2026-02-01T09:00:00+0100"},
    "provider-info": {"domains": [LIBRARY]},
    "edm": {"RDF": {"ProvidedCHO": {"hierarchyType": "", "title": "Faust"}}},
}


def write_corpus(path: Path, records: list) -> Path:
    """Write records as gzipped JSONL."""
    with gzip.open(path, "wt", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record) + "\n")
    return path


def read_csv(path: Path) -> list:
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


@pytest.mark.parametrize("value, expected", [
    (None, False), ("", False), ([], False), ({}, False), ("x", True), (["a"], True), (0, True),
])
def test_is_filled_treats_empty_values_as_missing(value, expected):
    assert script.is_filled(value) is expected


def test_has_any_path_finds_value_inside_a_list():
    paths = script.ELEMENTS["P11_had_participant"][1]

    assert script.has_any_path(ARCHIVE_WITH_EVENT_LIST, paths) is True


def test_has_any_path_ignores_empty_string():
    paths = script.ELEMENTS["hierarchyType"][1]

    assert script.has_any_path(PLAIN_RECORD, paths) is False


def test_sector_of_missing_domains_returns_none_marker():
    assert script.sector_of({"provider-info": {}}) == script.NO_SECTOR


def test_main_writes_element_shares_per_sector(tmp_path):
    corpus = write_corpus(tmp_path / "corpus with space.json.gz",
                          [LIBRARY_WITH_HIERARCHY, ARCHIVE_WITH_EVENT_LIST, PLAIN_RECORD])

    exit_code = script.main([str(corpus), "--out-dir", str(tmp_path)])

    assert exit_code == 0
    rows = read_csv(tmp_path / script.ELEMENTS_CSV)
    library_htype = next(r for r in rows if r["sector_label"] == "Library" and r["element"] == "hierarchyType")
    assert (library_htype["records"], library_htype["records_with_element"], library_htype["share"]) == ("2", "1", "0.5000")
    all_red = next(r for r in rows if r["sector_label"] == "all" and r["element"] == script.ANY_RED)
    assert (all_red["records"], all_red["records_with_element"]) == ("3", "2")


def test_main_writes_mapping_versions_with_ingest_range(tmp_path):
    corpus = write_corpus(tmp_path / "c.json.gz", [LIBRARY_WITH_HIERARCHY, PLAIN_RECORD])

    script.main([str(corpus), "--out-dir", str(tmp_path)])

    rows = read_csv(tmp_path / script.VERSIONS_CSV)
    assert len(rows) == 1
    assert rows[0]["mapping_version"] == "6.18"
    assert rows[0]["records"] == "2"
    assert rows[0]["first_ingest_date"] == "2026-01-07T15:40:43+0100"
    assert rows[0]["last_ingest_date"] == "2026-02-01T09:00:00+0100"


def test_main_limit_reads_only_first_lines(tmp_path):
    corpus = write_corpus(tmp_path / "c.json.gz", [LIBRARY_WITH_HIERARCHY, ARCHIVE_WITH_EVENT_LIST])

    script.main([str(corpus), "--out-dir", str(tmp_path), "--limit", "1"])

    rows = read_csv(tmp_path / script.ELEMENTS_CSV)
    assert {r["sector_label"] for r in rows} == {"Library", "all"}


def test_main_dry_run_writes_nothing(tmp_path):
    corpus = write_corpus(tmp_path / "c.json.gz", [LIBRARY_WITH_HIERARCHY])

    script.main([str(corpus), "--out-dir", str(tmp_path), "--dry-run"])

    assert not (tmp_path / script.ELEMENTS_CSV).exists()
    assert not list(tmp_path.glob("*.tmp"))


def test_main_refuses_overwrite_without_force(tmp_path, capsys):
    corpus = write_corpus(tmp_path / "c.json.gz", [LIBRARY_WITH_HIERARCHY])
    script.main([str(corpus), "--out-dir", str(tmp_path)])

    with pytest.raises(SystemExit) as exc:
        script.main([str(corpus), "--out-dir", str(tmp_path)])

    assert exc.value.code == 1
    assert "--force" in capsys.readouterr().err


def test_main_force_rerun_gives_identical_output(tmp_path):
    corpus = write_corpus(tmp_path / "c.json.gz", [LIBRARY_WITH_HIERARCHY, ARCHIVE_WITH_EVENT_LIST])
    script.main([str(corpus), "--out-dir", str(tmp_path)])
    first = (tmp_path / script.ELEMENTS_CSV).read_text(encoding="utf-8")

    script.main([str(corpus), "--out-dir", str(tmp_path), "--force"])

    assert (tmp_path / script.ELEMENTS_CSV).read_text(encoding="utf-8") == first


def test_main_missing_input_exits_1(tmp_path, capsys):
    with pytest.raises(SystemExit) as exc:
        script.main([str(tmp_path / "nope.json.gz"), "--out-dir", str(tmp_path)])

    assert exc.value.code == 1
    assert "input not found" in capsys.readouterr().err


def test_main_plain_json_input_exits_1(tmp_path, capsys):
    plain = tmp_path / "plain.json"
    plain.write_text(json.dumps(PLAIN_RECORD), encoding="utf-8")

    with pytest.raises(SystemExit) as exc:
        script.main([str(plain), "--out-dir", str(tmp_path)])

    assert exc.value.code == 1
    assert "not gzip-compressed" in capsys.readouterr().err


def test_main_malformed_line_exits_1(tmp_path, capsys):
    corpus = tmp_path / "bad.json.gz"
    with gzip.open(corpus, "wt", encoding="utf-8") as handle:
        handle.write("{not json\n")

    with pytest.raises(SystemExit) as exc:
        script.main([str(corpus), "--out-dir", str(tmp_path)])

    assert exc.value.code == 1
    assert "line 1 is not valid JSON" in capsys.readouterr().err


def test_main_empty_corpus_exits_1(tmp_path, capsys):
    corpus = write_corpus(tmp_path / "empty.json.gz", [])

    with pytest.raises(SystemExit) as exc:
        script.main([str(corpus), "--out-dir", str(tmp_path)])

    assert exc.value.code == 1
    assert "no records" in capsys.readouterr().err


def test_main_unknown_flag_exits_2(tmp_path):
    with pytest.raises(SystemExit) as exc:
        script.main(["x.json.gz", "--out-dir", str(tmp_path), "--bogus"])

    assert exc.value.code == 2


def test_parse_args_without_input_uses_project_corpus(tmp_path):
    args = script.parse_args(["--out-dir", str(tmp_path)])

    assert args.input == script.DEFAULT_INPUT
    assert args.input.name == "items-all-goethe-faust.json.gz"


def test_sector_label_uses_preferred_labels_for_sectors_3_and_5():
    assert script.sector_label("http://ddb.vocnet.org/sparte/sparte003") == "Monument Preservation"
    assert script.sector_label("http://ddb.vocnet.org/sparte/sparte005") == "Multimedia Library"


def test_sector_label_marks_a_literal_domain_value_as_not_a_sector_uri():
    assert script.sector_label("Museum") == "(not a sector URI)"
    assert script.sector_label(script.NO_SECTOR) == script.NO_SECTOR
