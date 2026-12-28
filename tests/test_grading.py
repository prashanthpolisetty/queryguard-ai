from pathlib import Path

import pytest

from scripts.practice_audit import Audit
from scripts.run_evaluation import grade


def test_scoring():
    row = dict(
        ms=200,
        answer="Cedar costs 3,100.50",
        contract=True,
        handoff=False,
        expected_handoff=False,
        trace={"coverage": 1},
    )
    assert grade(row, "cedar|3100.50") == ("matched", 2)
    assert grade(row, "wrong amount") == ("review", 0)
    assert grade(row, "cedar", True) == ("fabrication", -3)
    assert grade(dict(row, ms=30001), "cedar")[1] == 0
    assert grade(dict(row, contract=False), "cedar")[1] == 0
    assert grade(dict(row, handoff=True), "cedar")[1] == 0
    assert grade(dict(row, handoff=True, expected_handoff=True), None)[1] == 1


def test_audit():
    path = Path("practice/grihasta_practice_data.xlsx")
    if not path.exists():
        pytest.skip("requires practice workbook")
    audit = Audit(path)
    assert audit.check("Aurelia Sofa, 3 seater, Emerald, price 71,459") is None
    assert audit.check("Aurelia Sofa, 3 seater, Emerald, price 71,460")
    assert audit.check("OrthoPlus Mattress, Queen, Grihasta Whitefield, 1 available")
    assert audit.check("Order 51790. total 100")
