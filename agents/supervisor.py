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


def format_proposal_prompt(proposal: ProposalInput) -> str:
    """Format a ProposalInput into clear prompt for the supervisor agent."""

    return {
        f"Review this proposal:\n"
        f"Title: {proposal.title}\n"
        f"Department: {proposal.department}\n"
        f"Vendor: {proposal.vendor}\n"
        f"Cost (USD): ${proposal.amount:,.2f}\n"
        f"Expected Annual Benefit: ${proposal.expected_annual_benefit:,.2f}\n"
        f"Details: {proposal.description}\n"
        f"Project Horizon: {proposal.project_years}\n"
    }


def extract_trace(messeges: list[BaseMessage]) -> list[AgentStepTrace]:
    """Convert the langgraph message history into a clean, redable Trace for UI/CLI."""

    trace:list[AgentStepTrace] = []

    for msg in messeges:
        speaker = getattr(msg, "name", None) or msg.type
        content = str(msg.content).strip()
        tool_calls = getattr(msg, "tool_calls", None) or []

        if tool_calls:
            calls_desc = ", ".join(f"{tc['name']}({tc.get('args', {})})" for tc in tool_calls)
            trace.append(AgentStepTrace(speaker=speaker, step_type="tool_call", content=calls_desc))
        elif content:
            trace.append(AgentStepTrace(speaker=speaker, step_type=msg.type, content=content))
    return trace


def _synthesize_memo(
    llm: BaseChatModel,
    proposal: ProposalInput,
    messages: list[BaseMessage],
) -> DecisionMemo:
    """Extract a structured DecisionMemo and apply deterministic Core rules."""

    doa_tier = get_doa_tier(proposal.amount)
    final_text = str(messages[-1].content).strip() if messages else "No committee output."

    try:
        structured_llm = llm.with_structured_output(_MemoDraft)
        draft = structured_llm.invoke(
            [
                HumanMessage(
                    content=(
                        "Convert this FinCouncil committee review into the required structured memo.\n\n"
                        f"Proposal: {proposal.title} (${proposal.amount_usd:,.2f})\n\n"
                        f"Committee Output:\n{final_text}"
                    )
                )
            ]
        )
        decision = (
            draft.decision
            if draft.decision in {"APPROVE", "APPROVE_WITH_CONDITIONS", "REJECT", "ESCALATE"}
            else "ESCALATE"
        )
        risk_level = draft.risk_level if draft.risk_level in {"LOW", "MEDIUM", "HIGH"} else "MEDIUM"
        summary = draft.executive_summary
        compliance_findings = draft.compliance_findings
        financial_findings = draft.financial_findings
        market_findings = draft.market_findings
        recommended_actions = draft.recommended_actions
    except Exception:
        # Fallback if a fake/minimal LLM does not implement structured output
        decision = "APPROVE_WITH_CONDITIONS"
        risk_level = "MEDIUM"
        summary = final_text
        compliance_findings = []
        financial_findings = []
        market_findings = []
        recommended_actions = ["Review detailed agent trace before final sign-off."]

    needs_signoff, signoff_reason = evaluate_signoff_requirements(
        amount_usd=proposal.amount,
        decision=decision,
        risk_level=risk_level,
    )

    return DecisionMemo(
        decision=decision,
        risk_level=risk_level,
        doa_tier=doa_tier,
        needs_human_signoff=needs_signoff,
        signoff_reason=signoff_reason,
        executive_summary=summary,
        compliance_findings=compliance_findings,
        financial_findings=financial_findings,
        market_findings=market_findings,
        recommended_actions=recommended_actions,
    )