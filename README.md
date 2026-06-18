# Meridian — Business Analysis Crew

Four AI agents acting as one fictional strategy consulting firm (**Meridian**) that
turn a **company name or business idea** into a polished, presentation-ready
**executive report**. Built with [CrewAI](https://github.com/crewAIInc/crewAI).

```
company / idea  ->  Market Researcher  ->  Analyst  ->  Strategist  ->  Executive Writer  ->  report
                    (live web search)      (SWOT)       (strategy)      (final write-up)
```

The four agents run as a **sequential** crew. Each step's output is passed to the next
through structured JSON (Pydantic) — no free-form text "data salad" between agents.

## Highlights

- **Sequential 4-agent chain** with shared organizational identity (Meridian).
- **Structured I/O:** every task returns a validated Pydantic model; each model leads
  with a `chain_of_thought` field the agent must fill *first*.
- **Live web search** for the researcher via `SerperDevTool`.
- **All models free**, served through **Google Gemini direct** (Google AI Studio)
  with a single `GOOGLE_API_KEY`. All four agents use `gemini-flash-lite-latest`
  (tool-capable, free-tier quota). Routed via LiteLLM with automatic `429`/`503`
  retry+backoff.
- **One central registry** in `meridian_crew.py` — swap any model in a single line.
- **Dynamic input** (CLI arg or prompt) so it's re-runnable on any subject.
- `verbose=True` — watch each agent think and search.

> Verified with a live end-to-end run on "Tesla" (pulled current Q3-2024 figures
> via Serper and produced a full Meridian executive report).

## Project layout

```
meridian-crew/
├── meridian_crew.py   # models, tool, Pydantic contracts, agents, tasks, crew, entry point
├── backstory.yaml     # deep backstories for all four agents (Meridian identity)
├── CLAUDE.md          # architecture reference
├── PROGRESS.md        # build log + full setup & run instructions
├── .env.example       # required env vars (no real values)
├── requirements.txt   # dependencies
└── README.md          # this file
```

## Quick start

Requires **Python 3.10–3.13** (CrewAI does not support 3.14 yet). If your system
Python is 3.14, make a 3.13 env with [`uv`](https://docs.astral.sh/uv/):

```powershell
# 1. environment + install
uv venv --python 3.13
uv pip install -r requirements.txt

# 2. add your keys (copy the template, then paste your keys into .env)
Copy-Item .env.example .env
notepad .env

# 3. run
.venv\Scripts\python meridian_crew.py "Tesla"
```

(With a plain 3.10–3.13 install: `pip install -r requirements.txt` then
`python meridian_crew.py "Tesla"`.) Run with no argument to be prompted instead.

### API keys (both free, no credit card)

| Variable | Get it from |
|----------|-------------|
| `GOOGLE_API_KEY` | <https://aistudio.google.com/apikey> — Create API key |
| `SERPER_API_KEY` | <https://serper.dev> — sign up, copy from Dashboard |

Keys are read only from the environment (`.env` is auto-loaded). Never commit your
real `.env`. See **`PROGRESS.md` → Setup & Run** for full step-by-step instructions
and troubleshooting.

## Notes

- Gemini's free tier is small (per-model per-minute and per-day caps). On
  `429 RESOURCE_EXHAUSTED`, wait for the reset or swap the model in the
  `meridian_crew.py` registry to another live free Gemini model.
- Architecture details live in `CLAUDE.md`.
