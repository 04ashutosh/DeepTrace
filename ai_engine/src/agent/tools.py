import json
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
from ..rag.retriever import RunbookRetriever


class Tool(ABC):
    """Abstract base class for investigation tools called by the ReAct agent."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Unique identifier of the tool."""
        pass

    @property
    @abstractmethod
    def description(self) -> str:
        """Clear description of what the tool does and when to call it."""
        pass

    @property
    @abstractmethod
    def parameters_schema(self) -> Dict[str, Any]:
        """JSON Schema format describing tool input parameters."""
        pass

    @abstractmethod
    def execute(self, **kwargs) -> str:
        """Executes the tool and returns an observation string."""
        pass


class QueryTraceSpansTool(Tool):
    """Inspects spans within a distributed trace."""

    def __init__(self, trace_store: Optional[Dict[str, List[Dict[str, Any]]]] = None):
        self.trace_store = trace_store or {}

    @property
    def name(self) -> str:
        return "query_trace_spans"

    @property
    def description(self) -> str:
        return "Retrieves distributed spans for a trace_id including service, duration, status, and error logs."

    @property
    def parameters_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "trace_id": {
                    "type": "string",
                    "description": "The unique distributed trace identifier (e.g. 'trace-pgw-9901')."
                }
            },
            "required": ["trace_id"]
        }

    def execute(self, trace_id: str, **kwargs) -> str:
        if trace_id in self.trace_store:
            spans = self.trace_store[trace_id]
        else:
            # Deterministic mock spans for offline simulation and fallback
            spans = [
                {
                    "span_id": f"{trace_id}-root",
                    "parent_span_id": None,
                    "service_name": "api-gateway",
                    "operation_name": "POST /api/v1/checkout",
                    "duration_ms": 3200,
                    "status_code": "504_GATEWAY_TIMEOUT",
                    "error": True,
                    "error_message": "Upstream service timeout: order-service"
                },
                {
                    "span_id": f"{trace_id}-s1",
                    "parent_span_id": f"{trace_id}-root",
                    "service_name": "order-service",
                    "operation_name": "OrderController.processOrder",
                    "duration_ms": 3150,
                    "status_code": "504_GATEWAY_TIMEOUT",
                    "error": True,
                    "error_message": "Call to payment-service exceeded 3000ms deadline"
                },
                {
                    "span_id": f"{trace_id}-s2",
                    "parent_span_id": f"{trace_id}-s1",
                    "service_name": "payment-service",
                    "operation_name": "StripeClient.charge",
                    "duration_ms": 3050,
                    "status_code": "TIMEOUT",
                    "error": True,
                    "error_message": "Read timed out connecting to api.stripe.com"
                }
            ]
        return json.dumps({"trace_id": trace_id, "span_count": len(spans), "spans": spans}, indent=2)


class AnalyzeCriticalPathTool(Tool):
    """Analyzes the critical path and bottlenecks of a trace."""

    def __init__(self, query_tool: Optional[QueryTraceSpansTool] = None):
        self.query_tool = query_tool or QueryTraceSpansTool()

    @property
    def name(self) -> str:
        return "analyze_critical_path"

    @property
    def description(self) -> str:
        return "Calculates the critical latency path and identifies the root bottleneck span in a distributed trace."

    @property
    def parameters_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "trace_id": {
                    "type": "string",
                    "description": "Trace identifier to compute the critical path for."
                }
            },
            "required": ["trace_id"]
        }

    def execute(self, trace_id: str, **kwargs) -> str:
        spans_json = self.query_tool.execute(trace_id=trace_id)
        data = json.loads(spans_json)
        spans = data.get("spans", [])

        if not spans:
            return json.dumps({"trace_id": trace_id, "error": "No spans found for trace"})

        # Identify deepest failing span with highest latency
        error_spans = [s for s in spans if s.get("error")]
        bottleneck = max(spans, key=lambda s: s.get("duration_ms", 0))
        root_cause_candidate = error_spans[-1] if error_spans else bottleneck

        return json.dumps({
            "trace_id": trace_id,
            "total_trace_duration_ms": max(s.get("duration_ms", 0) for s in spans),
            "bottleneck_service": bottleneck.get("service_name"),
            "bottleneck_duration_ms": bottleneck.get("duration_ms"),
            "failure_origin_service": root_cause_candidate.get("service_name"),
            "failure_operation": root_cause_candidate.get("operation_name"),
            "failure_error": root_cause_candidate.get("error_message")
        }, indent=2)


