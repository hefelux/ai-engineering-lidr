"""The tables in evals/retrieval/REPORT.md must match evals/retrieval/results.json.

If the evaluation script runs again and the numbers change, this test fails
until the report (and its conclusions) are updated with the new numbers.
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORT = (ROOT / "evals" / "retrieval" / "REPORT.md").read_text()
RESULTS = json.loads((ROOT / "evals" / "retrieval" / "results.json").read_text())


def spanish_decimal(value, decimals):
    # the report is written in Spanish: 0.84 -> "0,84"
    return f"{value:.{decimals}f}".replace(".", ",")


def report_row(first_cell):
    for line in REPORT.splitlines():
        if line.startswith(f"| {first_cell} |"):
            return [cell.strip() for cell in line.strip("|").split("|")]
    raise AssertionError(f"row {first_cell} not found in REPORT.md")


def report_rows(first_cell):
    return [
        [cell.strip() for cell in line.strip("|").split("|")]
        for line in REPORT.splitlines()
        if line.startswith(f"| {first_cell} |")
    ]


def test_summary_table_matches_results():
    for row in RESULTS["summary"]:
        # the first row for each configuration is the summary table
        cells = report_rows(row["configuration"])[0]
        assert cells[3] == spanish_decimal(row["precision_at_5"], 2)
        assert cells[4] == f"{row['median_latency_ms']:.0f}"
        assert cells[5] == f"{row['max_latency_ms']:.0f}"


def test_precision_by_query_table_matches_results():
    for row in RESULTS["summary"]:
        # the second row for each configuration is the by-query table
        cells = report_rows(row["configuration"])[1]
        expected = [spanish_decimal(p, 1) for p in row["precision_by_query"]]
        assert cells[1:] == expected


def test_hits_out_of_25_in_conclusions_match_results():
    best = max(RESULTS["summary"], key=lambda row: row["precision_at_5"])
    hits = round(best["precision_at_5"] * 25)
    assert f"{hits} de 25" in REPORT
