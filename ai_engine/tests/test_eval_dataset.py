from ai_engine.src.evals.dataset import load_default_benchmark_scenarios


def test_load_default_benchmark_scenarios():
    scenarios = load_default_benchmark_scenarios()
    assert len(scenarios) == 3

    ids = {s.scenario_id for s in scenarios}
    assert "eval-pgw-timeout-01" in ids
    assert "eval-db-pool-02" in ids
    assert "eval-cache-miss-storm-03" in ids

    for scenario in scenarios:
        assert len(scenario.mock_spans) >= 2
        assert scenario.expected_root_cause_service in scenario.mock_topology
        assert "query_trace_spans" in scenario.expected_tools
