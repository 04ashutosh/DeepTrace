import json
from typing import Any, Dict, List

from ai_engine.src.agent.react_agent import (
    AgentStepType,
    BasePlanner,
    PlannerDecision,
    ReActInvestigationAgent,
)
from ai_engine.src.agent.tools import create_default_tool_registry


def test_react_agent_full_investigation_flow():
    agent = ReActInvestigationAgent(tool_registry=create_default_tool_registry())
    steps = list(
        agent.investigate(
            incident_id="inc-5001",
            trace_id="trace-pgw-9901",
            service_name="api-gateway",
            error_message="504 Gateway Timeout during checkout",
        )
    )

    step_types = [s.step_type for s in steps]
    assert step_types[0] == AgentStepType.THOUGHT
    assert step_types[-1] == AgentStepType.CONCLUSION

    actions = [s.tool_name for s in steps if s.step_type == AgentStepType.ACTION]
    assert actions == [
        "query_trace_spans",
        "analyze_critical_path",
        "get_service_dependencies",
        "search_runbooks",
    ]

    observations = [s for s in steps if s.step_type == AgentStepType.OBSERVATION]
    assert len(observations) == 4
    runbook_obs = json.loads(observations[-1].tool_output_json)
    assert runbook_obs["found"] > 0

    conclusion = steps[-1].content
    assert "payment-service" in conclusion
    assert "Recommended Action:" in conclusion


def test_react_agent_unknown_tool_and_max_steps_guard():
    class InfiniteUnknownToolPlanner(BasePlanner):
        def plan_next(
            self,
            incident_id: str,
            trace_id: str,
            service_name: str,
            error_message: str,
            history: List[Any],
            available_tools: List[Dict[str, Any]],
        ) -> PlannerDecision:
            return PlannerDecision(
                thought="Trying a non-existent tool.",
                action_tool="non_existent_tool",
                action_input={"foo": "bar"},
            )

    agent = ReActInvestigationAgent(
        tool_registry=create_default_tool_registry(),
        planner=InfiniteUnknownToolPlanner(),
        max_steps=2,
    )
    steps = list(
        agent.investigate(
            incident_id="inc-guard-1",
            trace_id="trace-1",
            service_name="order-service",
            error_message="timeout",
        )
    )

    observations = [s for s in steps if s.step_type == AgentStepType.OBSERVATION]
    assert len(observations) == 2
    assert "Unknown tool" in observations[0].tool_output_json
    assert steps[-1].step_type == AgentStepType.CONCLUSION
    assert "max_steps (2)" in steps[-1].content