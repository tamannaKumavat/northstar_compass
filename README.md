# NorthStar Project Health Intelligence

AI-powered portfolio health scoring for NorthStar Infrastructure Group.
Analyzes structured project metrics AND unstructured PM narratives to detect risks that numbers alone miss.

---

## Quick Start

```bash
# 1. Create and activate virtual environment (run from northstar_compass/)
python -m venv venv

# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment — add your Groq API key
cp .env.example .env
# Edit .env and set GROQ_API_KEY

# 4. Generate synthetic project data
python source/data/scripts/generate_messy_data.py

# 5. Run the full pipeline (clean -> score -> eval)
python pipeline.py

# 6. Launch the dashboard
streamlit run app.py
```

> All commands are run from the **`northstar_compass/`** root directory.

---

## Environment Setup

Get a **free** Groq API key (no credit card required) at [console.groq.com](https://console.groq.com).

Edit `.env`:

```env
GROQ_API_KEY=your_groq_api_key_here
MODEL=llama-3.3-70b-versatile
MAX_TOKENS=1500
REQUEST_DELAY_SECONDS=0.5
```

`.env` is in `.gitignore` and is never committed. `.env.example` is the safe template.

---

## Pipeline Commands

```bash
# Full pipeline
python pipeline.py

# Individual steps
python pipeline.py --steps clean
python pipeline.py --steps score
python pipeline.py --steps eval
python pipeline.py --steps clean,score
```

**Run order:**
```
source/data/scripts/generate_messy_data.py  ->  pipeline.py (clean -> score -> eval)  ->  streamlit run app.py
```

---

## Project Structure

```
northstar_compass/               <- run all commands from here
|
+-- venv/                        <- virtual environment (not committed)
+-- data/                        <- generated at runtime (not committed)
|   +-- raw_projects.json        <- input: output of generate_messy_data.py
|   +-- projects.json            <- after clean step
|   +-- historical_projects.json <- historical reference for AI
|   +-- scored_projects.json     <- after score step
|   +-- eval_metrics.json        <- after eval step
|   +-- eval_report.txt
|   +-- cleaning_report.txt
|   +-- drift_simulation.json
|   +-- feedback.json
|   +-- logs/
|       +-- scoring_log.jsonl
|
+-- app.py                       <- Streamlit dashboard
+-- pipeline.py                  <- Orchestrator: clean -> score -> eval -> feedback
+-- requirements.txt
+-- .env                         <- Your secrets (not committed)
+-- .env.example                 <- Template (committed)
+-- .gitignore
+-- README.md
|
+-- source/
    +-- config.py                <- All settings, paths, and reference data
    |
    +-- data/
    |   +-- generator.py         <- Synthetic project generator
    |   +-- messy_generator.py   <- Injects realistic data quality issues
    |   +-- cleaner.py           <- Cleaning pipeline (dedup, normalize, impute)
    |   +-- scripts/
    |       +-- generate_messy_data.py   <- recommended: realistic messy data
    |       +-- generate_data.py         <- clean data (skips cleaning demo)
    |
    +-- scoring/
    |   +-- agent.py             <- Groq API calls + per-call logging
    |   +-- prompts.py           <- System prompt and project prompt builder
    |
    +-- evaluation/
    |   +-- harness.py           <- Accuracy metrics vs ground truth
    |   +-- drift.py             <- 6-month drift simulation for dashboard
    |
    +-- feedback/
        +-- store.py             <- PM feedback storage and summary
```

---

## Model

| Setting | Value |
|---|---|
| Provider | [Groq](https://groq.com) |
| Model | `llama-3.3-70b-versatile` |
| Free tier | 30 req/min, no credit card required |

---

## Key Design Decisions

1. **Narrative analysis** — The AI reads PM status reports alongside quantitative metrics. Clean numbers with stressed language gets flagged; alarming numbers with a clear, verifiable explanation gets a fair score.

2. **Four health categories** — `healthy`, `hidden_trouble`, `troubled_but_explained`, `clearly_troubled` — designed to stress-test whether the AI sees past surface metrics.

3. **Data cleaning pipeline** — Raw data arrives messy (missing fields, wrong date formats, duplicate records). The clean step normalizes everything before scoring.

4. **Region-aware benchmarks** — Thresholds differ by region (Middle East tolerates higher variance than Europe). All benchmarks live in `source/config.py`.

5. **Built-in evaluation** — Every API call is logged. The eval step computes MAE, false positive rate, and per-region/per-category breakdowns against embedded ground truth scores.

6. **Feedback loop** — PMs can agree or disagree with assessments from the dashboard. Feedback feeds into the Evaluation page.

7. **Drift simulation** — The dashboard shows a simulated 6-month accuracy degradation curve — the answer to "who notices when the model gets worse?"
