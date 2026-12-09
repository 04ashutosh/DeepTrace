from typing import List, Optional

from ai_engine.src.agent.react_agent import AgentStepType, BasePlanner, ReActInvestigationAgent
from ai_engine.src.agent.tools import (
    AnalyzeCriticalPathTool,
    GetServiceDependenciesTool,
    QueryTraceSpansTool,
    SearchRunbooksTool,
    ToolRegistry,
)
from ai_engine.src.rag.retriever import RunbookRetriever
from .dataset import (
    EvalReport,
    FailureScenario,
    ScenarioResult,
    load_default_benchmark_scenarios,
)


class AgentEvaluator:
    """Automated evaluation harness scoring ReAct agent accuracy and tool selection."""

    def __init__(
        self,
        retriever: Optional[RunbookRetriever] = None,
        planner: Optional[BasePlanner] = None,
    ):
        self.retriever = retriever or RunbookRetriever()
        self.planner = planner

    def _build_scenario_registry(self, scenario: FailureScenario) -> ToolRegistry:
        registry = ToolRegistry()
        trace_tool = QueryTraceSpansTool(
            trace_store={scenario.trace_id: scenario.mock_spans}
        )
        registry.register(trace_tool)
        registry.register(AnalyzeCriticalPathTool(query_tool=trace_tool))
        registry.register(SearchRunbooksTool(retriever=self.retriever))
        registry.register(GetServiceDependenciesTool(graph=scenario.mock_topology))
        return registry

    def evaluate_scenario(self, scenario: FailureScenario) -> ScenarioResult:
        registry = self._build_scenario_registry(scenario)
        agent = ReActInvestigationAgent(tool_registry=registry, planner=self.planner)

        steps = list(
            agent.investigate(
                incident_id=scenario.incident_id,
                trace_id=scenario.trace_id,
                service_name=scenario.entry_service,
                error_message=scenario.error_message,
            )
        )

        called_tools = [
            s.tool_name for s in steps if s.step_type == AgentStepType.ACTION and s.tool_name
        ]
        expected_set = set(scenario.expected_tools)
        called_set = set(called_tools)

        tool_precision = (
            len(called_set & expected_set) / len(called_tools)
            if called_tools
            else 0.0
        )
        tool_recall = (
            len(called_set & expected_set) / len(expected_set)
            if expected_set
            else 1.0
        )

        conclusion_steps = [
            s.content for s in steps if s.step_type == AgentStepType.CONCLUSION
        ]
        conclusion_text = conclusion_steps[-1] if conclusion_steps else ""
        conclusion_lower = conclusion_text.lower()

        root_cause_matched = (
            scenario.expected_root_cause_service.lower() in conclusion_lower
        )

        if scenario.expected_keywords_in_conclusion:
            matched_kw = sum(
                1
                for kw in scenario.expected_keywords_in_conclusion
                if kw.lower() in conclusion_lower
            )
            keyword_coverage = matched_kw / len(scenario.expected_keywords_in_conclusion)
        else:
            keyword_coverage = 1.0

        runbook_matched = True
        if scenario.expected_runbook_match:
            runbook_obs = [
                s.tool_output_json
                for s in steps
                if s.step_type == AgentStepType.OBSERVATION
                and s.tool_name == "search_runbooks"
            ]
            combined_obs = " ".join(runbook_obs).lower()
            runbook_matched = scenario.expected_runbook_match.lower() in combined_obs

        failure_reasons: List[str] = []
        if not root_cause_matched:
            failure_reasons.append(
                f"Expected root cause '{scenario.expected_root_cause_service}' missing from conclusion"
            )
        if tool_recall < 1.0:
            missing = sorted(expected_set - called_set)
            failure_reasons.append(f"Missing expected tools: {missing}")
        if keyword_coverage < 1.0:
            failure_reasons.append(f"Keyword coverage below 1.0 ({keyword_coverage:.2f})")
        if not runbook_matched:
            failure_reasons.append(
                f"Expected runbook '{scenario.expected_runbook_match}' not retrieved"
            )

        passed = len(failure_reasons) == 0

        return ScenarioResult(
            scenario_id=scenario.scenario_id,
            passed=passed,
            tool_precision=round(tool_precision, 4),
            tool_recall=round(tool_recall, 4),
            root_cause_matched=root_cause_matched,
            keyword_coverage=round(keyword_coverage, 4),
            runbook_matched=runbook_matched,
            steps_taken=len(steps),
            conclusion_preview=conclusion_text[:240],
            failure_reasons=failure_reasons,
        )

    def run_suite(
        self, scenarios: Optional[List[FailureScenario]] = None
    ) -> EvalReport:
        suite = scenarios if scenarios is not None else load_default_benchmark_scenarios()
        results = [self.evaluate_scenario(sc) for sc in suite]
        total = len(results)

        if total == 0:
            return EvalReport(
                total_scenarios=0,
                passed_scenarios=0,
                pass_rate=0.0,
                avg_tool_precision=0.0,
                avg_tool_recall=0.0,
                root_cause_accuracy=0.0,
                results=[],
            )

        passed_count = sum(1 for r in results if r.passed)
        return EvalReport(
            total_scenarios=total,
            passed_scenarios=passed_count,
            pass_rate=round(passed_count / total, 4),
            avg_tool_precision=round(sum(r.tool_precision for r in results) / total, 4),
            avg_tool_recall=round(sum(r.tool_recall for r in results) / total, 4),
            root_cause_accuracy=round(
                sum(1 for r in results if r.root_cause_matched) / total, 4
            ),
            results=results,
        )

    @staticmethod
    def passes_thresholds(
        report: EvalReport,
        min_pass_rate: float = 1.0,
        min_root_cause_accuracy: float = 1.0,
        min_tool_recall: float = 0.9,
    ) -> bool:
        return (
            report.pass_rate >= min_pass_rate
            and report.root_cause_accuracy >= min_root_cause_accuracy
            and report.avg_tool_recall >= min_tool_recall
        )
