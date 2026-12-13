import { useEffect, useRef, useState } from 'react';
import {
  createIncident,
  fetchIncidents,
  fetchTopology,
  fetchTraceTree,
  subscribeInvestigationStream,
} from './api/deeptraceClient';
import { AgentTerminal } from './components/AgentTerminal';
import { IncidentBoard } from './components/IncidentBoard';
import { TopologyPanel } from './components/TopologyPanel';
import { TraceWaterfall } from './components/TraceWaterfall';
import {
  CreateIncidentRequest,
  Incident,
  InvestigationStep,
  ServiceDependency,
  TraceTree,
} from './types/observability';

function buildOfflineSimulationSteps(incident: Incident): InvestigationStep[] {
  const now = Date.now();
  return [
    {
      incidentId: incident.incidentId,
      stepType: 'THOUGHT',
      content: `Investigating incident '${incident.incidentId}' affecting '${incident.serviceName}'. Querying trace spans for '${incident.traceId}'.`,
      toolName: '',
      toolInputJson: '',
      toolOutputJson: '',
      timestampEpochMs: now,
    },
    {
      incidentId: incident.incidentId,
      stepType: 'ACTION',
      content: `Calling tool 'query_trace_spans'`,
      toolName: 'query_trace_spans',
      toolInputJson: JSON.stringify({ trace_id: incident.traceId }),
      toolOutputJson: '',
      timestampEpochMs: now + 300,
    },
    {
      incidentId: incident.incidentId,
      stepType: 'OBSERVATION',
      content: `Retrieved distributed spans for ${incident.traceId}. Downstream failure detected on ${incident.serviceName}.`,
      toolName: 'query_trace_spans',
      toolInputJson: '',
      toolOutputJson: JSON.stringify({ trace_id: incident.traceId, failing_service: incident.serviceName }),
      timestampEpochMs: now + 650,
    },
    {
      incidentId: incident.incidentId,
      stepType: 'ACTION',
      content: `Calling tool 'search_runbooks'`,
      toolName: 'search_runbooks',
      toolInputJson: JSON.stringify({ query: `${incident.serviceName} timeout`, service: incident.serviceName }),
      toolOutputJson: '',
      timestampEpochMs: now + 1000,
    },
    {
      incidentId: incident.incidentId,
      stepType: 'OBSERVATION',
      content: `Matched internal SRE runbook for ${incident.serviceName}.`,
      toolName: 'search_runbooks',
      toolInputJson: '',
      toolOutputJson: JSON.stringify({ top_match: `${incident.serviceName} Runbook`, score: 0.89 }),
      timestampEpochMs: now + 1350,
    },
    {
      incidentId: incident.incidentId,
      stepType: 'CONCLUSION',
      content: `Root Cause Identified: Service '${incident.serviceName}' experienced downstream timeout in trace '${incident.traceId}'. Recommended Action: Enable circuit breaker and inspect connection pool limits.`,
      toolName: '',
      toolInputJson: '',
      toolOutputJson: '',
      timestampEpochMs: now + 1700,
    },
  ];
}

