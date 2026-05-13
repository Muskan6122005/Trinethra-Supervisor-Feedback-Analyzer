# Trinethra — Supervisor Feedback Analyzer

AI-assisted draft assessment tool for DeepThought Fellows. A psychology intern pastes a supervisor transcript and gets a structured analysis to review — not accept blindly.

## Prerequisites

- Python 3.9+
- [Ollama](https://ollama.com) installed locally
- llama3.2 model pulled: `ollama pull llama3.2`

## Install

```bash
cd trinethra
pip install -r requirements.txt
```

## Start Backend

```bash
uvicorn main:app --reload --port 8000
```

Health check: http://localhost:8000/health

## Open Frontend

Open `index.html` directly in your browser — no server needed.

## Model Choice

**llama3.2** — small enough for most laptops, strong instruction following, fast enough for interactive use (10–30s per analysis).

## Architecture

```
index.html (browser)
    │  POST /analyze { transcript }
    ▼
FastAPI (localhost:8000)
    │  Builds prompt with full rubric + transcript
    │  POST /api/generate
    ▼
Ollama (localhost:11434)
    │  llama3.2 returns JSON
    ▼
FastAPI parses → returns structured JSON
    ▼
index.html renders sections
```

## Design Challenges Tackled

1. **Structured Output Reliability** — retry logic on JSON parse failure + markdown fence stripping before parsing
2. **Showing Uncertainty** — DRAFT badge on score, bias warning banners, confidence indicators, Accept/Reject buttons on evidence, footer disclaimer

## What I'd Improve Next

- Side-by-side transcript + analysis view with linked highlights
- Editable score with audit trail (intern can override with a reason)
- Session history so past analyses are saved locally
