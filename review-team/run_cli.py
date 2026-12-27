import argparse
import asyncio
import json
import time
from collections import Counter
from pathlib import Path

from google.adk import Workflow
from google.adk.runners import InMemoryRunner
from google.genai import types

from app.agent import build_model, build_workflow
from app.baseline import build_solo_agent
from app.nodes import check_lines, render_report

APP_NAME = "review_team"


def number_lines(code: str) -> str:
    return "\n".join(f"{n:>3} | {line}" for n, line in enumerate(code.splitlines(), 1))


async def run_once(agent, message: str) -> dict:
    """Runs an agent or a graph in a new session and returns its state, trace and costs."""
    runner = InMemoryRunner(agent=agent, app_name=APP_NAME)
    session = await runner.session_service.create_session(
        app_name=APP_NAME, user_id="cli"
    )
    content = types.Content(role="user", parts=[types.Part(text=message)])

    trace, calls = [], Counter()
    tokens = 0
    started = time.perf_counter()

    async for event in runner.run_async(
        user_id="cli", session_id=session.id, new_message=content
    ):
        text = (
            "".join(p.text or "" for p in (event.content.parts or []))
            if event.content
            else ""
        )

        # Function nodes speak in the name of the graph itself.
        is_model = event.author != "user" and not (
            isinstance(agent, Workflow) and event.author == agent.name
        )
        if is_model and text:
            calls[event.author] += 1
        if event.usage_metadata:
            tokens += event.usage_metadata.total_token_count or 0

        node = event.node_info.path.split("/")[-1] if event.node_info else ""
        trace.append(
            {
                "t": round(time.perf_counter() - started, 2),
                "node": node or event.author,
                "route": event.actions.route,
                "text": text,
            }
        )

    session = await runner.session_service.get_session(
        app_name=APP_NAME, user_id="cli", session_id=session.id
    )
    assert session is not None

    return {
        "state": dict(session.state),
        "trace": trace,
        "llm_calls": dict(calls),
        "tokens": tokens,
        "seconds": round(time.perf_counter() - started, 2),
    }


async def review(mode: str, code: str, model) -> dict:
    """Reviews the code and adds "findings", "report" and "rejected" to the run result."""
    if mode == "team":
        result = await run_once(build_workflow(model), code)
        state = result["state"]
        result["findings"] = state.get("findings", [])
        result["rejected"] = state.get("rejected", [])
        result["report"] = state.get("report") or result["trace"][-1]["text"]
        return result

    result = await run_once(build_solo_agent(model), number_lines(code))
    solo = result["state"]["solo"]
    result["findings"], result["rejected"] = check_lines(
        solo["findings"], code.splitlines()
    )
    result["report"] = render_report(
        result["findings"], solo["verdict"], solo["summary"]
    )

    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Рев'ю коду Rust командою агентів")
    parser.add_argument("file", type=Path)
    parser.add_argument("--mode", choices=["team", "solo"], default="team")
    args = parser.parse_args()

    result = asyncio.run(
        review(args.mode, args.file.read_text(encoding="utf-8"), build_model())
    )

    out = (
        Path("runs")
        / f"{time.strftime('%Y%m%d_%H%M%S')}_{args.mode}_{args.file.stem}.json"
    )
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    print(result["report"])
    for step in result["trace"]:
        print(f"{step['t']:>6.2f} s  {step['node']:<22} {step['route'] or ''}".rstrip())
    print(
        f"\nLLM calls: {sum(result['llm_calls'].values())}, tokens: {result['tokens']}, "
        f"time: {result['seconds']} s\nsaved: {out}"
    )


if __name__ == "__main__":
    main()
