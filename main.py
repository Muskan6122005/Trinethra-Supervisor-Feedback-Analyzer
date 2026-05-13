import json
import re
import requests
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI(title="Trinethra Supervisor Feedback Analyzer")

# ── CORS ─────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Load rubric ───────────────────────────────────────────────────────────────
with open("rubric.json", "r") as f:
    RUBRIC = json.load(f)

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL = "llama3.2"

# ── Request schema ────────────────────────────────────────────────────────────
class AnalyzeRequest(BaseModel):
    transcript: str

# ── Prompt builder ────────────────────────────────────────────────────────────
PROMPT_TEMPLATE = """SYSTEM CONTEXT:
You are an expert analyst for DeepThought, a consulting firm that places Fellows (junior consultants) inside Indian manufacturing companies.

Your job: analyze a supervisor's transcript about a Fellow's performance and return a structured JSON assessment.

THE RUBRIC (1-10 scale):
NEED ATTENTION (1-3):
- 1: Not Interested — disengaged, no effort
- 2: Lacks Discipline — works only when told, no initiative  
- 3: Motivated but Directionless — enthusiastic but unfocused

PRODUCTIVITY (4-6):
- 4: Careless and Inconsistent — output exists but unreliable quality
- 5: Consistent Performer — does what's asked, meets standards, doesn't exceed scope
- 6: Reliable and Productive — high trust, "give task and forget it gets done"

PERFORMANCE (7-10):
- 7: Problem Identifier — spots issues nobody asked about, expands scope
- 8: Problem Solver — identifies AND builds solutions/tools
- 9: Innovative and Experimental — iterates, builds MVPs, tests approaches
- 10: Exceptional Performer — flawless, others learn from their work

CRITICAL BOUNDARY — 6 vs 7:
- Score 6: executes tasks defined by others, even independently and reliably
- Score 7: identifies problems the supervisor never articulated
- "He does everything I give him perfectly" = 6 (rubric example only — do NOT quote this as transcript evidence)
- "She noticed our rejection rate spikes on Mondays and started investigating" = 7 (rubric example only — do NOT quote this as transcript evidence)

SUPERVISOR BIASES TO DETECT AND FLAG:
- Helpfulness bias: "She handles all my calls now" sounds like 8 but is actually 5-6 (task absorption)
- Presence bias: "Always on the floor" rated higher than "builds trackers on laptop" — but floor presence is NOT systems building
- Halo effect: one big story coloring the whole assessment
- Dependency trap: if the Fellow left tomorrow and everything stopped = NOT systems building

THE 8 KPIs (map supervisor's plain language to these):
- lead_generation: new customers identified
- lead_conversion: leads becoming paying customers
- upselling: selling more to existing customers
- cross_selling: selling additional products to existing customers
- nps: customer satisfaction, fewer complaints
- pat: profitability, cost reduction, waste reduction
- tat: turnaround time, dispatch speed, deadline adherence
- quality: defect rates, rejection rates, complaint rates

THE 4 ASSESSMENT DIMENSIONS (check if transcript covers each):
1. execution — does Fellow get things done without reminders?
2. systems_building — did Fellow CREATE something that runs WITHOUT them? (tracker, SOP, process)
3. kpi_impact — is there measurable business impact?
4. change_management — how does Fellow get floor workers to adopt new things?

TWO LAYERS OF FELLOW WORK:
- Layer 1 (Execution): attending meetings, tracking, coordinating, handling tasks — NECESSARY but NOT the mandate
- Layer 2 (Systems Building): SOPs, trackers, dashboards, processes that CONTINUE AFTER FELLOW LEAVES — THIS IS THE JOB
- A Fellow who only does Layer 1 leaves no lasting value. FLAG THIS.

LAYER CLASSIFICATION RULES — APPLY STRICTLY:
These activities are ALWAYS layer1 / execution, NO EXCEPTIONS:
- Attending or running meetings
- Taking notes or following up on actions
- Coordinating between departments or teams
- Reminding people about deadlines
- Handling the supervisor's calls, emails, or tasks
- Being present on the floor
- Completing tasks assigned by others, even reliably and independently

These activities qualify as layer2 / systems_building ONLY IF the Fellow created an artifact (tracker, SOP, dashboard, process document) that other people can use WITHOUT the Fellow being present:
- A tracker that floor workers fill in on their own
- An SOP document that a new person could follow
- A dashboard that runs automatically
- A process that continues after the Fellow leaves

If there is any doubt, classify as layer1. Never classify coordination or cross-department work as systems_building.

SURVIVABILITY TEST: "If the Fellow left tomorrow, would anything they built keep running?" If no → task execution only, cap score at 6.
EXPLICIT SURVIVABILITY FAILURE: If the supervisor uses language like "I would struggle to name one thing [Fellow] created" or "nothing was built" or "everything stops if they leave", this is a hard Survivability Test failure. The score MUST NOT exceed 6, regardless of any other positive signals.

---

TRANSCRIPT TO ANALYZE:
{transcript}

---

CRITICAL RULE 1 — VERBATIM QUOTES ONLY:
Every "quote" field in the evidence array MUST be copied WORD-FOR-WORD from the transcript above.
Do NOT paraphrase. Do NOT invent. Do NOT use any example sentences from this rubric (e.g. "He does everything I give him perfectly" or "She noticed our rejection rate") as evidence quotes — those are rubric illustrations, not transcript content.
If a quote does not appear verbatim in the transcript, do not include it.

CRITICAL RULE 2 — SURVIVABILITY SCORE CAP:
Before assigning any score above 6, perform this check: does the transcript contain explicit or implicit evidence that the Fellow built something that would continue running without them?
If the supervisor expresses inability to name anything the Fellow created (e.g. "I would struggle to name one thing they created"), this is an automatic Survivability Test failure.
An automatic Survivability Test failure HARD CAPS the score at 6. You may not assign 7, 8, 9, or 10 under any circumstances when this failure is present.

RETURN ONLY THIS JSON — NO OTHER TEXT, NO MARKDOWN FENCES:

{{
  "score": {{
    "value": <integer 1-10>,
    "label": "<rubric label>",
    "band": "<Need Attention | Productivity | Performance>",
    "justification": "<2-3 sentences citing specific transcript evidence>",
    "confidence": "<low | medium | high>",
    "biasWarning": "<null or string describing any supervisor bias detected>"
  }},
  "evidence": [
    {{
      "quote": "<exact quote from transcript>",
      "signal": "<positive | negative | neutral>",
      "dimension": "<execution | systems_building | kpi_impact | change_management>",
      "layer": "<layer1 | layer2>",
      "interpretation": "<1 sentence explaining what this quote reveals>"
    }}
  ],
  "kpiMapping": [
    {{
      "kpi": "<kpi id from the list above>",
      "evidence": "<what the supervisor said that maps to this KPI>",
      "systemOrPersonal": "<system | personal — is this a built system or personal effort?>"
    }}
  ],
  "gaps": [
    {{
      "dimension": "<execution | systems_building | kpi_impact | change_management>",
      "detail": "<what is missing from the transcript and why it matters>"
    }}
  ],
  "followUpQuestions": [
    {{
      "question": "<the actual question to ask>",
      "targetGap": "<which gap dimension this addresses>",
      "lookingFor": "<what answer would change the score upward or downward>"
    }}
  ]
}}

Include 3-6 evidence items, all mapped KPIs found in the transcript, all missing dimensions as gaps, and 3-5 follow-up questions."""

