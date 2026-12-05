import json
import time
from abc import ABC, abstractmethod
from enum import Enum
from typing import Any, Dict, Iterator, List, Optional
from pydantic import BaseModel, Field

from .tools import ToolRegistry, create_default_tool_registry


class AgentStepType(str, Enum):
    THOUGHT = "THOUGHT"
    ACTION = "ACTION"
    OBSERVATION = "OBSERVATION"
    CONCLUSION = "CONCLUSION"


class AgentStep(BaseModel):
    """Single streaming step emitted by the ReAct investigation loop."""

    incident_id: str
    step_type: AgentStepType
    content: str
    tool_name: str = ""
    tool_input_json: str = ""
    tool_output_json: str = ""
    timestamp_epoch_ms: int = Field(default_factory=lambda: int(time.time() * 1000))


class PlannerDecision(BaseModel):
    """Structured decision produced by a planner at each ReAct iteration."""

    thought: str
    action_tool: Optional[str] = None
    action_input: Dict[str, Any] = Field(default_factory=dict)
    final_conclusion: Optional[str] = None


class BasePlanner(ABC):
    """Abstraction allowing deterministic rule planners or LLM planners."""

    @abstractmethod
    def plan_next(
        self,
        incident_id: str,
        trace_id: str,
        service_name: str,
        error_message: str,
        history: List[AgentStep],
        available_tools: List[Dict[str, Any]],
    ) -> PlannerDecision:
        """Determines the next thought + tool call or final conclusion."""
        pass


class DeterministicSrePlanner(BasePlanner):
    """
    Zero-dependency SRE ReAct planner that inspects spans, critical path,
    dependency topology, and RAG runbooks step by step.
    """

    def plan_next(
        self,
        incident_id: str,
        trace_id: str,
        service_name: str,
        error_message: str,
        history: List[AgentStep],
        available_tools: List[Dict[str, Any]],
    ) -> PlannerDecision:
        executed_tools = [
            step.tool_name
            for step in history
            if step.step_type == AgentStepType.OBSERVATION and step.tool_name
        ]
        observations_by_tool = {
            step.tool_name: step.tool_output_json
            for step in history
            if step.step_type == AgentStepType.OBSERVATION and step.tool_name
        }

        # Step 1: Inspect distributed trace spans
        if "query_trace_spans" not in executed_tools:
            return PlannerDecision(
                thought=(
                    f"Investigating incident '{incident_id}' affecting '{service_name}' "
                    f"(error: '{error_message}'). First, inspecting spans in trace '{trace_id}'."
                ),
                action_tool="query_trace_spans",
                action_input={"trace_id": trace_id},
            )

        # Step 2: Calculate critical path and failure origin
        if "analyze_critical_path" not in executed_tools:
            return PlannerDecision(
                thought="Trace spans retrieved. Analyzing critical latency path to isolate the root failing service.",
                action_tool="analyze_critical_path",
                action_input={"trace_id": trace_id},
            )

        critical_path = self._safe_json_load(observations_by_tool.get("analyze_critical_path", "{}"))
        origin_service = critical_path.get("failure_origin_service") or service_name
        origin_error = critical_path.get("failure_error") or error_message

        # Step 3: Check service dependencies to map blast radius
        if "get_service_dependencies" not in executed_tools:
            return PlannerDecision(
                thought=f"Critical path isolated failure origin at '{origin_service}'. Checking topology dependencies for blast radius.",
                action_tool="get_service_dependencies",
                action_input={"service_name": origin_service},
            )

        # Step 4: Search SRE runbooks via RAG for remediation guidance
        if "search_runbooks" not in executed_tools:
            rag_query = f"{origin_service} {origin_error}".strip()
            return PlannerDecision(
                thought=f"Mapped topology for '{origin_service}'. Searching SRE runbooks for '{rag_query}'.",
                action_tool="search_runbooks",
                action_input={"query": rag_query, "service": origin_service},
            )

        # Step 5: Synthesize final conclusion from all gathered evidence
        deps = self._safe_json_load(observations_by_tool.get("get_service_dependencies", "{}"))
        runbook_data = self._safe_json_load(observations_by_tool.get("search_runbooks", "{}"))

        upstream = ", ".join(deps.get("upstream_callers", [])) or "unknown"
        downstream = ", ".join(deps.get("downstream_dependencies", [])) or "unknown"

        results = runbook_data.get("results", [])
        if results:
            top = results[0]
            remediation_summary = (
                f"Matched runbook '{top.get('runbook')}' ({top.get('section')}): "
                f"{top.get('remediation_snippet', '').splitlines()[0] if top.get('remediation_snippet') else 'Apply standard circuit-breaker mitigation.'}"
            )
        else:
            remediation_summary = "No exact runbook match found; isolate downstream calls and enable circuit breaker."

        conclusion = (
            f"Root Cause Identified: Service '{origin_service}' failed during operation "
            f"'{critical_path.get('failure_operation', 'unknown')}' with error '{origin_error}'. "
            f"Blast Radius: upstream callers [{upstream}], downstream dependencies [{downstream}]. "
            f"Recommended Action: {remediation_summary}"
        )

        return PlannerDecision(
            thought="All trace telemetry, service topology, and runbook evidence gathered. Synthesizing final root-cause analysis.",
            final_conclusion=conclusion,
        )

    @staticmethod
    def _safe_json_load(raw: str) -> Dict[str, Any]:
        try:
            parsed = json.loads(raw) if raw else {}
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return {}


