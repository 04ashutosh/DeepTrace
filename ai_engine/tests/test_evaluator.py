from typing import Any, Dict, List

from ai_engine.src.agent.react_agent import BasePlanner, PlannerDecision
from ai_engine.src.evals.evaluator import AgentEvaluator


def test_agent_evaluator_benchmark_suite_passes():
    evaluator = AgentEvaluator()
    report = evaluator.run_suite()

    assert report.total_scenarios == 3
    assert report.passed_scenarios == 3
    assert report.pass_rate == 1.0
    assert report.root_cause_accuracy == 1.0
    assert report.avg_tool_precision == 1.0
    assert report.avg_tool_recall == 1.0
    assert evaluator.passes_thresholds(report)


def test_agent_evaluator_detects_degraded_planner():
    class BlindPlanner(BasePlanner):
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
                thought="Skipping all diagnostic tools.",
                final_conclusion="Unable to determine service failure.",
            )

    evaluator = AgentEvaluator(planner=BlindPlanner())
    report = evaluator.run_suite()

    assert report.passed_scenarios == 0
    assert report.pass_rate == 0.0
    assert report.avg_tool_recall == 0.0
    assert not evaluator.passes_thresholds(report)
    assert all(len(r.failure_reasons) > 0 for r in report.results)
