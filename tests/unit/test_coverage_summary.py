from scripts.summarize_coverage import summarize_coverage


def test_coverage_summary_separates_core_demo_and_total_rates(tmp_path) -> None:
    report = tmp_path / "coverage.xml"
    report.write_text(
        """<coverage>
          <packages><package><classes>
            <class filename="detector.py">
              <lines>
                <line number="1" hits="1" branch="true" condition-coverage="50% (1/2)" />
                <line number="2" hits="0" branch="true" condition-coverage="50% (1/2)" />
              </lines>
            </class>
            <class filename="demo-services/app.py">
              <lines>
                <line number="1" hits="1" branch="true" condition-coverage="100% (2/2)" />
                <line number="2" hits="0" />
              </lines>
            </class>
          </classes></package></packages>
        </coverage>""",
        encoding="utf-8",
    )

    result = summarize_coverage(report)

    assert result["core"].statements_covered == 1
    assert result["core"].statements_valid == 2
    assert result["core"].branches_covered == 2
    assert result["core"].branches_valid == 4
    assert result["demo"].statements_covered == 1
    assert result["demo"].statements_valid == 2
    assert result["demo"].branches_covered == 2
    assert result["demo"].branches_valid == 2
    assert result["all"].statements_covered == 2
    assert result["all"].branches_valid == 6
