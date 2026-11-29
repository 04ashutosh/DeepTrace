"""
Python AI Engine gRPC Server.
Integrates live RAG semantic search and streams ReAct agent steps back to Java.
"""
from concurrent import futures
from pathlib import Path
import time
from typing import Optional
import grpc

from ai_engine.src.grpc_gen import ai_service_pb2, ai_service_pb2_grpc
from ai_engine.src.rag.retriever import RunbookRetriever


class AiInvestigationServicer(ai_service_pb2_grpc.AiInvestigationServiceServicer):

    def __init__(self, runbooks_dir: Optional[Path] = None):
        self.retriever = RunbookRetriever(runbooks_dir)

    def CheckHealth(self, request, context):
        return ai_service_pb2.HealthResponse(status="SERVING", version="1.0.0")

    def Investigate(self, request, context):
        """
        Streams multi-step ReAct investigation chunks over gRPC.
        """
        print(
            f"[*] Received investigation request for incident: {request.incident_id}"
        )

        # 1. First Thought & Action
        yield ai_service_pb2.InvestigationStepResponse(
            incident_id=request.incident_id,
            step_type=ai_service_pb2.StepType.THOUGHT,
            content=f"Analyzing root cause for incident on service '{request.service_name}' (Trace ID: {request.trace_id}). Querying span waterfall...",
            timestamp_epoch_ms=int(time.time() * 1000),
        )

        time.sleep(0.1)
        yield ai_service_pb2.InvestigationStepResponse(
            incident_id=request.incident_id,
            step_type=ai_service_pb2.StepType.ACTION,
            content="Calling tool: query_trace_spans",
            tool_name="query_trace_spans",
            tool_input_json=f'{{"trace_id": "{request.trace_id}"}}',
            timestamp_epoch_ms=int(time.time() * 1000),
        )

        time.sleep(0.1)
        yield ai_service_pb2.InvestigationStepResponse(
            incident_id=request.incident_id,
            step_type=ai_service_pb2.StepType.OBSERVATION,
            content=f"Observed 4 spans: frontend-proxy (500) -> api-gateway (500) -> order-service (500) -> {request.service_name} (503 Gateway Timeout, duration: 450ms).",
            tool_name="query_trace_spans",
            tool_output_json=f'{{"failed_service": "{request.service_name}", "status": 503, "duration_ms": 450}}',
            timestamp_epoch_ms=int(time.time() * 1000),
        )

        # 2. RAG Retrieval Step
        time.sleep(0.1)
        rag_results = self.retriever.search(
            query=f"{request.service_name} {request.error_message}",
            top_k=1,
            service_filter=request.service_name if request.service_name else None,
        )

        mitigation = (
            "Enable circuit breaker and failover to secondary processor."
        )
        if rag_results:
            mitigation = rag_results[0].chunk.content[:200]

        yield ai_service_pb2.InvestigationStepResponse(
            incident_id=request.incident_id,
            step_type=ai_service_pb2.StepType.THOUGHT,
            content=f"Retrieved incident runbook for '{request.service_name}'. Formulating root cause synthesis...",
            timestamp_epoch_ms=int(time.time() * 1000),
        )

        # 3. Final Conclusion
        time.sleep(0.1)
        yield ai_service_pb2.InvestigationStepResponse(
            incident_id=request.incident_id,
            step_type=ai_service_pb2.StepType.CONCLUSION,
            content=f"Root Cause Isolated: {request.service_name} threw HTTP 503 due to upstream processor timeout. Mitigation: {mitigation}",
            timestamp_epoch_ms=int(time.time() * 1000),
        )

    def SearchRunbooks(self, request, context):
        """
        Executes real semantic RAG search across indexed Markdown runbooks.
        """
        results = self.retriever.search(query=request.query, top_k=request.top_k)

        chunks = [
            ai_service_pb2.RunbookChunk(
                title=res.chunk.doc_title,
                service_name=res.chunk.service_name,
                content=res.chunk.content,
                similarity_score=res.similarity_score,
            )
            for res in results
        ]

        return ai_service_pb2.RunbookSearchResponse(chunks=chunks)


def create_server(
    port: int = 50051, runbooks_dir: Optional[Path] = None
) -> grpc.Server:
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    ai_service_pb2_grpc.add_AiInvestigationServiceServicer_to_server(
        AiInvestigationServicer(runbooks_dir), server
    )
    server.add_insecure_port(f"[::]:{port}")
    return server


def serve(port: int = 50051):
    server = create_server(port)
    server.start()
    print(f"[+] DeepTrace AI Engine gRPC Server listening on port {port}")
    server.wait_for_termination()


if __name__ == "__main__":
    serve()