"""
RAG Runbook Retriever.
Indexes markdown runbooks on startup and provides top-k semantic search.
"""
from pathlib import Path
from typing import List, Optional

from ai_engine.src.rag.chunker import DocumentChunk, MarkdownRunbookChunker
from ai_engine.src.rag.vector_store import InMemoryVectorStore, SearchResult


class RunbookRetriever:

    def __init__(self, runbooks_dir: Optional[Path] = None):
        self.chunker = MarkdownRunbookChunker()
        self.vector_store = InMemoryVectorStore()

        if runbooks_dir is None:
            runbooks_dir = (
                Path(__file__).resolve().parent.parent.parent / "data" / "runbooks"
            )

        self.runbooks_dir = runbooks_dir
        self.load_and_index()

    def load_and_index(self) -> int:
        """Loads and indexes all .md files in the runbooks directory."""
        if not self.runbooks_dir.exists():
            return 0

        chunks = self.chunker.chunk_directory(self.runbooks_dir)
        self.vector_store.add_chunks(chunks)
        print(
            f"[+] RAG: Indexed {len(chunks)} chunks from {self.runbooks_dir} into vector store."
        )
        return len(chunks)

    def search(
        self,
        query: str,
        top_k: int = 3,
        service_filter: Optional[str] = None,
        min_score: float = 0.05,
    ) -> List[SearchResult]:
        return self.vector_store.search(
            query=query,
            top_k=top_k,
            service_filter=service_filter,
            min_score=min_score,
        )