"""
Meridian — Business Analysis Crew (CrewAI).

Four agents work in a sequential chain to turn a company name or business idea
into a polished executive report:

    Market Researcher -> Analyst -> Strategist -> Executive Writer

This file is built up across the project's numbered stages. Currently implemented:
    - Stage 3: central model registry (OpenRouter, all FREE) + Serper search tool.

Later stages add: Pydantic output contracts, the four agents, the four tasks,
the sequential crew, and the dynamic-input run entry point.

Keys are read from the environment only — never hardcoded:
    GOOGLE_API_KEY  -> all models (single key, Google Gemini direct / AI Studio)
    SERPER_API_KEY  -> web search for the Market Researcher
"""

import os
import sys
from pathlib import Path
from typing import List

import yaml
from crewai import LLM, Agent, Crew, Process, Task
from crewai_tools import SerperDevTool
from pydantic import BaseModel, Field

try:
    # Optional convenience: load a local .env if python-dotenv is installed.
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # pragma: no cover - dotenv is optional
    pass

# Windows terminals often default to a legacy codepage (e.g. cp1255) that cannot
# encode em-dashes/emoji found in model output and CrewAI's logs. Force UTF-8 so
# printing never crashes with UnicodeEncodeError.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):  # pragma: no cover
        pass


# --------------------------------------------------------------------------- #
# Provider configuration  --  Google Gemini direct (Google AI Studio).
# --------------------------------------------------------------------------- #
# One provider, one key. CrewAI -> LiteLLM routes to Gemini's native API via the
# "gemini/<model-id>" prefix. The key is read from GOOGLE_API_KEY (env only).
# We chose Gemini direct over OpenRouter to escape OpenRouter free-tier 429s.
GOOGLE_API_KEY = os.environ.get("GOOGLE_API_KEY")

# LiteLLM's gemini provider also looks for GEMINI_API_KEY in the environment;
# mirror our single key there so either lookup path works.
if GOOGLE_API_KEY and not os.environ.get("GEMINI_API_KEY"):
    os.environ["GEMINI_API_KEY"] = GOOGLE_API_KEY


def _make_llm(model_id: str, max_tokens: int, temperature: float = 0.3) -> LLM:
    """Build a CrewAI LLM pointed at Gemini direct.

    The API key is read from the environment, never hardcoded. `max_tokens` is
    kept modest to bound output (free tier) and keep latency low.
    """
    return LLM(
        model=f"gemini/{model_id}",
        api_key=GOOGLE_API_KEY,
        max_tokens=max_tokens,
        temperature=temperature,
        # Route via LiteLLM (not the native client) so transient free-tier
        # errors (429 rate-limit, 503 overload) are retried with backoff instead
        # of crashing the whole run.
        is_litellm=True,
        num_retries=5,
    )


# --------------------------------------------------------------------------- #
# Central model registry  --  SWAP A MODEL BY EDITING ONE LINE HERE.
# --------------------------------------------------------------------------- #
# All four agents run on Google Gemini direct, free tier (Google AI Studio).
# Verified with a live end-to-end run on 2026-06-18.
#
# Model note: this project's free tier is small (per-model per-minute AND per-day
# caps). gemini-2.0-flash had ZERO free quota and gemini-2.5-flash exhausted its
# ~20/day cap during testing, so all four agents use gemini-flash-lite-latest,
# which had quota and ran cleanly. It supports function/tool calling (needed by
# the researcher). Swap any model on one line below; transient 429/503s are
# retried automatically via the LiteLLM path in _make_llm.

# Market Researcher — the ONLY tool-using agent (SerperDevTool web search).
RESEARCHER_LLM = _make_llm("gemini-flash-lite-latest", max_tokens=2048)

