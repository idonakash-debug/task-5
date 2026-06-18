# PROGRESS — Meridian Business Analysis Crew

Stage-by-stage progress tracker. Updated at the end of every stage.
Each stage ends with **show → explain → stop for approval** before the next begins.

Legend: ✅ done · 🔄 in progress · ⏳ waiting · ⬜ not started

## Stages

| # | Stage | Status |
|---|-------|--------|
| 1 | Invoke the GSD skill; confirm it is active | ✅ |
| 2 | Write initial `CLAUDE.md` and `PROGRESS.md` | ✅ |
| 3 | Define the models (OpenRouter) and the tool (Serper) | ✅ |
| 4 | Write `backstory.yaml` (Meridian organizational identity) | ✅ |
| 5 | Define the four Pydantic models (incl. `chain_of_thought`) | ✅ |
| 6 | Define the four agents and the four tasks | ✅ |
| 7 | Wire into a sequential crew with `verbose=True` | ✅ |
| 8 | Add dynamic-input logic and the run entry point | ✅ |
| 9 | Update all documentation files | ✅ |
| 10 | Provide clear run instructions | ✅ |

## Decisions log

- **Methodology:** GSD adopted as a discipline layer only (no `.planning/` tree,
  no autonomous runs). Project's own staged spec + file structure take precedence.
- **Project location:** dedicated folder `meridian-crew/` (working dir is the home
  root, so project files are isolated in a subfolder).
- **Cost constraint:** university project → **all models must be FREE**.
- **Provider (final):** **Google Gemini direct** (Google AI Studio), single
  `GOOGLE_API_KEY` for all four agents. *Switched off OpenRouter* — its free tier
  kept returning `429` (the free Qwen/Llama providers were saturated). Gemini
  direct gives a cleaner free tier.
- **Model (final, all four agents):** `gemini/gemini-flash-lite-latest` — supports
  tool/function calling (needed by the researcher) and had working free quota.
  Tried first: `gemini-2.0-flash` (zero free quota on this project) and
  `gemini-2.5-flash` (exhausted its ~20/day free cap during testing).
- **Routing/resilience:** CrewAI → LiteLLM (`is_litellm=True`, `num_retries=5`) so
  transient free-tier `429`/`503` errors retry with backoff instead of crashing.
- **Central config:** all model IDs + `max_tokens` live in `meridian_crew.py`
  (`_make_llm` + the registry block) — swap any model by editing one line.
- **`max_tokens`:** 2048 for researcher/analyst/strategist, 4096 for the writer.
- **Python:** system Python is 3.14 (too new for CrewAI, which needs 3.10–3.13).
  Created a **Python 3.13 venv with `uv`** (`.venv/`) and installed there.
- **Broken `claude-mem` hook:** plugin disabled in `~/.claude/settings.json`
  (`claude-mem@thedotmack: false`) to stop the failing Stop/PostToolUse hook loop.
  Reversible; data/install untouched. Takes effect on next Claude Code restart.

## Verification status

- ✅ **Ran end-to-end successfully** on `Tesla` (2026-06-18, exit 0). All four
  agents executed; the researcher pulled current Q3-2024 figures via Serper; the
  final `ExecutiveReport` rendered cleanly with `chain_of_thought` present.
- Verified live model IDs against the Gemini API before running.

## Open questions / notes

- Gemini free tier is small (per-model per-minute AND per-day caps). Heavy
  re-running can exhaust a model's daily quota → `429 RESOURCE_EXHAUSTED`. If that
  happens, swap the registry to another live free Gemini model, or wait for the
  daily reset.

---

## Setup & Run

### Step 1 — Get the two API keys (both free, no credit card)

**Google Gemini (Google AI Studio)** — one key for all four models:
1. Go to <https://aistudio.google.com/apikey> and sign in with a Google account.
2. Click **Create API key** (you can use a new or existing Google Cloud project).
3. **Copy the key** and keep it private.

**Serper** (live web search for the Market Researcher):
1. Go to <https://serper.dev> and sign up (free credits, no card needed).
2. Open the **Dashboard** → copy your **API Key** (a long hex string).

### Step 2 — Python environment

CrewAI requires **Python 3.10–3.13** (3.14 is too new). If your system Python is
3.14, create a 3.13 environment. The easiest tool is **uv**:

```powershell
cd C:\Users\USER\meridian-crew
uv venv --python 3.13          # creates .venv with a compatible Python
uv pip install -r requirements.txt
```

(If you already have Python 3.10–3.13, a plain venv + `pip install -r requirements.txt`
works too.)

### Step 3 — Provide the keys (`.env` file, recommended)

```powershell
cd C:\Users\USER\meridian-crew
Copy-Item .env.example .env
notepad .env       # paste GOOGLE_API_KEY and SERPER_API_KEY after the = signs, save
```

`meridian_crew.py` loads `.env` automatically. Never commit your real `.env`;
keys are read only from the environment.

### Step 4 — Run it (single command)

```powershell
.venv\Scripts\python meridian_crew.py "Tesla"
```

…or run with no argument to be prompted for the subject. The crew runs
sequentially with `verbose=True` (you'll see each agent think and search), then
prints the final, presentation-ready executive report. Re-run with any subject.

### Troubleshooting

- **`Missing required environment variable(s)`** — a key isn't set. Recheck Step 3
  (and that `.env` is in `meridian-crew/`).
- **`429 RESOURCE_EXHAUSTED`** — Gemini free-tier quota for that model is used up
  (per-minute or per-day). Wait for the reset, or swap the model in the
  `meridian_crew.py` registry to another live free Gemini model
  (e.g. `gemini-2.5-flash`, `gemini-flash-latest`).
- **`503 UNAVAILABLE` ("high demand")** — transient Gemini overload; the LiteLLM
  retries usually absorb it, otherwise just re-run.
- **`crewai` won't install** — your Python is likely 3.14; use the 3.13 venv from
  Step 2.