class ReActInvestigationAgent:
    """
    Autonomous ReAct (Reason + Act) investigation loop executing tool calls
    until a root-cause conclusion is reached or max_steps is hit.
    """

    def __init__(
        self,
        tool_registry: Optional[ToolRegistry] = None,
        planner: Optional[BasePlanner] = None,
        max_steps: int = 8,
    ):
        self.tool_registry = tool_registry or create_default_tool_registry()
        self.planner = planner or DeterministicSrePlanner()
        self.max_steps = max_steps

    def investigate(
        self,
        incident_id: str,
        trace_id: str,
        service_name: str,
        error_message: str,
    ) -> Iterator[AgentStep]:
        history: List[AgentStep] = []
        available_tools = self.tool_registry.list_tools()

        for _ in range(self.max_steps):
            decision = self.planner.plan_next(
                incident_id=incident_id,
                trace_id=trace_id,
                service_name=service_name,
                error_message=error_message,
                history=history,
                available_tools=available_tools,
            )

            # 1. Always emit THOUGHT first
            thought_step = AgentStep(
                incident_id=incident_id,
                step_type=AgentStepType.THOUGHT,
                content=decision.thought,
            )
            history.append(thought_step)
            yield thought_step

            # 2. Check if planner reached CONCLUSION
            if decision.final_conclusion:
                conclusion_step = AgentStep(
                    incident_id=incident_id,
                    step_type=AgentStepType.CONCLUSION,
                    content=decision.final_conclusion,
                )
                history.append(conclusion_step)
                yield conclusion_step
                return

            # 3. Execute requested tool (ACTION -> OBSERVATION)
            tool_name = decision.action_tool or ""
            tool_input = decision.action_input or {}
            tool_input_json = json.dumps(tool_input)

            action_step = AgentStep(
                incident_id=incident_id,
                step_type=AgentStepType.ACTION,
                content=f"Calling tool '{tool_name}' with {tool_input_json}",
                tool_name=tool_name,
                tool_input_json=tool_input_json,
            )
            history.append(action_step)
            yield action_step

            tool = self.tool_registry.get(tool_name)
            if tool is None:
                obs_output = json.dumps({"error": f"Unknown tool '{tool_name}'"})
                obs_content = f"Tool execution error: unknown tool '{tool_name}'."
            else:
                try:
                    obs_output = tool.execute(**tool_input)
                    obs_content = f"Tool '{tool_name}' returned observation ({len(obs_output)} chars)."
                except Exception as exc:
                    obs_output = json.dumps({"error": str(exc)})
                    obs_content = f"Tool '{tool_name}' failed with exception: {exc}"

            observation_step = AgentStep(
                incident_id=incident_id,
                step_type=AgentStepType.OBSERVATION,
                content=obs_content,
                tool_name=tool_name,
                tool_output_json=obs_output,
            )
            history.append(observation_step)
            yield observation_step

        # Safety guard if max_steps exhausted without conclusion
        fallback = AgentStep(
            incident_id=incident_id,
            step_type=AgentStepType.CONCLUSION,
            content=(
                f"Investigation reached max_steps ({self.max_steps}) for incident '{incident_id}'. "
                "Partial evidence collected; manual SRE review recommended."
            ),
        )
        history.append(fallback)
        yield fallback