# Text-only agents. The Executive Writer gets a larger token budget for a full,
# polished report.
ANALYST_LLM = _make_llm("gemini-flash-lite-latest", max_tokens=2048)
STRATEGIST_LLM = _make_llm("gemini-flash-lite-latest", max_tokens=2048)
WRITER_LLM = _make_llm("gemini-flash-lite-latest", max_tokens=4096)

# Convenience map (role -> LLM) for wiring agents in later stages.
MODELS = {
    "researcher": RESEARCHER_LLM,
    "analyst": ANALYST_LLM,
    "strategist": STRATEGIST_LLM,
    "writer": WRITER_LLM,
}


# --------------------------------------------------------------------------- #
# Tools
# --------------------------------------------------------------------------- #
# SerperDevTool reads SERPER_API_KEY from the environment. Only the Market
# Researcher is given this tool.
search_tool = SerperDevTool()


# --------------------------------------------------------------------------- #
# Data contracts (Pydantic)  --  structured JSON between agents, no "data salad".
# --------------------------------------------------------------------------- #
# Each task declares one of these via `output_pydantic`, forcing the agent to
# return valid JSON with these fields only. Every model leads with a
# `chain_of_thought` field: the task description instructs the agent to fill its
# reasoning there FIRST, then the rest of the fields.

class Competitor(BaseModel):
    """A single competitor identified during research."""

    name: str = Field(..., description="Competitor name.")
    note: str = Field(..., description="Brief positioning — what they do / why they matter.")


class Source(BaseModel):
    """A citation backing a finding."""

    title: str = Field(..., description="Source title or publisher.")
    url: str = Field(..., description="Source URL.")


class MarketResearch(BaseModel):
    """Output of the Market Researcher."""

    chain_of_thought: str = Field(
        ...,
        description="Your reasoning FIRST: how you searched, what you trust, and why.",
    )
    findings: List[str] = Field(
        ..., description="Key, evidence-backed market findings about the subject."
    )
    competitors: List[Competitor] = Field(
        ..., description="Notable competitors and their positioning."
    )
    sources: List[Source] = Field(
        ..., description="Sources backing the findings (title + URL)."
    )


class SwotAnalysis(BaseModel):
    """Output of the Analyst — a disciplined SWOT."""

    chain_of_thought: str = Field(
        ...,
        description="Your reasoning FIRST: how the research maps onto each quadrant.",
    )
    strengths: List[str] = Field(..., description="Internal strengths, evidence-grounded.")
    weaknesses: List[str] = Field(..., description="Internal weaknesses, named plainly.")
    opportunities: List[str] = Field(..., description="External opportunities.")
    threats: List[str] = Field(..., description="External threats.")


class Recommendation(BaseModel):
    """A single prioritized, actionable strategic recommendation."""

    priority: int = Field(..., description="Priority rank (1 = highest).")
    action: str = Field(..., description="The concrete, specific move to take.")
    rationale: str = Field(
        ..., description="Why this matters, drawn from the analysis, and its risk."
    )


class StrategyPlan(BaseModel):
    """Output of the Strategist."""

    chain_of_thought: str = Field(
        ...,
        description="Your reasoning FIRST: how you prioritized and sequenced the moves.",
    )
    recommendations: List[Recommendation] = Field(
        ..., description="Prioritized, actionable recommendations (highest priority first)."
    )


class ReportSection(BaseModel):
    """A titled section of the executive report."""

    heading: str = Field(..., description="Section heading.")
    body: str = Field(..., description="Polished section prose.")


class ExecutiveReport(BaseModel):
    """Output of the Executive Writer — the final, presentation-ready report."""

    chain_of_thought: str = Field(
        ...,
        description="Your reasoning FIRST: how you structured the report for an executive.",
    )
    title: str = Field(..., description="Report title.")
    executive_summary: str = Field(
        ..., description="A tight summary an executive can read in under a minute."
    )
    sections: List[ReportSection] = Field(
        ..., description="The body of the report, as ordered sections."
    )
    conclusion: str = Field(..., description="Closing synthesis and bottom line.")


