"""Print statement and branch coverage separately from a coverage.py XML report."""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

from defusedxml import ElementTree as ET  # type: ignore[import-untyped]

CORE_FILES = {
    "__init__.py",
    "catalogue.py",
    "contracts.py",
    "detector.py",
    "diagnosis.py",
    "remediation.py",
    "state_machine.py",
    "target_api.py",
}


@dataclass(frozen=True)
class CoverageTotals:
    statements_covered: int = 0
    statements_valid: int = 0
    branches_covered: int = 0
    branches_valid: int = 0

    def __add__(self, other: CoverageTotals) -> CoverageTotals:
        return CoverageTotals(
            self.statements_covered + other.statements_covered,
            self.statements_valid + other.statements_valid,
            self.branches_covered + other.branches_covered,
            self.branches_valid + other.branches_valid,
        )

    def format(self, label: str) -> str:
        statement_rate = self.statements_covered / self.statements_valid * 100
        branch_rate = (
            self.branches_covered / self.branches_valid * 100 if self.branches_valid else 0
        )
        return (
            f"{label}: statements {self.statements_covered}/{self.statements_valid} "
            f"({statement_rate:.2f}%); branches {self.branches_covered}/{self.branches_valid} "
            f"({branch_rate:.2f}%)"
        )


def summarize_coverage(xml_path: Path) -> dict[str, CoverageTotals]:
    root = ET.parse(xml_path).getroot()
    totals = {"core": CoverageTotals(), "demo": CoverageTotals(), "all": CoverageTotals()}
    for class_node in root.iter("class"):
        filename = class_node.get("filename", "").replace("\\", "/")
        lines = list(class_node.iter("line"))
        statement = CoverageTotals(
            statements_covered=sum(int(line.get("hits", "0")) > 0 for line in lines),
            statements_valid=len(lines),
        )
        branch_covered = 0
        branch_valid = 0
        for line in lines:
            condition = line.get("condition-coverage")
            if line.get("branch") != "true" or condition is None:
                continue
            counts = condition.partition("(")[2].partition(")")[0].split("/")
            if len(counts) == 2:
                branch_covered += int(counts[0])
                branch_valid += int(counts[1])
        entry = CoverageTotals(
            statement.statements_covered,
            statement.statements_valid,
            branch_covered,
            branch_valid,
        )
        totals["all"] += entry
        if filename in CORE_FILES:
            totals["core"] += entry
        elif filename.startswith("demo-services/"):
            totals["demo"] += entry
    return totals


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("coverage_xml", type=Path)
    args = parser.parse_args()
    try:
        totals = summarize_coverage(args.coverage_xml)
    except (ET.ParseError, OSError, ValueError) as error:
        parser.error(str(error))
    for label, summary in totals.items():
        print(summary.format(label))
    return 0


if __name__ == "__main__":
    sys.exit(main())
