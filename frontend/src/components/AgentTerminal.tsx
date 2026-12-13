import { Incident, InvestigationStep } from '../types/observability';

interface AgentTerminalProps {
  incident: Incident | null;
  steps: InvestigationStep[];
  isInvestigating: boolean;
  streamMode: 'idle' | 'live-sse' | 'demo-sim';
  onStartInvestigation: (incident: Incident) => void;
}

function formatJson(raw: string): string {
  if (!raw) return '';
  try {
    return JSON.stringify(JSON.parse(raw), null, 2);
  } catch {
    return raw;
  }
}

export function AgentTerminal({
  incident,
  steps,
  isInvestigating,
  streamMode,
  onStartInvestigation,
}: AgentTerminalProps) {
  return (
    <section className="panel">
      <div className="panel-header">
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem' }}>
          <h2 className="panel-title">Autonomous ReAct AI Agent Terminal</h2>
          {streamMode !== 'idle' && (
            <span className={`badge ${streamMode === 'live-sse' ? 'badge-resolved' : 'badge-investigating'}`}>
              {streamMode === 'live-sse' ? 'gRPC → SSE Live' : 'Offline Demo Replay'}
            </span>
          )}
        </div>

        <button
          type="button"
          className="btn btn-primary"
          disabled={!incident || isInvestigating}
          onClick={() => incident && onStartInvestigation(incident)}
        >
          {isInvestigating ? 'Investigating...' : 'Run AI Investigation'}
        </button>
      </div>

      <div className="terminal-window">
        {steps.length === 0 ? (
          <div className="mono" style={{ color: 'var(--text-muted)', fontSize: '0.8rem' }}>
            {incident
              ? `Ready to investigate incident "${incident.title}" (${incident.traceId}). Click "Run AI Investigation" to stream ReAct steps.`
              : 'Select an incident from the triage board to begin.'}
          </div>
        ) : (
          steps.map((step, index) => {
            const typeClass = `step-entry step-${step.stepType.toLowerCase()}`;
            return (
              <div key={`${step.timestampEpochMs}-${index}`} className={typeClass}>
                <div className="step-meta mono">
                  <span>
                    <strong>[{step.stepType}]</strong>
                    {step.toolName ? ` · tool: ${step.toolName}` : ''}
                  </span>
                  <span>{new Date(step.timestampEpochMs).toLocaleTimeString()}</span>
                </div>

                <div>{step.content}</div>

                {step.toolInputJson && (
                  <pre className="step-payload mono">Input: {formatJson(step.toolInputJson)}</pre>
                )}
                {step.toolOutputJson && (
                  <pre className="step-payload mono">Observation: {formatJson(step.toolOutputJson)}</pre>
                )}
              </div>
            );
          })
        )}
      </div>
    </section>
  );
}
