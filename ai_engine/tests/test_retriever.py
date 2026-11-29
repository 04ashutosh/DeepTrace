from ai_engine.src.rag.retriever import RunbookRetriever


def test_retriever_indexing_and_search():
    retriever = RunbookRetriever()
    assert retriever.vector_store.count() >= 2

    # Query matching payment gateway runbook
    results = retriever.search("payment gateway upstream timeout 503", top_k=2)
    assert len(results) > 0
    top_match = results[0]
    assert top_match.chunk.service_name == "payment-gateway"
    assert any("circuit breaker" in r.chunk.content.lower() for r in results)

    # Query matching PostgreSQL connection pool runbook
    db_results = retriever.search(
        "HikariPool connection timeout postgres", top_k=2
    )
    assert len(db_results) > 0
    assert any("order-service" == r.chunk.service_name for r in db_results)