# --------------------------------------------------------------------------- #
# Backstories (loaded from backstory.yaml — kept out of code on purpose)
# --------------------------------------------------------------------------- #
BACKSTORY_PATH = Path(__file__).parent / "backstory.yaml"


def _load_backstories() -> dict:
    """Load the per-agent backstories from backstory.yaml."""
    with open(BACKSTORY_PATH, "r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    return data["agents"]


_BACKSTORIES = _load_backstories()


def _backstory(key: str) -> str:
    return _BACKSTORIES[key]["backstory"]


# --------------------------------------------------------------------------- #
# Agents  --  one Meridian consulting firm, four specialists.
# --------------------------------------------------------------------------- #
# `{subject}` placeholders are interpolated at kickoff() from inputs (Stage 8).

market_researcher = Agent(
    role="Market Researcher at Meridian",
    goal=(
        "Gather current, evidence-backed market information about {subject}: real "
        "competitors, market conditions, recent developments, and credible sources."
    ),
    backstory=_backstory("market_researcher"),
    llm=MODELS["researcher"],
    tools=[search_tool],
    verbose=True,
)

analyst = Agent(
    role="Business Analyst at Meridian",
    goal=(
        "Distill the research on {subject} into a disciplined, intellectually honest "
        "SWOT analysis grounded entirely in the evidence."
    ),
    backstory=_backstory("analyst"),
    llm=MODELS["analyst"],
    verbose=True,
)

strategist = Agent(
    role="Strategy Director at Meridian",
    goal=(
        "Turn the analysis of {subject} into prioritized, concrete, actionable strategic "
        "recommendations ordered by what will move the needle most."
    ),
    backstory=_backstory("strategist"),
    llm=MODELS["strategist"],
    verbose=True,
)

executive_writer = Agent(
    role="Executive Communications Director at Meridian",
    goal=(
        "Package the research, analysis, and strategy on {subject} into a polished, "
        "presentation-ready executive report in Meridian's clear, dignified voice."
    ),
    backstory=_backstory("executive_writer"),
    llm=MODELS["writer"],
    verbose=True,
)


# --------------------------------------------------------------------------- #
# Tasks  --  sequential chain; each builds on the previous via `context`.
# --------------------------------------------------------------------------- #
# Every description tells the agent to fill `chain_of_thought` FIRST, then the
# rest of the fields. Each task binds a Pydantic contract via `output_pydantic`.

research_task = Task(
    description=(
        "Research {subject}. Use the search tool to gather CURRENT information: market "
        "context, real competitors, recent developments, and credible signals.\n\n"
        "Fill 'chain_of_thought' FIRST — explain how you searched and what you trust — "
        "then fill 'findings', 'competitors', and 'sources'. Every finding must be backed "
        "by a source. Do not assert what you cannot source."
    ),
    expected_output=(
        "A MarketResearch object: chain_of_thought, findings, competitors (name + note), "
        "and sources (title + url)."
    ),
    agent=market_researcher,
    output_pydantic=MarketResearch,
)

analysis_task = Task(
    description=(
        "Using the market research, build a SWOT analysis of {subject}.\n\n"
        "Fill 'chain_of_thought' FIRST — how the evidence maps onto each quadrant — then "
        "fill 'strengths', 'weaknesses', 'opportunities', and 'threats'. Be intellectually "
        "honest: right-size fragile strengths and overstated threats. Ground every point in "
        "the research."
    ),
    expected_output=(
        "A SwotAnalysis object: chain_of_thought first, then the four quadrants."
    ),
    agent=analyst,
    context=[research_task],
    output_pydantic=SwotAnalysis,
)

strategy_task = Task(
    description=(
        "Using the SWOT analysis, build prioritized strategic recommendations for "
        "{subject}.\n\n"
        "Fill 'chain_of_thought' FIRST — how you prioritized and sequenced the moves — then "
        "fill 'recommendations'. Each recommendation must be concrete and actionable, carry "
        "a priority rank (1 = highest), and a rationale drawn from the analysis (including "
        "its risk). Order them highest priority first."
    ),
    expected_output=(
        "A StrategyPlan object: chain_of_thought first, then prioritized recommendations."
    ),
    agent=strategist,
    context=[analysis_task],
    output_pydantic=StrategyPlan,
)

report_task = Task(
    description=(
        "Package the research, SWOT analysis, and strategy into a polished, "
        "presentation-ready executive report on {subject}.\n\n"
        "Fill 'chain_of_thought' FIRST — how you structured the report for an executive — "
        "then fill 'title', 'executive_summary', 'sections', and 'conclusion'. Write with "
        "Meridian's clarity and restraint. Be faithful to the substance: sharpen and "
        "organize, never embellish or invent."
    ),
    expected_output=(
        "An ExecutiveReport object: chain_of_thought first, then title, executive_summary, "
        "ordered sections, and conclusion."
    ),
    agent=executive_writer,
    context=[research_task, analysis_task, strategy_task],
    output_pydantic=ExecutiveReport,
)


# --------------------------------------------------------------------------- #
# Crew  --  one manager, one sequential process, verbose so the run is visible.
# --------------------------------------------------------------------------- #
# Sequential: research -> analysis -> strategy -> report. Each task's `context`
# (set above) feeds the next agent's work.

crew = Crew(
    agents=[market_researcher, analyst, strategist, executive_writer],
    tasks=[research_task, analysis_task, strategy_task, report_task],
    process=Process.sequential,
    verbose=True,
)


def require_keys() -> None:
    """Fail fast with a clear message if required keys are missing.

    Called by the run entry point (added in a later stage). No silent failures.
    """
    missing = [
        name
        for name in ("GOOGLE_API_KEY", "SERPER_API_KEY")
        if not os.environ.get(name)
    ]
    if missing:
        raise EnvironmentError(
            "Missing required environment variable(s): "
            + ", ".join(missing)
            + ". See .env.example and PROGRESS.md for setup instructions."
        )


# --------------------------------------------------------------------------- #
# Run entry point  --  dynamic subject, single kickoff, presentation-ready output.
# --------------------------------------------------------------------------- #
def get_subject() -> str:
    """Get the company name / business idea: CLI argument, else interactive prompt."""
    if len(sys.argv) > 1:
        return " ".join(sys.argv[1:]).strip()
    return input("Enter a company name or business idea: ").strip()


def print_report(report: ExecutiveReport, subject: str) -> None:
    """Render the final ExecutiveReport as clean, presentation-ready text."""
    line = "=" * 78
    print("\n" + line)
    print(f"MERIDIAN  |  EXECUTIVE REPORT: {subject}")
    print(line)
    print(f"\n{report.title}\n")
    print("EXECUTIVE SUMMARY")
    print("-" * 78)
    print(report.executive_summary)
    for section in report.sections:
        print(f"\n{section.heading.upper()}")
        print("-" * 78)
        print(section.body)
    print("\nCONCLUSION")
    print("-" * 78)
    print(report.conclusion)
    print("\n" + line)


def main() -> None:
    require_keys()

    subject = get_subject()
    if not subject:
        raise SystemExit(
            "No subject provided. Pass it as an argument, e.g.\n"
            '    python meridian_crew.py "Tesla"\n'
            "or enter it at the prompt."
        )

    # Single client, single manager: one kickoff. {subject} is interpolated into
    # every agent goal and task description.
    result = crew.kickoff(inputs={"subject": subject})

    # The final task's output is the ExecutiveReport (Pydantic-validated).
    report = result.pydantic
    if report is None:
        # Fall back to raw output if structured parsing somehow failed.
        print(result.raw)
        return
    print_report(report, subject)


if __name__ == "__main__":
    main()
