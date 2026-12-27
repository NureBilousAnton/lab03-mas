import pytest

from app.nodes import check_lines, locate, render_report, report_issues, strip_fence

LINES = ["fn main() {", "    let x = 1;", "    run(x);", "    run(x);", "}"]


def finding(line, code, severity="minor"):
    return {
        "line": line,
        "code": code,
        "severity": severity,
        "problem": "проблема",
        "suggestion": "порада",
    }


@pytest.mark.parametrize(
    ("line", "code", "expected"),
    [
        (2, "let x = 1;", 2),
        (7, "let x = 1;", 2),
        (4, "run(x);", 4),
        (9, "run(x);", None),
        (2, "let y = 2;", None),
        (1, "", None),
    ],
    ids=[
        "exact",
        "corrected",
        "repeated line",
        "ambiguous",
        "invented code",
        "no code",
    ],
)
def test_locate(line, code, expected):
    assert locate(finding(line, code), LINES) == expected


def test_findings_outside_the_code_are_rejected():
    confirmed, rejected = check_lines(
        [finding(7, "let x = 1;"), finding(99, "drop()")], LINES
    )

    assert [f["line"] for f in confirmed] == [2]
    assert [f["line"] for f in rejected] == [99]


def test_report_issues():
    candidates = [
        {"id": "F1", "severity": "critical"},
        {"id": "F2", "severity": "minor"},
    ]

    assert not report_issues({"kept": ["F1"], "verdict": "REQUEST_CHANGES"}, candidates)
    assert not report_issues({"kept": ["F2"], "verdict": "APPROVE"}, candidates)
    assert report_issues({"kept": ["F1"], "verdict": "APPROVE"}, candidates)
    assert report_issues({"kept": ["F9"], "verdict": "APPROVE"}, candidates)


def test_report_shows_line_and_advice():
    report = render_report([finding(2, "let x = 1;")], "APPROVE", "Підсумок.")

    assert "## 1. Рядок 2 (minor)" in report
    assert "Як виправити: порада" in report


def test_fence_is_removed():
    assert strip_fence("```rust\nfn main() {}\n```") == "fn main() {}"
