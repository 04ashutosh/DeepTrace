import { ServiceDependency } from '../types/observability';

interface TopologyPanelProps {
  dependencies: ServiceDependency[];
  highlightService?: string;
}

export function TopologyPanel({ dependencies, highlightService }: TopologyPanelProps) {
  return (
    <section className="panel">
      <div className="panel-header">
        <h2 className="panel-title">Service Dependency Topology</h2>
        <span className="mono" style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>
          {dependencies.length} edges
        </span>
      </div>

      <div className="topology-list">
        {dependencies.map((dep) => {
          const errorRate = dep.callCount > 0 ? (dep.errorCount / dep.callCount) * 100 : 0;
          const isBottleneck = errorRate >= 5 || dep.p95LatencyMs >= 500;
          const isHighlighted =
            highlightService &&
            (dep.callerService === highlightService || dep.calleeService === highlightService);

          return (
            <div
              key={`${dep.callerService}-${dep.calleeService}`}
              className={`topology-edge ${isBottleneck ? 'bottleneck' : ''}`}
              style={isHighlighted ? { borderColor: 'var(--accent-blue)' } : undefined}
            >
              <div>
                <div className="mono" style={{ fontWeight: 600 }}>
                  {dep.callerService} → {dep.calleeService}
                </div>
                <div className="topology-metrics mono">
                  <span>{dep.callCount.toLocaleString()} calls</span>
                  <span>err: {errorRate.toFixed(1)}%</span>
                  <span>p95: {dep.p95LatencyMs.toFixed(0)}ms</span>
                </div>
              </div>

              <span className={`badge ${isBottleneck ? 'badge-critical' : 'badge-ok'}`}>
                {isBottleneck ? 'Bottleneck' : 'Healthy'}
              </span>
            </div>
          );
        })}
      </div>
    </section>
  );
}
