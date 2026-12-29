import csv
import json

import pytest

from extension import typed_tables as tables


def test_typed_page_covers_the_schedule_in_order():
    page = tables.render()
    assert tables.PAGE.read_bytes() == page.encode()
    cases = json.loads(tables.SUITE.read_bytes())["cases"]
    links = [line.split("](../../../docs/ci-tests/")[1].split(")")[0].split("#")[1]
             for line in page.splitlines() if line.startswith("| [")]
    expected = [m.replace("_", "-") for case in cases for m in case["methods"]]
    assert links == expected
    assert len(cases) == 7 and len(links) == 65
    assert page.count("[Oracle CRT]") == 5
    ordinal = page.split("## Continuous and ordinal endpoints\n")[1].split("\n## ")[0]
    ffci = next(line for line in ordinal.splitlines() if line.startswith("| [FFCI]"))
    assert "11/160" in ffci and "10/160" in ffci and ffci.count("79/80") == 2
    rare = page.split("### Rare categories in Z\n")[1].split("\n## ")[0]
    mixcit = next(line for line in rare.splitlines() if line.startswith("| [MixCIT"))
    assert "15/114" in mixcit and "26/58" in mixcit
    assert "172/240" in mixcit and "62/100" in mixcit and mixcit.count("—") == 2


def test_reject_incomplete_or_inconsistent_metrics():
    plan = json.loads(tables.SUITE.read_bytes())
    with tables.METRICS.open(newline="") as source:
        rows = [r for r in csv.DictReader(source) if float(r["alpha"]) == .05]
    for bad in (rows[1:], rows + rows[:1], [dict(rows[0], rejected="999"), *rows[1:]],
                [dict(rows[0], reference_completed="99"), *rows[1:]],
                [dict(rows[0], method="unscheduled"), *rows[1:]]):
        with pytest.raises(ValueError):
            tables.render_cases(plan, bad)


def test_check_does_not_overwrite_existing_files(tmp_path):
    target = tmp_path / "summary.md"
    tables.main([str(target)])
    assert target.read_bytes() == tables.PAGE.read_bytes()
    with pytest.raises(FileExistsError):
        tables.main([str(target)])
    tables.main(["--check"])
