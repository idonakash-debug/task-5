# Meridian — Business Analysis Crew (Architecture)

> Architecture reference for the system. Kept up to date as the build progresses.
> This is the **project** `CLAUDE.md` and is independent of the global `~/.claude/CLAUDE.md`.

## 1. Purpose

A system of **four AI agents** that collaborate in a **sequential chain** (CrewAI, Python)
to turn a single input — a **company name or a business idea** — into a polished,
analyzed, presentation-ready **executive report**.

The whole crew presents as one fictional consulting firm: **Meridian**.

## 2. System Architecture — four agents, sequential process

Information flows agent → agent through CrewAI `context`. Each agent continues from
where the previous one stopped. The process is **sequential** (`Process.sequential`).

```
   company / idea (runtime input)
            │
            ▼
   ┌─────────────────────┐
   │ 1. Market Researcher │  uses SerperDevTool (live web search)
   └─────────┬───────────┘  → market findings, competitors, sources
             │ context
             ▼
   ┌─────────────────────┐
   │ 2. Analyst           │  → SWOT (strengths/weaknesses/opps/threats)
   └─────────┬───────────┘
             │ context
             ▼
   ┌─────────────────────┐
   │ 3. Strategist        │  → prioritized, actionable recommendations
   └─────────┬───────────┘
             │ context
             ▼
   ┌─────────────────────┐
   │ 4. Executive Writer  │  → polished executive report
   └─────────┬───────────┘
             │
             ▼
        final report (crew.kickoff() result)
```

## 3. Agents

| # | Agent (code object) | Role | Model | Tools |
|---|---------------------|------|-------|-------|
| 1 | `market_researcher` | Market Researcher at Meridian | `gemini/gemini-flash-lite-latest` | `SerperDevTool` |
| 2 | `analyst` | Business Analyst at Meridian | `gemini/gemini-flash-lite-latest` | none |
| 3 | `strategist` | Strategy Director at Meridian | `gemini/gemini-flash-lite-latest` | none |
| 4 | `executive_writer` | Executive Communications Director at Meridian | `gemini/gemini-flash-lite-latest` | none |

Each agent is defined with: `role`, `goal` (with a `{subject}` placeholder),
`backstory` (loaded from `backstory.yaml`), `llm` (from the central registry),
`verbose=True`, and `tools` where needed.

## 4. Tasks & data contracts (Pydantic — no "data salad")

Free-form text **must not** flow between agents. Every task declares `output_pydantic`,
so CrewAI forces each agent to return valid JSON with **defined fields only**. One
Pydantic model per agent.

Every model leads with a dedicated **`chain_of_thought`** field, and every task
description instructs the agent to **fill `chain_of_thought` first**, then the rest.

| Task (code object) | Agent | `context` | Output model | Key fields |
|--------------------|-------|-----------|--------------|-----------|
| `research_task` | `market_researcher` | — | `MarketResearch` | `chain_of_thought`, `findings`, `competitors[]`, `sources[]` |
| `analysis_task` | `analyst` | `research_task` | `SwotAnalysis` | `chain_of_thought`, `strengths`, `weaknesses`, `opportunities`, `threats` |
| `strategy_task` | `strategist` | `analysis_task` | `StrategyPlan` | `chain_of_thought`, `recommendations[]` (prioritized) |
| `report_task` | `executive_writer` | `research_task`, `analysis_task`, `strategy_task` | `ExecutiveReport` | `chain_of_thought`, `title`, `executive_summary`, `sections[]`, `conclusion` |

Nested sub-models add structure: `Competitor{name, note}`, `Source{title, url}`,
`Recommendation{priority, action, rationale}`, `ReportSection{heading, body}`.

Each task defines: `description`, `expected_output`, the responsible `agent`,
`context` (previous tasks), and the Pydantic `output_pydantic` model.

## 5. Models & provider (Google Gemini direct)

