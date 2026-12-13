import { useState } from 'react';
import { SpanNode, TraceTree } from '../types/observability';

interface FlatSpan {
  node: SpanNode;
  depth: number;
  offsetPct: number;
  widthPct: number;
}

function flattenTrace(tree: TraceTree): FlatSpan[] {
  const result: FlatSpan[] = [];
  const totalMs = Math.max(tree.totalDurationMs, 1);

  const rootTimes = tree.rootSpans.map((s) => Date.parse(s.startTime)).filter((n) => !Number.isNaN(n));
  const traceStartMs = rootTimes.length > 0 ? Math.min(...rootTimes) : 0;

  function visit(node: SpanNode, depth: number) {
    const startMs = Date.parse(node.startTime);
    const relativeOffset = Number.isNaN(startMs) ? 0 : Math.max(0, startMs - traceStartMs);
    const offsetPct = Math.min(95, (relativeOffset / totalMs) * 100);
    const widthPct = Math.max(2, Math.min(100 - offsetPct, (node.durationMs / totalMs) * 100));

    result.push({ node, depth, offsetPct, widthPct });
    for (const child of node.children ?? []) {
      visit(child, depth + 1);
    }
  }

  for (const root of tree.rootSpans) {
    visit(root, 0);
  }
  return result;
}

interface TraceWaterfallProps {
  trace: TraceTree | null;
}

export function TraceWaterfall({ trace }: TraceWaterfallProps) {
  const [selectedSpan, setSelectedSpan] = useState<SpanNode | null>(null);

  if (!trace) {
    return (
      <section className="panel">
        <div className="panel-header">
          <h2 className="panel-title">Distributed Trace Waterfall</h2>
        </div>
        <p style={{ color: 'var(--text-secondary)', fontSize: '0.85rem' }}>
          Select an incident to inspect its trace span timeline.
        </p>
      </section>
    );
  }

  const flatSpans = flattenTrace(trace);
  const activeSpan = selectedSpan?.traceId === trace.traceId ? selectedSpan : flatSpans[0]?.node ?? null;

  return (
    <section className="panel">
      <div className="panel-header">
        <h2 className="panel-title">Distributed Trace Waterfall</h2>
        <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
          <span className="mono" style={{ fontSize: '0.76rem', color: 'var(--text-secondary)' }}>
            {trace.traceId} · {trace.spanCount} spans · {trace.totalDurationMs}ms
          </span>
          {trace.rootCauseService && (
            <span className="badge badge-critical">Root: {trace.rootCauseService}</span>
          )}
        </div>
      </div>

      <div className="waterfall-list">
        {flatSpans.map(({ node, depth, offsetPct, widthPct }) => {
          const isSelected = activeSpan?.spanId === node.spanId;
          const isError = node.statusCode >= 500 || Boolean(node.errorMessage);
          const barClass = isError
            ? 'waterfall-bar error-span'
            : node.isCriticalPath
              ? 'waterfall-bar critical-path'
              : 'waterfall-bar';

          return (
            <div
              key={node.spanId}
              className={`waterfall-row ${isSelected ? 'selected' : ''} ${node.isRootCause ? 'root-cause' : ''}`}
              onClick={() => setSelectedSpan(node)}
            >
              <div className="waterfall-label" style={{ paddingLeft: `${depth * 14}px` }}>
                <span className="waterfall-service">
                  {node.isRootCause ? '● ' : ''}
                  {node.serviceName}
                </span>
                <span className="waterfall-op mono">{node.operationName}</span>
              </div>

              <div className="waterfall-track">
                <div
                  className={barClass}
                  style={{ left: `${offsetPct}%`, width: `${widthPct}%` }}
                  title={`${node.serviceName}: ${node.durationMs}ms (HTTP ${node.statusCode})`}
                />
              </div>

              <div className="mono" style={{ textAlign: 'right', fontSize: '0.76rem' }}>
                {node.durationMs}ms
              </div>
            </div>
          );
        })}
      </div>

      {activeSpan && (
        <div className="span-detail-box">
          <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.25rem' }}>
            <strong className="mono">
              {activeSpan.serviceName} :: {activeSpan.operationName}
            </strong>
            <span className={`badge ${activeSpan.statusCode >= 500 ? 'badge-critical' : 'badge-ok'}`}>
              HTTP {activeSpan.statusCode}
            </span>
          </div>
          <div className="mono" style={{ color: 'var(--text-secondary)', fontSize: '0.74rem' }}>
            spanId: {activeSpan.spanId} | criticalPath: {String(activeSpan.isCriticalPath)}
          </div>
          {activeSpan.errorMessage && (
            <div className="mono" style={{ color: '#fca5a5', marginTop: '0.35rem' }}>
              Error: {activeSpan.errorMessage}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
