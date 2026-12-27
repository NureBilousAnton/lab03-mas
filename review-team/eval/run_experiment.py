"""Reviews every sample with the team and with one agent.

Writes results.json and shuffled reports without the system name to blind/.
"""

import asyncio
import json
import random
from pathlib import Path

from app.agent import build_model
from run_cli import review

HERE = Path(__file__).parent
SYSTEMS = ("team", "solo")


def found_defects(findings: list[dict], defects: list[dict]) -> list[str]:
    lines = {finding["line"] for finding in findings}

    return [defect["id"] for defect in defects if lines & set(defect["lines"])]


async def main() -> None:
    samples = json.loads((HERE / "defects.json").read_text(encoding="utf-8"))
    rows = []

    for sample, defects in samples.items():
        code = (HERE / "samples" / f"{sample}.rs").read_text(encoding="utf-8")

        for system in SYSTEMS:
            result = await review(system, code, build_model())
            row = {
                "sample": sample,
                "system": system,
                "defects": len(defects),
                "found": found_defects(result["findings"], defects),
                "findings": result["findings"],
                "rejected": len(result["rejected"]),
                "drafts": result["state"].get("drafts", 1),
                "stop_reason": result["state"].get("stop_reason"),
                "llm_calls": sum(result["llm_calls"].values()),
                "tokens": result["tokens"],
                "seconds": result["seconds"],
                "report": result["report"],
            }
            rows.append(row)
            print({k: v for k, v in row.items() if k not in ("findings", "report")})

            # The free tier counts requests per minute.
            await asyncio.sleep(5)

    path = HERE / "results.json"
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")

    order = list(range(len(rows)))
    random.Random(3).shuffle(order)
    blind = HERE / "blind"
    blind.mkdir(exist_ok=True)
    for n, i in enumerate(order, 1):
        text = f"Файл: {rows[i]['sample']}.rs\n\n{rows[i]['report']}"
        (blind / f"{n:02}.md").write_text(text, encoding="utf-8")
    (blind / "key.json").write_text(
        json.dumps(
            {f"{n:02}": rows[i]["system"] for n, i in enumerate(order, 1)}, indent=2
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    asyncio.run(main())
