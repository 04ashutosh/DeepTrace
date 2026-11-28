from ai_engine.src.rag.chunker import DocumentChunk
from ai_engine.src.rag.vector_store import InMemoryVectorStore


def test_vector_store_indexing_and_retrieval():
    store = InMemoryVectorStore()

    chunk1 = DocumentChunk(
        chunk_id="c1",
        doc_title="Payment Gateway Runbook",
        service_name="payment-gateway",
        section_title="Mitigation Steps",
        content="Enable circuit breaker and trip fallback to secondary processor when 503 errors occur.",
    )

    chunk2 = DocumentChunk(
        chunk_id="c2",
        doc_title="Postgres Runbook",
        service_name="order-service",
        section_title="Connection Pool",
        content="Kill idle in transaction connections and scale HikariCP pool size.",
    )

    store.add_chunks([chunk1, chunk2])
    assert store.count() == 2

    # Query matching chunk 1
    results = store.search("payment gateway 503 timeout", top_k=1)
    assert len(results) == 1
    assert results[0].chunk.service_name == "payment-gateway"
    assert "circuit breaker" in results[0].chunk.content
    assert results[0].similarity_score > 0.1


def test_vector_store_service_filtering():
    store = InMemoryVectorStore()

    chunk1 = DocumentChunk(
        chunk_id="c1",
        doc_title="Payment Runbook",
        service_name="payment-gateway",
        section_title="Mitigation",
        content="Restart payment gateway proxy pod.",
    )

    chunk2 = DocumentChunk(
        chunk_id="c2",
        doc_title="Order Runbook",
        service_name="order-service",
        section_title="Mitigation",
        content="Restart order service pod.",
    )

    store.add_chunks([chunk1, chunk2])

    # Search with service_filter='order-service'
    results = store.search("restart pod", service_filter="order-service")
    assert len(results) == 1
    assert results[0].chunk.service_name == "order-service"