export function App() {
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [selectedIncident, setSelectedIncident] = useState<Incident | null>(null);
  const [traceTree, setTraceTree] = useState<TraceTree | null>(null);
  const [topology, setTopology] = useState<ServiceDependency[]>([]);
  const [isLiveBackend, setIsLiveBackend] = useState<boolean>(false);

  const [steps, setSteps] = useState<InvestigationStep[]>([]);
  const [isInvestigating, setIsInvestigating] = useState(false);
  const [streamMode, setStreamMode] = useState<'idle' | 'live-sse' | 'demo-sim'>('idle');
  const cleanupRef = useRef<(() => void) | null>(null);

  useEffect(() => {
    async function loadInitialData() {
      const [incRes, topoRes] = await Promise.all([fetchIncidents(), fetchTopology()]);
      setIncidents(incRes.data);
      setTopology(topoRes.data);
      setIsLiveBackend(incRes.fromLiveBackend && topoRes.fromLiveBackend);
      if (incRes.data.length > 0) {
        setSelectedIncident(incRes.data[0]);
      }
    }
    void loadInitialData();
    return () => {
      cleanupRef.current?.();
    };
  }, []);

  useEffect(() => {
    if (!selectedIncident) return;
    const traceId = selectedIncident.traceId;
    async function loadTrace() {
      const res = await fetchTraceTree(traceId);
      setTraceTree(res.data);
    }
    void loadTrace();
  }, [selectedIncident]);

  function handleSelectIncident(inc: Incident) {
    cleanupRef.current?.();
    setSelectedIncident(inc);
    setSteps([]);
    setIsInvestigating(false);
    setStreamMode('idle');
  }

  async function handleCreateIncident(payload: CreateIncidentRequest) {
    const res = await createIncident(payload);
    setIncidents((prev) => [res.data, ...prev]);
    handleSelectIncident(res.data);
  }

  function runOfflineDemoStream(inc: Incident) {
    setStreamMode('demo-sim');
    const simulated = buildOfflineSimulationSteps(inc);
    let idx = 0;

    const timer = window.setInterval(() => {
      const nextStep = simulated[idx];
      if (!nextStep) {
        window.clearInterval(timer);
        setIsInvestigating(false);
        return;
      }

      setSteps((prev) => [...prev, nextStep]);
      if (nextStep.stepType === 'CONCLUSION') {
        setIncidents((prev) =>
          prev.map((item) =>
            item.incidentId === inc.incidentId
              ? { ...item, status: 'RESOLVED', rootCause: nextStep.content }
              : item,
          ),
        );
        window.clearInterval(timer);
        setIsInvestigating(false);
      }
      idx += 1;
    }, 380);

    cleanupRef.current = () => window.clearInterval(timer);
  }

  function handleStartInvestigation(inc: Incident) {
    cleanupRef.current?.();
    setSteps([]);
    setIsInvestigating(true);
    setIncidents((prev) =>
      prev.map((item) =>
        item.incidentId === inc.incidentId ? { ...item, status: 'INVESTIGATING' } : item,
      ),
    );

    if (!isLiveBackend) {
      runOfflineDemoStream(inc);
      return;
    }

    setStreamMode('live-sse');
    cleanupRef.current = subscribeInvestigationStream(
      inc.incidentId,
      (step) => {
        setSteps((prev) => [...prev, step]);
        if (step.stepType === 'CONCLUSION') {
          setIncidents((prev) =>
            prev.map((item) =>
              item.incidentId === inc.incidentId
                ? { ...item, status: 'RESOLVED', rootCause: step.content }
                : item,
            ),
          );
        }
      },
      () => setIsInvestigating(false),
      () => {
        runOfflineDemoStream(inc);
      },
    );
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="topbar-brand">
          <span className="brand-dot" />
          <div>
            <h1 className="topbar-title">DeepTrace AI Observability Console</h1>
            <div className="topbar-subtitle">
              Distributed Trace Explorer · Hybrid RAG Runbooks · ReAct SRE Agent
            </div>
          </div>
        </div>

        <span className={`status-pill mono ${isLiveBackend ? 'live' : 'demo'}`}>
          {isLiveBackend ? '● Backend Connected (8080)' : '● Demo Mode (Backend Offline)'}
        </span>
      </header>

      <div className="dashboard-grid">
        <IncidentBoard
          incidents={incidents}
          selectedIncidentId={selectedIncident?.incidentId ?? null}
          onSelectIncident={handleSelectIncident}
          onCreateIncident={handleCreateIncident}
        />

        <main className="main-column">
          <div className="split-row">
            <TraceWaterfall trace={traceTree} />
            <TopologyPanel
              dependencies={topology}
              highlightService={selectedIncident?.serviceName}
            />
          </div>

          <AgentTerminal
            incident={selectedIncident}
            steps={steps}
            isInvestigating={isInvestigating}
            streamMode={streamMode}
            onStartInvestigation={handleStartInvestigation}
          />
        </main>
      </div>
    </div>
  );
}

export default App;
