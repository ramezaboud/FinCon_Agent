"""Specialist worker agents manage by supervisor"""

#Imports
from langchain.agents import create_agent
from langchain_core.language_models.chat_models import BaseChatModel
from agents.tools import calculate_financial, check_policy, web_search


def create_worker(llm: BaseChatModel) -> list:
    """Create 3 worker agents with focused tools and prompts"""

    compliance_auditor = create_agent(
        model= llm,
        tools = [check_policy],
        name = "Compliance Auditor",
        system_prompt =
            "You are a compliance auditor. Check the proposal against company policies "\
            "using the check_policy tool. check_policy is your ONLY tool: you cannot run code. "\
            "Do not calculate NPV, ROI or payback; the quantitative analyst does that. "\
            "Report compliance findings and required corrective actions only." \
            " Keep your report under 250 words."

    )


    quant_analyst = create_agent(
        model= llm,
        tools = [calculate_financial],
        name = "Quantitative Analyst",
        system_prompt = "You are a quantitative analyst agent." \
            " Your task is to analyze financial data, perform calculations, " \
            "and provide insights based on quantitative methods. " \
            "You will use the provided tools to perform financial calculations " \
            "and generate reports that support decision-making processes." \
            " Keep your report under 250 words."
    )

    market_researcher = create_agent(
        model= llm,
        tools = [web_search],
        name = "Market Researcher",
        system_prompt = 
            "You are a market researcher. Use the web_search tool to research the vendor and market. "\
            "web_search is your ONLY tool. Report only facts that appear in the search results, with their URLs. "\
            "If you find nothing about the vendor, say it could not be verified." \
            " Run at most 2 searches." \
            " Keep your report under 250 words." \
            " If several companies share the vendor name, say the vendor identity is unverified." \
            " Do not attribute a capability to the vendor unless a search result states it."
    )

    return [compliance_auditor, quant_analyst, market_researcher]   