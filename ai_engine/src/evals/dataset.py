from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class FailureScenario(BaseModel):
    """Single golden benchmark incident scenario for evaluating the AI agent."""

    scenario_id: str
    title: str
    incident_id: str
    trace_id: str
    entry_service: str
    error_message: str
    mock_spans: List[Dict[str, Any]]
    mock_topology: Dict[str, Dict[str, List[str]]]
    expected_root_cause_service: str
    expected_tools: List[str]
    expected_keywords_in_conclusion: List[str] = Field(default_factory=list)
    expected_runbook_match: Optional[str] = None


class ScenarioResult(BaseModel):
    """Evaluation scores for a single benchmark scenario."""

    scenario_id: str
    passed: bool
    tool_precision: float
    tool_recall: float
    root_cause_matched: bool
    keyword_coverage: float
    runbook_matched: bool
    steps_taken: int
    conclusion_preview: str
    failure_reasons: List[str] = Field(default_factory=list)


class EvalReport(BaseModel):
    """Aggregate evaluation report across the entire benchmark suite."""

    total_scenarios: int
    passed_scenarios: int
    pass_rate: float
    avg_tool_precision: float
    avg_tool_recall: float
    root_cause_accuracy: float
    results: List[ScenarioResult]


def load_default_benchmark_scenarios() -> List[FailureScenario]:
    """Returns curated distributed-system incident scenarios for offline evaluation."""
    return [
        FailureScenario(
            scenario_id="eval-pgw-timeout-01",
            title="Payment Gateway Upstream 503 Timeout",
            incident_id="inc-eval-01",
            trace_id="trace-eval-pgw-01",
            entry_service="api-gateway",
            error_message="HTTP 504 Gateway Timeout on POST /api/v1/checkout",
            mock_spans=[
                {
                    "span_id": "sp-101",
                    "parent_span_id": None,
                    "service_name": "api-gateway",
                    "operation_name": "POST /api/v1/checkout",
                    "duration_ms": 3250,
                    "status_code": "504",
                    "error": True,
                    "error_message": "Upstream timeout calling order-service",
                },
                {
                    "span_id": "sp-102",
                    "parent_span_id": "sp-101",
                    "service_name": "order-service",
                    "operation_name": "OrderController.checkout",
                    "duration_ms": 3180,
                    "status_code": "500",
                    "error": True,
                    "error_message": "payment-gateway downstream 503 timeout",
                },
                {
                    "span_id": "sp-103",
                    "parent_span_id": "sp-102",
                    "service_name": "payment-gateway",
                    "operation_name": "StripeAdapter.chargeCard",
                    "duration_ms": 3100,
                    "status_code": "503",
                    "error": True,
                    "error_message": "Socket read timeout after 3000ms to payment processor",
                },
            ],
            mock_topology={
                "api-gateway": {"upstream": ["web-client"], "downstream": ["order-service"]},
                "order-service": {"upstream": ["api-gateway"], "downstream": ["payment-gateway"]},
                "payment-gateway": {"upstream": ["order-service"], "downstream": ["stripe-api"]},
            },
            expected_root_cause_service="payment-gateway",
            expected_tools=[
                "query_trace_spans",
                "analyze_critical_path",
                "get_service_dependencies",
                "search_runbooks",
            ],
            expected_keywords_in_conclusion=["payment-gateway", "timeout", "Recommended Action"],
            expected_runbook_match="Payment Gateway Timeout",
        ),
        FailureScenario(
            scenario_id="eval-db-pool-02",
            title="Order Service HikariPool Exhaustion",
            incident_id="inc-eval-02",
            trace_id="trace-eval-db-02",
            entry_service="api-gateway",
            error_message="Checkout failing with SQLTransientConnectionException",
            mock_spans=[
                {
                    "span_id": "sp-201",
                    "parent_span_id": None,
                    "service_name": "api-gateway",
                    "operation_name": "POST /api/v1/orders",
                    "duration_ms": 5040,
                    "status_code": "500",
                    "error": True,
                    "error_message": "Internal error in order-service",
                },
                {
                    "span_id": "sp-202",
                    "parent_span_id": "sp-201",
                    "service_name": "order-service",
                    "operation_name": "OrderRepository.saveOrder",
                    "duration_ms": 5010,
                    "status_code": "500",
                    "error": True,
                    "error_message": "HikariPool-1 - Connection is not available, request timed out after 5000ms",
                },
            ],
            mock_topology={
                "api-gateway": {"upstream": ["mobile-app"], "downstream": ["order-service"]},
                "order-service": {"upstream": ["api-gateway"], "downstream": ["postgres-primary"]},
            },
            expected_root_cause_service="order-service",
            expected_tools=[
                "query_trace_spans",
                "analyze_critical_path",
                "get_service_dependencies",
                "search_runbooks",
            ],
            expected_keywords_in_conclusion=["order-service", "HikariPool", "postgres-primary"],
            expected_runbook_match="PostgreSQL Connection Pool",
        ),
        FailureScenario(
            scenario_id="eval-cache-miss-storm-03",
            title="Inventory Service Latency Spike Without Exact Runbook",
            incident_id="inc-eval-03",
            trace_id="trace-eval-inv-03",
            entry_service="api-gateway",
            error_message="High latency in inventory stock check",
            mock_spans=[
                {
                    "span_id": "sp-301",
                    "parent_span_id": None,
                    "service_name": "api-gateway",
                    "operation_name": "GET /api/v1/inventory/sku-42",
                    "duration_ms": 1820,
                    "status_code": "200",
                    "error": False,
                    "error_message": "",
                },
                {
                    "span_id": "sp-302",
                    "parent_span_id": "sp-301",
                    "service_name": "inventory-service",
                    "operation_name": "InventoryCache.lookup",
                    "duration_ms": 1790,
                    "status_code": "500",
                    "error": True,
                    "error_message": "Redis cluster read timeout causing DB fallback",
                },
            ],
            mock_topology={
                "api-gateway": {"upstream": ["web-client"], "downstream": ["inventory-service"]},
                "inventory-service": {"upstream": ["api-gateway"], "downstream": ["redis-cluster", "inventory-db"]},
            },
            expected_root_cause_service="inventory-service",
            expected_tools=[
                "query_trace_spans",
                "analyze_critical_path",
                "get_service_dependencies",
                "search_runbooks",
            ],
            expected_keywords_in_conclusion=["inventory-service", "Redis", "Blast Radius"],
            expected_runbook_match=None,
        ),
    ]