- **Provider:** Google Gemini direct (Google AI Studio). A **single** key
  `GOOGLE_API_KEY` accesses all models, read via `os.environ.get` — never hardcoded.
  (Switched off OpenRouter to escape its free-tier `429` rate-limits.)
- **All models are FREE** (university project, zero cost).
- **Routing:** CrewAI → LiteLLM via the `gemini/<model-id>` prefix. The LiteLLM
  path is used deliberately so transient free-tier `429`/`503` errors are retried
  with backoff (`num_retries=5`) instead of crashing the run.
- **Central, swappable config:** all model IDs and `max_tokens` live in **one place**
  (`meridian_crew.py` → `_make_llm` + registry block); swap any model by editing one line.
- **Model (all four agents):** `gemini/gemini-flash-lite-latest` — supports
  function/tool calling (needed by the researcher) and had working free-tier quota.
  (`gemini-2.0-flash` had zero free quota; `gemini-2.5-flash` hit its ~20/day cap
  during testing — see code comment.)
- **`max_tokens`:** 2048 for researcher/analyst/strategist, 4096 for the writer.
- **Free-tier caveat:** Gemini free tier is small (per-model per-minute and
  per-day caps). Heavy re-runs can exhaust a model's daily quota; if so, swap the
  registry to another live free Gemini model.

## 6. Tools

- **`SerperDevTool`** (from `crewai_tools`) — live web search for the Market Researcher.
  Key `SERPER_API_KEY` read from the environment. (Confirmed working — a live run
  pulled current Q3-2024 Tesla figures.)

## 7. Organizational identity — Meridian

All four agents belong to one fictional consulting firm, **Meridian**.

- **Character:** quiet precision and professional confidence. Not arrogant, not loud.
  Speaks in facts, writes with clarity, puts credibility above all.
- **Values:** precision, intellectual honesty, clarity. Dignified and articulate
  without being pompous.

This identity lives in `backstory.yaml`: each agent gets a personal identity within the
firm, sharing the same values — giving the system one consistent voice.

## 8. Execution model

- Single client (one terminal), single manager (one `Crew`).
- `verbose=True` so each agent's thinking/actions are visible at runtime.
- Entry point: `crew.kickoff()`.
- Subject (company name / business idea) is **dynamic runtime input** → re-runnable on
  any subject.

## 9. File structure

```
meridian-crew/
├── CLAUDE.md          # this file — architecture reference
├── PROGRESS.md        # stage-by-stage progress tracker + setup/run instructions
├── backstory.yaml     # deep backstories for all four agents (Meridian identity)
├── meridian_crew.py   # models, tool, Pydantic contracts, agents, tasks, crew, entry point
├── .env.example       # required env vars, no real values
└── requirements.txt   # dependencies
```

### `meridian_crew.py` layout (top → bottom)

1. Provider config + `_make_llm()` factory (Gemini direct, via LiteLLM with retries)
2. Central model registry (swap any model in one line)
3. `search_tool` (SerperDevTool)
4. Pydantic data contracts (`MarketResearch`, `SwotAnalysis`, `StrategyPlan`, `ExecutiveReport` + sub-models)
5. Backstory loader (`backstory.yaml`)
6. The four agents
7. The four tasks
8. The sequential `crew`
9. `require_keys()`, `get_subject()`, `print_report()`, `main()` + `__main__` guard

## 10. Environment variables

| Variable | Purpose |
|----------|---------|
| `OPENROUTER_API_KEY` | Access all models via OpenRouter |
| `SERPER_API_KEY` | Live web search for the Market Researcher |

(Documented with placeholders in `.env.example`; setup instructions in `PROGRESS.md`.)

## 11. Methodology note

Built under **GSD as a discipline layer only** (plan-before-code, structured artifacts,
goal-backward verification). GSD's parallel machinery (`.planning/` tree, auto-roadmap,
autonomous execution) is intentionally not used — this project's own staged spec and
file structure take precedence. Work proceeds in 10 numbered stages with an explicit
approval gate after each (see `PROGRESS.md`).
