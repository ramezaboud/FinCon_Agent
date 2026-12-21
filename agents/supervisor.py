"""supervisor orchestration graph and the main run_council() entrypoint."""


import uuid

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import BaseMessage, HumanMessage
from langgraph_supervisor import create_supervisor

from pydantic import BaseModel, Field

from agents.workers import create_worker
from core.models import AgentStepTrace, CouncilResult, DecisionMemo, ProposalInput
from core.rules import evaluate_signoff_requirements, get_doa_tier
from infra.config import get_settings
from infra.llm import get_groq_llm


SUPERVISOR_PROMPT:str = """You are the Chair (Supervisor) of FinCouncil, an investment and compliance committee.
For each proposal:
1. Delegate to `compliance_auditor` to check DoA and regulatory rules.
2. Delegate to `quant_analyst` to calculate NPV, ROI %, payback months, and DoA tier.
3. Delegate to `market_researcher` to check external vendor/market context.
4. Once all three specialists have reported back, write a concise committee summary covering:
   - Recommended decision (APPROVE, APPROVE_WITH_CONDITIONS, REJECT, or ESCALATE)
   - Risk level (LOW, MEDIUM, or HIGH)
   - Key compliance, financial, and market findings
   - Required next actions.
Do not repeat worker calls once you have their reports."""


class _MemoDraft(BaseModel):
    """Schema used convert the committee discussion into a structured DecisionMemo."""

    decision: str = Field(default="ESCALATE", description="One of: APPROVE, APPROVE_WITH_CONDITIONS, REJECT, or ESCALATE")
    risk_level: str = Field(default="MEDIUM", description="One of: LOW, MEDIUM, or HIGH")
    executive_summary: str
    compliance_findings: list[str] = Field(default_factory=list)
    financial_findings: list[str] = Field(default_factory=list)
    market_findings: list[str] = Field(default_factory=list)
    recommended_action: list[str] = Field(default_factory=list)


def build_council_graph(llm: BaseChatModel):
    """Build and compile the langgraph supervisor workflow.

    Accepting `llm` as an argument (Dependency Injection) lets tests swap in a Fake LLM."""

    workers = create_worker(llm)
    workflow = create_supervisor(
        agents=workers,
        model=llm,
        name="Council_chair",
        system_prompt=SUPERVISOR_PROMPT,
        output_mode="full_history"
    )

    return workflow.compile()
