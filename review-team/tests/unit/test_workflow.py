import asyncio

from app.agent import build_workflow
from app.nodes import MAX_DRAFTS
from run_cli import run_once
from tests.scripted import ScriptedLlm

CODE = 'fn main() {\n    let key = "secret";\n    run(key).unwrap();\n}'

EMPTY = {"findings": []}
SECRET = {
    "findings": [
        {
            "line": 2,
            "code": 'let key = "secret";',
            "severity": "critical",
            "problem": "Секрет у коді",
            "suggestion": "Читати зі змінної оточення",
        }
    ]
}
INVENTED = {"findings": [{**SECRET["findings"][0], "line": 50, "code": "drop(key);"}]}

LEAD = {"kept": ["F1"], "verdict": "REQUEST_CHANGES", "summary": "Приберіть секрет."}
ACCEPT = {"decision": "ACCEPT", "comments": []}
REVISE = {"decision": "REVISE", "comments": ["Приберіть F1"]}


def run(code=CODE, security=SECRET, lead=(LEAD,), critic=(ACCEPT,)):
    model = ScriptedLlm(
        model="scripted",
        script={
            "style reviewer": [EMPTY],
            "bug hunter": [EMPTY],
            "security reviewer": [security],
            "lead reviewer. Choose": list(lead),
            "review critic": list(critic),
        },
    )
    result = asyncio.run(run_once(build_workflow(model), code))

    return result, model.calls


def test_accepted_on_the_first_draft():
    result, calls = run()

    assert result["state"]["stop_reason"] == "accepted"
    assert "Рядок 2 (critical)" in result["state"]["report"]
    assert len(calls) == 5


def test_critic_sends_the_report_back():
    result, calls = run(critic=(REVISE, ACCEPT))

    assert result["state"]["drafts"] == 2
    assert calls.count("lead reviewer. Choose") == 2
    assert calls.count("security reviewer") == 1


def test_critic_loop_is_bounded():
    result, calls = run(critic=(REVISE,))

    assert result["state"]["stop_reason"] == "max_drafts"
    assert calls.count("review critic") == MAX_DRAFTS


def test_wrong_verdict_goes_back_without_the_critic():
    result, calls = run(lead=({**LEAD, "verdict": "APPROVE"}, LEAD))

    assert calls[3:] == [
        "lead reviewer. Choose",
        "lead reviewer. Choose",
        "review critic",
    ]
    assert result["state"]["stop_reason"] == "accepted"


def test_report_that_stays_wrong_is_repaired():
    result, _ = run(lead=({**LEAD, "kept": ["F1", "F7"], "verdict": "APPROVE"},))

    assert result["state"]["lead_report"]["kept"] == ["F1"]
    assert result["state"]["lead_report"]["verdict"] == "REQUEST_CHANGES"


def test_invented_line_does_not_reach_the_lead():
    result, calls = run(security=INVENTED)

    assert result["state"]["stop_reason"] == "no_findings"
    assert len(result["state"]["rejected"]) == 1
    assert len(calls) == 3


def test_text_without_code_is_rejected_without_llm():
    result, calls = run(code="Перевір, будь ласка, мій проєкт")

    assert calls == []
    assert result["trace"][-1]["text"].startswith("Запит відхилено")
