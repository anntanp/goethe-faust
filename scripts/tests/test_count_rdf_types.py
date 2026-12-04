"""Unit tests for count_rdf_types.py. Run: .venv/bin/python -m pytest scripts/tests -q"""

import csv
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import count_rdf_types as script  # noqa: E402

TYPE = "<http://www.w3.org/1999/02/22-rdf-syntax-ns#type>"
CHO = "http://www.europeana.eu/schemas/edm/ProvidedCHO"
AGENT = "http://www.europeana.eu/schemas/edm/Agent"
NT = "\n".join(
    [
        f"<http://ex.org/a> {TYPE} <{CHO}> .",
        f"<http://ex.org/b> {TYPE} <{CHO}> .",
        f"<urn:edm:Agent:1> {TYPE} <{AGENT}> .",
        f"<urn:edm:Agent:1> {TYPE} <{CHO}> .",
        '<http://ex.org/a> <http://purl.org/dc/elements/1.1/title> "Faust" .',
        "",
    ]
)


@pytest.mark.parametrize(
    "line, expected",
    [
        (f"<http://ex.org/a> {TYPE} <{CHO}> .\n", CHO),
        (f"<http://ex.org/a> {TYPE} <{CHO}>.\n", CHO),
        ('<http://ex.org/a> <http://purl.org/dc/elements/1.1/title> "x" .\n', None),
        ("\n", None),
        ("# comment\n", None),
    ],
)
def test_type_object_returns_class_only_for_rdf_type_lines(line, expected):
    assert script.type_object(line) == expected


def test_count_types_counts_each_type_triple():
    counts = script.count_types(NT.splitlines(keepends=True))

    assert counts == {CHO: 3, AGENT: 1}


def test_count_types_stops_at_limit():
    counts = script.count_types(NT.splitlines(keepends=True), limit=2)

    assert counts == {CHO: 2}


def test_rows_sorted_by_instances_then_iri():
    rows = script.rows_of(script.count_types(NT.splitlines(keepends=True)))

    assert rows == [[CHO, 3], [AGENT, 1]]


def test_main_writes_csv(tmp_path):
    source = tmp_path / "in.nt"
    source.write_text(NT, encoding="utf-8")
    out = tmp_path / "types.csv"

    assert script.main([str(source), "--out", str(out)]) == 0

    with open(out, encoding="utf-8") as handle:
        assert list(csv.reader(handle)) == [["class_iri", "instances"], [CHO, "3"], [AGENT, "1"]]


def test_main_dry_run_writes_nothing(tmp_path):
    source = tmp_path / "in.nt"
    source.write_text(NT, encoding="utf-8")
    out = tmp_path / "types.csv"

    assert script.main([str(source), "--out", str(out), "--dry-run"]) == 0
    assert not out.exists()


def test_main_refuses_existing_output_without_force(tmp_path, capsys):
    source = tmp_path / "in.nt"
    source.write_text(NT, encoding="utf-8")
    out = tmp_path / "types.csv"
    out.write_text("keep me", encoding="utf-8")

    with pytest.raises(SystemExit) as exc:
        script.main([str(source), "--out", str(out)])

    assert exc.value.code == 1
    assert "--force" in capsys.readouterr().err
    assert out.read_text(encoding="utf-8") == "keep me"


def test_main_force_overwrites(tmp_path):
    source = tmp_path / "in.nt"
    source.write_text(NT, encoding="utf-8")
    out = tmp_path / "types.csv"
    out.write_text("old", encoding="utf-8")

    assert script.main([str(source), "--out", str(out), "--force"]) == 0
    assert out.read_text(encoding="utf-8").startswith("class_iri,instances")


def test_main_missing_input_exits_1(tmp_path, capsys):
    with pytest.raises(SystemExit) as exc:
        script.main([str(tmp_path / "missing.nt"), "--out", str(tmp_path / "x.csv")])

    assert exc.value.code == 1
    assert "not found" in capsys.readouterr().err


def test_main_bad_limit_exits_2(tmp_path):
    source = tmp_path / "in.nt"
    source.write_text(NT, encoding="utf-8")

    with pytest.raises(SystemExit) as exc:
        script.main([str(source), "--out", str(tmp_path / "x.csv"), "--limit", "0"])

    assert exc.value.code == 2


def test_main_unknown_flag_exits_2(tmp_path):
    with pytest.raises(SystemExit) as exc:
        script.main(["--out", str(tmp_path / "x.csv"), "--bogus"])

    assert exc.value.code == 2
