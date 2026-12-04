import json
import pytest
from ai_engine.src.agent.tools import (
    ToolRegistry,
    QueryTraceSpansTool,
    AnalyzeCriticalPathTool,
    SearchRunbooksTool,
    GetServiceDependenciesTool,
    create_default_tool_registry,
)
from ai_engine.src.rag.retriever import RunbookRetriever


def test_tool_registry_registration():
    registry = create_default_tool_registry()
    tools = registry.list_tools()
    assert len(tools) == 4
    tool_names = {t["name"] for t in tools}
    assert "query_trace_spans" in tool_names
    assert "analyze_critical_path" in tool_names
    assert "search_runbooks" in tool_names
    assert "get_service_dependencies" in tool_names


def test_query_trace_spans_execution():
    tool = QueryTraceSpansTool()
    raw = tool.execute(trace_id="test-trace-101")
    data = json.loads(raw)
    assert data["trace_id"] == "test-trace-101"
    assert data["span_count"] > 0
    assert any("payment-service" in s["service_name"] for s in data["spans"])


def test_analyze_critical_path_execution():
    tool = AnalyzeCriticalPathTool()
    raw = tool.execute(trace_id="test-trace-101")
    data = json.loads(raw)
    assert data["trace_id"] == "test-trace-101"
    assert data["bottleneck_service"] == "api-gateway"
    assert data["failure_origin_service"] == "payment-service"


def test_search_runbooks_tool():
    retriever = RunbookRetriever()
    tool = SearchRunbooksTool(retriever=retriever)
    raw = tool.execute(query="payment gateway timeout circuit breaker", service="payment-gateway")
    data = json.loads(raw)
    assert data["found"] > 0
    assert "Payment Gateway Timeout" in data["top_match_document"]


def test_get_service_dependencies_tool():
    tool = GetServiceDependenciesTool()
    raw = tool.execute(service_name="order-service")
    data = json.loads(raw)
    assert data["service_name"] == "order-service"
    assert "payment-service" in data["downstream_dependencies"]
    assert "api-gateway" in data["upstream_callers"]