STRICT_SUFFIX = "\n\nCRITICAL: Return ONLY raw JSON. No explanation. No markdown. No code fences. The very first character of your response must be {{ and the last must be }}."


def build_prompt(transcript: str, strict: bool = False) -> str:
    base = PROMPT_TEMPLATE.format(transcript=transcript)
    if strict:
        base += STRICT_SUFFIX
    return base


def strip_fences(text: str) -> str:
    """Remove markdown code fences if present."""
    text = text.strip()
    # Remove ```json ... ``` or ``` ... ```
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*```$", "", text)
    return text.strip()


def call_ollama(prompt: str) -> str:
    payload = {
        "model": MODEL,
        "prompt": prompt,
        "stream": False,
    }
    response = requests.post(OLLAMA_URL, json=payload, timeout=120)
    response.raise_for_status()
    data = response.json()
    return data.get("response", "")


def parse_response(raw: str) -> dict:
    cleaned = strip_fences(raw)
    return json.loads(cleaned)


# ── Endpoint ──────────────────────────────────────────────────────────────────
@app.post("/analyze")
async def analyze(request: AnalyzeRequest):
    if not request.transcript.strip():
        raise HTTPException(status_code=400, detail="Transcript cannot be empty.")

    # First attempt
    prompt = build_prompt(request.transcript, strict=False)
    try:
        raw = call_ollama(prompt)
        result = parse_response(raw)
        return result
    except json.JSONDecodeError:
        pass  # Fall through to retry

    # Retry with stricter prompt
    strict_prompt = build_prompt(request.transcript, strict=True)
    try:
        raw = call_ollama(strict_prompt)
        result = parse_response(raw)
        return result
    except json.JSONDecodeError as e:
        raise HTTPException(
            status_code=422,
            detail=f"LLM returned malformed JSON after two attempts. Parse error: {str(e)}"
        )
    except requests.RequestException as e:
        raise HTTPException(
            status_code=503,
            detail=f"Could not reach Ollama at {OLLAMA_URL}. Is it running? Error: {str(e)}"
        )


@app.get("/health")
def health():
    return {"status": "ok", "model": MODEL, "ollama": OLLAMA_URL}
