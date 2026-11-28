"""Unit tests for count_dc_relation.py. Run: .venv/bin/python -m pytest scripts/tests -q"""

import csv
import gzip
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import count_dc_relation as script  # noqa: E402

ARCHIVE = "http://ddb.vocnet.org/sparte/sparte001"
LIBRARY = "http://ddb.vocnet.org/sparte/sparte002"


def record(sector, relation, version="6.8"):
    cho = {} if relation is None else {"relation": relation}
    return {"properties": {"mapping-version": version}, "provider-info": {"domains": [sector]},
            "edm": {"RDF": {"ProvidedCHO": cho}}}


MIXED = record(ARCHIVE, [{"resource": "https://doi.org/10.1/x", "$": "A note"},
                         {"resource": None, "$": "Strehlke, Friedrich, 1891: Paralipomena zu Goethes Faust, S. 85"},
                         {"resource": None, "$": "Schäfer: De Holsteensche Faust"}])
TEXT_SINGLE_OBJECT = record(LIBRARY, {"resource": None, "$": "beschrieben in: Brunet"}, version="6.18")
NO_RELATION = record(LIBRARY, None, version="6.18")


def write_corpus(path, records):
    with gzip.open(path, "wt", encoding="utf-8") as stream:
        for item in records:
            stream.write(json.dumps(item, ensure_ascii=False) + "\n")
    return path


def read_rows(path):
    with open(path, encoding="utf-8", newline="") as handle:
        return {row[next(iter(row))]: row for row in csv.DictReader(handle)}


@pytest.mark.parametrize("entry, expected", [
    ({"resource": "https://doi.org/10.1/x", "$": "label"}, "uri"),
    ({"resource": "http://d-nb.info/gnd/1", "$": ""}, "uri"),
    ({"resource": None, "$": "a citation"}, "text"),
    ("a bare string", "text"),
    ({"resource": "ABC123", "$": "x"}, "other"),
    ({"resource": None, "$": "  "}, ""),
    ({}, ""),
    (None, ""),
])
def test_value_kind_classifies_entry(entry, expected):
    assert script.value_kind(entry) == expected


def test_relation_entries_handles_single_object_list_and_missing_key():
    assert len(script.relation_entries(MIXED)) == 3
    assert len(script.relation_entries(TEXT_SINGLE_OBJECT)) == 1
    assert script.relation_entries(NO_RELATION) == []
    assert script.relation_entries({}) == []


def test_main_happy_path_counts_per_sector_and_version(tmp_path):
    corpus = write_corpus(tmp_path / "corpus.json.gz", [MIXED, TEXT_SINGLE_OBJECT, NO_RELATION])

    code = script.main([str(corpus), "--out-dir", str(tmp_path)])

    assert code == 0
    sectors = read_rows(tmp_path / script.SECTOR_CSV)
    assert sectors[ARCHIVE]["records_with_text_and_uri"] == "1"
    assert sectors[ARCHIVE]["text_values"] == "2" and sectors[ARCHIVE]["uri_values"] == "1"
    assert sectors[LIBRARY]["records"] == "2" and sectors[LIBRARY]["records_with_relation"] == "1"
    assert sectors["(all)"]["records_with_text_value"] == "2"
    versions = read_rows(tmp_path / script.VERSION_CSV)
    assert versions["6.18"]["records"] == "2" and versions["6.8"]["records_with_relation"] == "1"


def test_main_empty_corpus_writes_total_row_of_zeros(tmp_path):
    corpus = write_corpus(tmp_path / "empty.json.gz", [])

    script.main([str(corpus), "--out-dir", str(tmp_path)])

    assert read_rows(tmp_path / script.SECTOR_CSV)["(all)"]["records"] == "0"


def test_main_refuses_to_overwrite_without_force(tmp_path, capsys):
    corpus = write_corpus(tmp_path / "corpus.json.gz", [MIXED])
    script.main([str(corpus), "--out-dir", str(tmp_path)])

    with pytest.raises(SystemExit) as exc:
        script.main([str(corpus), "--out-dir", str(tmp_path)])

    assert exc.value.code == 1
    assert "--force" in capsys.readouterr().err


def test_main_force_gives_identical_output_and_leaves_no_tmp(tmp_path):
    corpus = write_corpus(tmp_path / "corpus.json.gz", [MIXED, NO_RELATION])
    script.main([str(corpus), "--out-dir", str(tmp_path)])
    first = (tmp_path / script.SECTOR_CSV).read_text(encoding="utf-8")

    script.main([str(corpus), "--out-dir", str(tmp_path), "--force"])

    assert (tmp_path / script.SECTOR_CSV).read_text(encoding="utf-8") == first
    assert not list(tmp_path.glob("*.tmp"))


def test_main_dry_run_writes_nothing(tmp_path):
    corpus = write_corpus(tmp_path / "corpus.json.gz", [MIXED])

    code = script.main([str(corpus), "--out-dir", str(tmp_path), "--dry-run"])

    assert code == 0
    assert not (tmp_path / script.SECTOR_CSV).exists()


def test_main_missing_input_exits_1_with_hint(tmp_path, capsys):
    with pytest.raises(SystemExit) as exc:
        script.main([str(tmp_path / "none.json.gz"), "--out-dir", str(tmp_path)])

    assert exc.value.code == 1
    assert "input not found" in capsys.readouterr().err


def test_main_malformed_line_exits_1(tmp_path, capsys):
    corpus = tmp_path / "bad.json.gz"
    with gzip.open(corpus, "wt", encoding="utf-8") as stream:
        stream.write("{not json}\n")

    with pytest.raises(SystemExit) as exc:
        script.main([str(corpus), "--out-dir", str(tmp_path)])

    assert exc.value.code == 1
    assert "not valid JSON" in capsys.readouterr().err


def test_main_unknown_flag_exits_2(tmp_path):
    with pytest.raises(SystemExit) as exc:
        script.main(["--out-dir", str(tmp_path), "--bogus"])

    assert exc.value.code == 2
