"""
In-Memory Vector Store for Incident Runbooks.
Performs vectorized matrix multiplication for cosine similarity search with metadata filtering.
"""
from dataclasses import dataclass
from typing import List, Optional
import numpy as np

from ai_engine.src.rag.chunker import DocumentChunk
from ai_engine.src.rag.embeddings import BaseEmbeddingEngine, LocalDenseEmbedder


@dataclass
class SearchResult:
    chunk: DocumentChunk
    similarity_score: float


class InMemoryVectorStore:

    def __init__(self, embedder: Optional[BaseEmbeddingEngine] = None):
        self.embedder = embedder or LocalDenseEmbedder()
        self.chunks: List[DocumentChunk] = []
        self.vectors: Optional[np.ndarray] = None

    def add_chunks(self, chunks: List[DocumentChunk]) -> None:
        if not chunks:
            return

        texts = [f"{c.doc_title} {c.section_title} {c.content}" for c in chunks]
        new_vectors = self.embedder.embed_batch(texts)

        if self.vectors is None:
            self.vectors = new_vectors
        else:
            self.vectors = np.vstack([self.vectors, new_vectors])

        self.chunks.extend(chunks)

    def search(
        self,
        query: str,
        top_k: int = 3,
        service_filter: Optional[str] = None,
        min_score: float = 0.05,
    ) -> List[SearchResult]:
        if not self.chunks or self.vectors is None:
            return []

        query_vector = self.embedder.embed_text(query)

        # Vectorized cosine similarity: dot product of query with all indexed vectors
        scores = np.dot(self.vectors, query_vector)

        # Apply service filtering if specified
        valid_indices = []
        for idx, chunk in enumerate(self.chunks):
            if service_filter and chunk.service_name != service_filter:
                continue
            if scores[idx] >= min_score:
                valid_indices.append(idx)

        if not valid_indices:
            return []

        # Sort filtered indices by score descending
        sorted_indices = sorted(valid_indices, key=lambda i: scores[i], reverse=True)[
            :top_k
        ]

        results = [
            SearchResult(
                chunk=self.chunks[i], similarity_score=float(round(scores[i], 4))
            )
            for i in sorted_indices
        ]

        return results

    def count(self) -> int:
        return len(self.chunks)