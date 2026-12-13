export type IncidentSeverity = 'CRITICAL' | 'HIGH' | 'MEDIUM' | 'LOW';
export type IncidentStatus = 'OPEN' | 'INVESTIGATING' | 'RESOLVED';
export type StepType = 'THOUGHT' | 'ACTION' | 'OBSERVATION' | 'CONCLUSION';

export interface Incident {
  incidentId: string;
  title: string;
  serviceName: string;
  traceId: string;
  severity: IncidentSeverity;
  status: IncidentStatus;
  rootCause: string | null;
  mitigationSteps: string | null;
  createdAt: string;
  resolvedAt: string | null;
}

export interface CreateIncidentRequest {
  title: string;
  serviceName: string;
  traceId: string;
  severity: IncidentSeverity;
}

export interface InvestigationStep {
  incidentId: string;
  stepType: StepType;
  content: string;
  toolName: string;
  toolInputJson: string;
  toolOutputJson: string;
  timestampEpochMs: number;
}

export interface SpanNode {
  spanId: string;
  traceId: string;
  parentSpanId: string | null;
  serviceName: string;
  operationName: string;
  startTime: string;
  endTime: string;
  durationMs: number;
  statusCode: number;
  errorMessage: string | null;
  isRootCause: boolean;
  isCriticalPath: boolean;
  children: SpanNode[];
}

export interface TraceTree {
  traceId: string;
  totalDurationMs: number;
  spanCount: number;
  rootCauseSpanId: string | null;
  rootCauseService: string | null;
  rootSpans: SpanNode[];
}

export interface ServiceDependency {
  callerService: string;
  calleeService: string;
  callCount: number;
  errorCount: number;
  avgLatencyMs: number;
  p95LatencyMs: number;
  updatedAt?: string;
}
