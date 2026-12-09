"""
Python AI Engine gRPC Server.
Integrates live RAG semantic search and streams ReAct agent steps back to Java.
"""
from concurrent import futures
from pathlib import Path
from typing import Optional
import grpc

from ai_engine.src.agent.llm_planner import create_default_planner
from ai_engine.src.agent.react_agent import ReActInvestigationAgent
from ai_engine.src.agent.tools import create_default_tool_registry
from ai_engine.src.grpc_gen import ai_service_pb2, ai_service_pb2_grpc
from ai_engine.src.rag.retriever import RunbookRetriever


class AiInvestigationServicer(ai_service_pb2_grpc.AiInvestigationServiceServicer):

    def __init__(self, runbooks_dir: Optional[Path] = None):
        self.retriever = RunbookRetriever(runbooks_dir)
        self.tool_registry = create_default_tool_registry(retriever=self.retriever)
        self.agent = ReActInvestigationAgent(
            tool_registry=self.tool_registry,
            planner=create_default_planner(),
        )

    def CheckHealth(self, request, context):
        return ai_service_pb2.HealthResponse(status="SERVING", version="1.0.0")

    def Investigate(self, request, context):
        """
        Streams multi-step ReAct investigation chunks over gRPC.
        """
        print(
            f"[*] Starting ReAct investigation for incident: {request.incident_id}"
        )

        for step in self.agent.investigate(
            incident_id=request.incident_id,
            trace_id=request.trace_id,
            service_name=request.service_name,
            error_message=request.error_message,
        ):
            yield ai_service_pb2.InvestigationStepResponse(
                incident_id=step.incident_id,
                step_type=ai_service_pb2.StepType.Value(step.step_type.value),
                content=step.content,
                tool_name=step.tool_name,
                tool_input_json=step.tool_input_json,
                tool_output_json=step.tool_output_json,
                timestamp_epoch_ms=step.timestamp_epoch_ms,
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
