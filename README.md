# FinCouncil: Multi-Agent Investment & Compliance Committee

FinCouncil reviews a business or vendor proposal the way a finance committee would. Three specialist LLM agents examine it, a chair summarizes their reports, and deterministic Python rules decide the approval tier and whether a human must sign off.

Built with **LangGraph**, **LangChain**, **Groq** and **Pydantic**.

## Architecture

```mermaid
flowchart TD
    P[Proposal] --> C[Compliance Auditor]
    C --> Q[Quantitative Analyst]
    Q --> M[Market Researcher]
    M --> CH[Council Chair]
    CH --> S[Structured memo draft]
    S --> R[Deterministic rules]
    R --> D[Decision Memo]

    C -.-> T1[(check_policy)]
    Q -.-> T2[calculate_financial]
    M -.-> T3[web_search]
```

| Agent | Responsibility | Tool |
|---|---|---|
| Compliance Auditor | Checks the proposal against internal and regulatory policies | `check_policy` |
| Quantitative Analyst | NPV, ROI, payback period, approval tier | `calculate_financial` |
| Market Researcher | Vendor and market context from the web | `web_search` (DuckDuckGo via `ddgs`) |
| Council Chair | Combines the three reports into one recommendation | none |

## Design decisions

- **Fixed-order `StateGraph` instead of an LLM supervisor.** An earlier supervisor-based version sometimes skipped specialists and wrote their findings itself. Every specialist now runs on every proposal.
- **Isolated context.** Each specialist sees only the proposal, which keeps requests small and stops agents from calling each other's tools.
- **Math and authority rules live in Python** (`core/rules.py`). The approval tier and sign-off flag in the memo never come from the model.
- **Typed output.** The final memo is a validated Pydantic model.
- **Retry on invalid tool calls.** If the model calls a tool that does not exist, the run is retried up to 3 times.

## Project structure

```
├── agents/
│   ├── supervisor.py   # graph, memo synthesis, run_council()
│   ├── workers.py      # the three specialist agents
│   └── tools.py        # policy lookup, financial calculator, web search
├── core/
│   ├── models.py       # Pydantic schemas
│   └── rules.py        # approval tiers, financial metrics, sign-off rules
├── infra/
│   ├── config.py       # settings loaded from .env
│   └── llm.py          # Groq client and LangSmith setup
├── data/
│   ├── policies.json
│   └── sample_cases.json
└── main.py             # CLI entry point
```

## Getting started

Requirements: Python 3.12+ and a [Groq API key](https://console.groq.com/keys).

```bash
git clone https://github.com/ramezaboud/FinCon_Agent.git
cd FinCon_Agent

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

pip install -r requirements.txt
cp .env.example .env             # Windows: copy .env.example .env
```

Set these values in `.env`:

```env
GROQ_API_KEY=your_key
GROQ_MODEL=openai/gpt-oss-120b

# Optional: LangSmith tracing
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=
LANGSMITH_PROJECT=FinCouncil Agent
```

## Usage

```bash
python main.py --case 0
```

| Case | Proposal | Amount | Approval tier |
|---|---|---|---|
| 0 | CSRD & IFRS S2 compliance automation platform | $120,000 | Board of Directors |
| 1 | Team BI & variance dashboard add-on | $18,000 | Department Manager |
| 2 | Unverified AI trading signal vendor | $65,000 | CFO |

The command prints the full agent trace followed by the decision memo. Abridged output for case 0:

```json
{
  "decision": "APPROVE_WITH_CONDITIONS",
  "risk_level": "MEDIUM",
  "doa_tier": "tier 3 - Board of Directors",
  "needs_human_signoff": true,
  "signoff_reason": "Amount requires CFO or Board approval",
  "financial_findings": [
    "ROI: 112.5%",
    "Payback period: 16.9 months",
    "NPV: $91,382 at a 10% discount rate"
  ]
}
```

The wording of the findings varies between runs.

### Docker

```bash
docker compose up --build
```

## Business rules

| Amount (USD) | Approval |
|---|---|
| Up to 25,000 | Department Manager |
| 25,001 to 100,000 | CFO |
| Above 100,000 | Board of Directors |

Human sign-off is required when the amount is above $25,000, the risk level is HIGH, or the decision is REJECT.

Investments are expected to have a positive NPV at a 10% discount rate and a payback period of 24 months or less. These two hurdles are stated in the policy text the agents read; the code does not enforce them.

## Known limitations

- **Market findings can be wrong.** The model may merge different companies with similar names or state capabilities the search results do not support. These findings are tagged `[Unverified web research]` and need human verification. The sample vendors are for demonstration.
- **Web search can fail or time out**, and results differ between runs.
- **Rate limits.** Groq's on-demand tier has a low tokens-per-minute limit for large models.
- **Silent fallback.** If structured memo generation fails, the memo defaults to `APPROVE_WITH_CONDITIONS` with empty findings.
- **Not financial or legal advice.** The policies are simplified examples.

## Roadmap

- [ ] Escalate instead of approving when memo generation fails
- [ ] Unit tests for the business rules and the graph
- [ ] Enforce the NPV and payback hurdles in code
- [ ] Accept the vendor's official website as input for verification
- [ ] Web UI