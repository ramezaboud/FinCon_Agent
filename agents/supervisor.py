"""supervisor orchestration graph and the main run_council() entrypoint."""


from tkinter import END
import uuid

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import BaseMessage, HumanMessage
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from langgraph.graph import StateGraph, MessagesState, START, END

from pydantic import BaseModel, Field

from groq import BadRequestError

from agents.workers import create_worker
from core.models import AgentStepTrace, CouncilResult, DecisionMemo, ProposalInput
from core.rules import evaluate_signoff_requirements, get_doa_tier
from infra.config import get_settings
from infra.llm import get_groq_llm


SUPERVISOR_PROMPT: str = """You are the Chair of FinCouncil, an investment and compliance committee.
You receive a proposal and three specialist reports. Write a concise committee summary:
decision (APPROVE, APPROVE_WITH_CONDITIONS, REJECT, or ESCALATE), risk level (LOW, MEDIUM, or HIGH),
key compliance, financial and market findings, and required next actions.
Use ONLY facts found in the proposal and the reports. If a report has no data on a point, say it is unverified."""


class _MemoDraft(BaseModel):
    """Schema used convert the committee discussion into a structured DecisionMemo."""

    decision: str = Field(default="ESCALATE", description="One of: APPROVE, APPROVE_WITH_CONDITIONS, REJECT, or ESCALATE")
    risk_level: str = Field(default="MEDIUM", description="One of: LOW, MEDIUM, or HIGH")
    executive_summary: str
    compliance_findings: list[str] = Field(default_factory=list)
    financial_findings: list[str] = Field(default_factory=list)
    market_findings: list[str] = Field(default_factory=list)
    recommended_actions: list[str] = Field(default_factory=list)


def build_council_graph(llm: BaseChatModel):
    """Run all specialists in a fixed order, then let the chair summarise.

    Accepting `llm` as an argument (Dependency Injection) lets tests swap in a Fake LLM."""

    workers = create_worker(llm)

    def as_node(agent):
        def node(state: MessagesState):
            # each specialist sees only the proposal, not the other agents' tool calls
            result = agent.invoke({"messages": state["messages"][:1]})
            return {"messages": result["messages"][1:]}

        return node

    def chair(state: MessagesState):
        names = {agent.name for agent in workers}
        reports = {m.name: m.content for m in state["messages"] if m.type == "ai" and m.name in names}
        briefing = "\n\n".join(
            [str(state["messages"][0].content)]
            + [f"## {name} report\n{report}" for name, report in reports.items()]
        )
        reply = llm.invoke([SystemMessage(content=SUPERVISOR_PROMPT), HumanMessage(content=briefing)])
        reply.name = "Council_chair"
        return {"messages": [reply]}

    graph = StateGraph(MessagesState)
    previous = START
    for agent in workers:
        graph.add_node(agent.name, as_node(agent))
        graph.add_edge(previous, agent.name)
        previous = agent.name
    graph.add_node("Council_chair", chair)
    graph.add_edge(previous, "Council_chair")
    graph.add_edge("Council_chair", END)

    return graph.compile()


def format_proposal_prompt(proposal: ProposalInput) -> str:
    """Format a ProposalInput into clear prompt for the supervisor agent."""

    return (
        f"Review this proposal:\n"
        f"Title: {proposal.title}\n"
        f"Department: {proposal.department}\n"
        f"Vendor: {proposal.vendor}\n"
        f"Cost (USD): ${proposal.amount:,.2f}\n"
        f"Expected Annual Benefit: ${proposal.expected_annual_benefit:,.2f}\n"
        f"Details: {proposal.description}\n"
        f"Project Horizon: {proposal.project_years}\n"
    )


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
                        f"Proposal: {proposal.title} (${proposal.amount:,.2f})\n\n"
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
        market_findings = [f"[Unverified web research] {item}" for item in draft.market_findings]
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
        amount=proposal.amount,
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


def run_council(proposal: ProposalInput, llm: BaseChatModel | None = None) -> CouncilResult:
    """Run the full committee on one proposal."""
    llm = llm or get_groq_llm()
    graph = build_council_graph(llm)
    prompt = format_proposal_prompt(proposal)

    for attempt in range(3):
        run_id = uuid.uuid4()
        try:
            state = graph.invoke(
                {"messages": [HumanMessage(content=prompt)]},
                config={"run_id": run_id},
            )
            break
        except BadRequestError as e:
            # The model sometimes calls a tool that does not exist
            if "tool_use_failed" not in str(e) or attempt == 2:
                raise

    messages = state["messages"]

    return CouncilResult(
        proposal=proposal,
        memo=_synthesize_memo(llm, proposal, messages),
        trace=extract_trace(messages),
        run_id=str(run_id),
    )