class SearchRunbooksTool(Tool):
    """Searches indexed SRE runbooks using semantic vector search."""

    def __init__(self, retriever: Optional[RunbookRetriever] = None):
        self.retriever = retriever or RunbookRetriever()

    @property
    def name(self) -> str:
        return "search_runbooks"

    @property
    def description(self) -> str:
        return "Searches internal SRE operational runbooks and mitigation steps for relevant error symptoms or service names."

    @property
    def parameters_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Keywords or symptoms describing the error (e.g. 'payment gateway timeout circuit breaker')."
                },
                "service": {
                    "type": "string",
                    "description": "Optional service name to filter runbooks (e.g. 'payment-service')."
                }
            },
            "required": ["query"]
        }

    def execute(self, query: str, service: Optional[str] = None, **kwargs) -> str:
        results = self.retriever.search(query=query, service_filter=service, top_k=3)
        if not results and service:
            # Fall back to unfiltered search if exact service tag yields no matches
            results = self.retriever.search(query=query, service_filter=None, top_k=3)
        if not results:
            return json.dumps({"query": query, "found": 0, "results": []})

        summaries = []
        for r in results:
            summaries.append({
                "runbook": r.chunk.doc_title,
                "service": r.chunk.service_name,
                "section": r.chunk.section_title,
                "score": round(r.similarity_score, 4),
                "remediation_snippet": r.chunk.content[:400]
            })

        return json.dumps({
            "query": query,
            "found": len(summaries),
            "top_match_document": summaries[0]["runbook"],
            "results": summaries
        }, indent=2)


class GetServiceDependenciesTool(Tool):
    """Queries the upstream and downstream dependency graph of a service."""

    def __init__(self, graph: Optional[Dict[str, Dict[str, List[str]]]] = None):
        self.graph = graph or {
            "api-gateway": {
                "upstream": ["external-clients"],
                "downstream": ["order-service", "auth-service"]
            },
            "order-service": {
                "upstream": ["api-gateway"],
                "downstream": ["payment-service", "inventory-service", "orders-db"]
            },
            "payment-service": {
                "upstream": ["order-service"],
                "downstream": ["stripe-api", "payment-db"]
            },
            "inventory-service": {
                "upstream": ["order-service"],
                "downstream": ["inventory-db"]
            }
        }

    @property
    def name(self) -> str:
        return "get_service_dependencies"

    @property
    def description(self) -> str:
        return "Retrieves upstream callers and downstream dependencies of a microservice to map blast radius."

    @property
    def parameters_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "service_name": {
                    "type": "string",
                    "description": "The service name to query topology for (e.g. 'payment-service')."
                }
            },
            "required": ["service_name"]
        }

    def execute(self, service_name: str, **kwargs) -> str:
        info = self.graph.get(service_name, {
            "upstream": ["unknown"],
            "downstream": ["unknown"]
        })
        return json.dumps({
            "service_name": service_name,
            "upstream_callers": info.get("upstream", []),
            "downstream_dependencies": info.get("downstream", [])
        }, indent=2)


class ToolRegistry:
    """Manages available tools for the ReAct investigation agent."""

    def __init__(self):
        self._tools: Dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        self._tools[tool.name] = tool

    def get(self, name: str) -> Optional[Tool]:
        return self._tools.get(name)

    def list_tools(self) -> List[Dict[str, Any]]:
        return [
            {
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.parameters_schema
            }
            for tool in self._tools.values()
        ]


def create_default_tool_registry(retriever: Optional[RunbookRetriever] = None) -> ToolRegistry:
    """Factory creating a standard registry with all 4 investigation tools."""
    registry = ToolRegistry()
    trace_tool = QueryTraceSpansTool()
    registry.register(trace_tool)
    registry.register(AnalyzeCriticalPathTool(query_tool=trace_tool))
    registry.register(SearchRunbooksTool(retriever=retriever))
    registry.register(GetServiceDependenciesTool())
    return registry