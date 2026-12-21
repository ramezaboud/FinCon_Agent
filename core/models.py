from typing import Literal, Optional
from pydantic import BaseModel, Field

class ProposalInput(BaseModel):
    """""Input describing a business, vendor or proposal for the ai council """"

    title:str = Field(..., description="The title of the proposal")
    department:str = Field(..., description="The department submitting the proposal")
    vendor:str = Field(..., description="The vendor submitting the proposal")
    amount:float = Field(..., description="The amount requested for the proposal")
    expected_annual_benefit:float = Field(..., description="The expected annual benefit of the proposal")
    description:str = Field(..., description="A detailed description of the proposal")
    project_years:int = Field(..., description="The number of years the project is expected to last")


class FinancialMetric(BaseModel):
    """deterministic financial calculation output produced by python tool"""

    total_cost:float = Field(..., description="The total cost of the proposal")
    total_benefit:float = Field(..., description="The total benefit of the proposal")
    net_benefit:float = Field(..., description="The net benefit of the proposal")
    roi:float = Field(..., description="The return on investment of the proposal")
    payback_months:float = Field(..., description="The payback period of the proposal in months")
    npv:float = Field(..., description="The net present value of the proposal")


class DecisionMemo(BaseModel):
    """structured decision memo output"""

    decision:Literal["approve", "reject"] = Field(..., description="The decision of Proposal")
    risk_level:Literal["low", "medium", "high"] = Field(..., description="The risk level of the proposal")
    doa_tier:Literal["1", "2", "3"] = Field(..., description="The delegation of authority tier for the proposal")
    need_human_review:bool = Field(..., description="Whether the proposal needs human review")
    executive_summary:str = Field(..., description="A brief executive summary of the proposal")
    recommendded_action:str = Field(..., description="The recommended action for the proposal")


class AgentStepTrace(BaseModel):
    """Human-readable log entry of one agent tool for ui and CLI display"""
    speaker:str = Field(..., description="The speaker of the step trace")
    step_type:Literal["tool", "reasoning"] = Field(..., description="The step type of agent step trace")
    content:str = Field(..., description="The content of the step trace")


class CouncilResult(BaseModel):
    """complete output returned by the ai council for a proposal"""

    proposal:ProposalInput
    memo:DecisionMemo
    trace:list[AgentStepTrace] = Field(..., description="The trace of the ai council decision making process")
    run_id:Optional[str] = None
