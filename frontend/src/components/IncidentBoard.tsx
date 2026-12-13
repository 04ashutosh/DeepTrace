import { FormEvent, useState } from 'react';
import { CreateIncidentRequest, Incident, IncidentSeverity } from '../types/observability';

interface IncidentBoardProps {
  incidents: Incident[];
  selectedIncidentId: string | null;
  onSelectIncident: (incident: Incident) => void;
  onCreateIncident: (payload: CreateIncidentRequest) => Promise<void>;
}

export function IncidentBoard({
  incidents,
  selectedIncidentId,
  onSelectIncident,
  onCreateIncident,
}: IncidentBoardProps) {
  const [showForm, setShowForm] = useState(false);
  const [title, setTitle] = useState('');
  const [serviceName, setServiceName] = useState('payment-gateway');
  const [traceId, setTraceId] = useState('tr-checkout-err-9021');
  const [severity, setSeverity] = useState<IncidentSeverity>('CRITICAL');
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!title.trim() || !serviceName.trim() || !traceId.trim()) return;
    setSubmitting(true);
    try {
      await onCreateIncident({
        title: title.trim(),
        serviceName: serviceName.trim(),
        traceId: traceId.trim(),
        severity,
      });
      setTitle('');
      setShowForm(false);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <aside className="panel">
      <div className="panel-header">
        <h2 className="panel-title">Incident Triage ({incidents.length})</h2>
        <button type="button" className="btn" onClick={() => setShowForm((v) => !v)}>
          {showForm ? 'Cancel' : '+ New'}
        </button>
      </div>

      {showForm && (
        <form className="incident-form" onSubmit={handleSubmit}>
          <input
            className="input-field"
            placeholder="Incident title (e.g. Stripe 503 Spike)"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            required
          />
          <input
            className="input-field mono"
            placeholder="Service name"
            value={serviceName}
            onChange={(e) => setServiceName(e.target.value)}
            required
          />
          <input
            className="input-field mono"
            placeholder="Trace ID"
            value={traceId}
            onChange={(e) => setTraceId(e.target.value)}
            required
          />
          <select
            className="input-field"
            value={severity}
            onChange={(e) => setSeverity(e.target.value as IncidentSeverity)}
          >
            <option value="CRITICAL">CRITICAL</option>
            <option value="HIGH">HIGH</option>
            <option value="MEDIUM">MEDIUM</option>
            <option value="LOW">LOW</option>
          </select>
          <button type="submit" className="btn btn-primary" disabled={submitting}>
            {submitting ? 'Creating...' : 'Create Incident'}
          </button>
        </form>
      )}

      <div className="incident-list">
        {incidents.map((inc) => {
          const isActive = inc.incidentId === selectedIncidentId;
          const sevClass = `badge badge-${inc.severity.toLowerCase()}`;
          const statusClass = `badge badge-${inc.status.toLowerCase()}`;

          return (
            <div
              key={inc.incidentId}
              className={`incident-card ${isActive ? 'active' : ''}`}
              onClick={() => onSelectIncident(inc)}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', gap: '0.4rem' }}>
                <span className={sevClass}>{inc.severity}</span>
                <span className={statusClass}>{inc.status}</span>
              </div>

              <div style={{ fontWeight: 600, fontSize: '0.88rem' }}>{inc.title}</div>

              <div className="mono" style={{ fontSize: '0.73rem', color: 'var(--text-secondary)' }}>
                {inc.serviceName} · {inc.traceId}
              </div>
            </div>
          );
        })}
      </div>
    </aside>
  );
}
