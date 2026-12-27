import os

from dotenv import load_dotenv
from google.adk import Workflow
from google.adk.apps import App
from google.adk.models import Gemini
from google.adk.models.base_llm import BaseLlm
from google.adk.workflow import JoinNode
from google.genai import types

from .agents import build_agents
from .nodes import collect, gate, intake, publish, reject, report_check

load_dotenv()


def build_model() -> Gemini:
    return Gemini(
        model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
        retry_options=types.HttpRetryOptions(attempts=6, initial_delay=5, max_delay=60),
    )


def build_workflow(model: BaseLlm | str) -> Workflow:
    agents = build_agents(model)
    reviews = JoinNode(name="reviews")

    return Workflow(
        name="review_team",
        max_concurrency=3,
        edges=[
            ("START", intake),
            (
                intake,
                {
                    "ok": (agents["style"], agents["bugs"], agents["security"]),
                    "reject": reject,
                },
            ),
            (agents["style"], reviews),
            (agents["bugs"], reviews),
            (agents["security"], reviews),
            (reviews, collect),
            (collect, {"ok": agents["lead"], "clean": publish}),
            (agents["lead"], report_check),
            (report_check, {"ok": agents["critic"], "fix": agents["lead"]}),
            (agents["critic"], gate),
            (gate, {"revise": agents["lead"], "publish": publish}),
        ],
    )


root_agent = build_workflow(build_model())

app = App(root_agent=root_agent, name="app")
