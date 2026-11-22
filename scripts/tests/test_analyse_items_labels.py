"""Unit tests for the sector labels in analyse_items.py. Run: .venv/bin/python -m pytest scripts/tests -q

analyse_items.py runs its analysis at import time, so the label table is read from the source with ast.
Expected labels: German skos:prefLabel of each sector concept at ddb.vocnet.org, fetched 2026-11-22.
"""

import ast
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "analyse_items.py"
BASE = "http://ddb.vocnet.org/sparte/"


def sparte_labels() -> dict:
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "SPARTE_LABELS" for t in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError("SPARTE_LABELS not found in analyse_items.py")


@pytest.mark.parametrize("code, label", [
    ("sparte001", "Archiv"),
    ("sparte002", "Bibliothek"),
    ("sparte003", "Denkmalpflege"),
    ("sparte004", "Forschung"),
    ("sparte005", "Mediathek"),
    ("sparte006", "Museum"),
    ("sparte007", "Sonstige"),
])
def test_sparte_labels_match_vocnet_preflabels(code, label):
    assert sparte_labels()[BASE + code] == label


def test_sparte_labels_has_exactly_seven_sectors():
    assert len(sparte_labels()) == 7
