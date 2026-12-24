import agents.supervisor as s
from langchain_core.messages import AIMessage
from core.models import ProposalInput, CouncilResult

class FakeGraph:
    def invoke(self, state, config=None):
        prompt = state["messages"][0].content
        assert isinstance(prompt, str) and "Title:" in prompt, "prompt غلط"
        return {"messages": state["messages"] + [AIMessage(content="APPROVE")]}

s.get_groq_llm = lambda *a, **k: None
s.build_council_graph = lambda llm: FakeGraph()

p = ProposalInput(title="t", department="d", vendor="v", amount=1000,
                  expected_annual_benefit=500, project_years=2, description="x")

result = s.run_council(p)
assert isinstance(result, CouncilResult)
assert result.trace, "الـ trace فاضي"
print("OK")