import {
  CreateIncidentRequest,
  Incident,
  InvestigationStep,
  ServiceDependency,
  TraceTree,
} from '../types/observability';

const API_BASE = '/api/v1';

export const DEMO_INCIDENTS: Incident[] = [
  {
    incidentId: '11111111-1111-1111-1111-111111111111',
    title: 'Payment Gateway Upstream Timeout',
    serviceName: 'payment-gateway',
    traceId: 'tr-checkout-err-9021',
    severity: 'CRITICAL',
    status: 'OPEN',
    rootCause: null,
    mitigationSteps: null,
    createdAt: new Date(Date.now() - 12 * 60_000).toISOString(),
    resolvedAt: null,
  },
  {
    incidentId: '22222222-2222-2222-2222-222222222222',
    title: 'Order Service HikariPool Exhaustion',
    serviceName: 'order-service',
    traceId: 'tr-orders-db-4410',
    severity: 'HIGH',
    status: 'OPEN',
    rootCause: null,
    mitigationSteps: null,
    createdAt: new Date(Date.now() - 28 * 60_000).toISOString(),
    resolvedAt: null,
  },
];

export const DEMO_TRACES: Record<string, TraceTree> = {
  'tr-checkout-err-9021': {
    traceId: 'tr-checkout-err-9021',
    totalDurationMs: 3200,
    spanCount: 4,
    rootCauseSpanId: 'sp-pgw-04',
    rootCauseService: 'payment-gateway',
    rootSpans: [
      {
        spanId: 'sp-edge-01',
        traceId: 'tr-checkout-err-9021',
        parentSpanId: null,
        serviceName: 'api-gateway',
        operationName: 'POST /api/v1/checkout',
        startTime: '2026-12-13T10:00:00.000Z',
        endTime: '2026-12-13T10:00:03.200Z',
        durationMs: 3200,
        statusCode: 504,
        errorMessage: 'Upstream timeout from order-service',
        isRootCause: false,
        isCriticalPath: true,
        children: [
          {
            spanId: 'sp-auth-02',
            traceId: 'tr-checkout-err-9021',
            parentSpanId: 'sp-edge-01',
            serviceName: 'auth-service',
            operationName: 'JwtVerifier.validateToken',
            startTime: '2026-12-13T10:00:00.015Z',
            endTime: '2026-12-13T10:00:00.055Z',
            durationMs: 40,
            statusCode: 200,
            errorMessage: null,
            isRootCause: false,
            isCriticalPath: false,
            children: [],
          },
          {
            spanId: 'sp-ord-03',
            traceId: 'tr-checkout-err-9021',
            parentSpanId: 'sp-edge-01',
            serviceName: 'order-service',
            operationName: 'OrderController.processOrder',
            startTime: '2026-12-13T10:00:00.060Z',
            endTime: '2026-12-13T10:00:03.190Z',
            durationMs: 3130,
            statusCode: 500,
            errorMessage: 'payment-gateway returned 503 after 3050ms',
            isRootCause: false,
            isCriticalPath: true,
            children: [
              {
                spanId: 'sp-pgw-04',
                traceId: 'tr-checkout-err-9021',
                parentSpanId: 'sp-ord-03',
                serviceName: 'payment-gateway',
                operationName: 'StripeClient.charge',
                startTime: '2026-12-13T10:00:00.100Z',
                endTime: '2026-12-13T10:00:03.150Z',
                durationMs: 3050,
                statusCode: 503,
                errorMessage: 'Socket read timeout connecting to api.stripe.com',
                isRootCause: true,
                isCriticalPath: true,
                children: [],
              },
            ],
          },
        ],
      },
    ],
  },
  'tr-orders-db-4410': {
    traceId: 'tr-orders-db-4410',
    totalDurationMs: 5040,
    spanCount: 2,
    rootCauseSpanId: 'sp-db-02',
    rootCauseService: 'order-service',
    rootSpans: [
      {
        spanId: 'sp-gw-01',
        traceId: 'tr-orders-db-4410',
        parentSpanId: null,
        serviceName: 'api-gateway',
        operationName: 'POST /api/v1/orders',
        startTime: '2026-12-13T10:15:00.000Z',
        endTime: '2026-12-13T10:15:05.040Z',
        durationMs: 5040,
        statusCode: 500,
        errorMessage: 'Order service internal server error',
        isRootCause: false,
        isCriticalPath: true,
        children: [
          {
            spanId: 'sp-db-02',
            traceId: 'tr-orders-db-4410',
            parentSpanId: 'sp-gw-01',
            serviceName: 'order-service',
            operationName: 'OrderRepository.saveOrder',
            startTime: '2026-12-13T10:15:00.030Z',
            endTime: '2026-12-13T10:15:05.035Z',
            durationMs: 5005,
            statusCode: 500,
            errorMessage: 'HikariPool-1 - Connection is not available after 5000ms',
            isRootCause: true,
            isCriticalPath: true,
            children: [],
          },
        ],
      },
    ],
  },
};

export const DEMO_TOPOLOGY: ServiceDependency[] = [
  {
    callerService: 'api-gateway',
    calleeService: 'auth-service',
    callCount: 12400,
    errorCount: 3,
    avgLatencyMs: 28,
    p95LatencyMs: 52,
  },
  {
    callerService: 'api-gateway',
    calleeService: 'order-service',
    callCount: 8420,
    errorCount: 612,
    avgLatencyMs: 420,
    p95LatencyMs: 3180,
  },
  {
    callerService: 'order-service',
    calleeService: 'payment-gateway',
    callCount: 4100,
    errorCount: 590,
    avgLatencyMs: 680,
    p95LatencyMs: 3090,
  },
  {
    callerService: 'order-service',
    calleeService: 'postgres-primary',
    callCount: 15200,
    errorCount: 145,
    avgLatencyMs: 95,
    p95LatencyMs: 1420,
  },
];

export interface FetchResult<T> {
  data: T;
  fromLiveBackend: boolean;
}

export async function fetchIncidents(): Promise<FetchResult<Incident[]>> {
  try {
    const res = await fetch(`${API_BASE}/incidents`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = (await res.json()) as Incident[];
    return { data, fromLiveBackend: true };
  } catch {
    return { data: DEMO_INCIDENTS, fromLiveBackend: false };
  }
}

export async function createIncident(
  payload: CreateIncidentRequest,
): Promise<FetchResult<Incident>> {
  try {
    const res = await fetch(`${API_BASE}/incidents`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = (await res.json()) as Incident;
    return { data, fromLiveBackend: true };
  } catch {
    const offlineIncident: Incident = {
      incidentId: crypto.randomUUID(),
      ...payload,
      status: 'OPEN',
      rootCause: null,
      mitigationSteps: null,
      createdAt: new Date().toISOString(),
      resolvedAt: null,
    };
    return { data: offlineIncident, fromLiveBackend: false };
  }
}

export async function fetchTraceTree(traceId: string): Promise<FetchResult<TraceTree | null>> {
  try {
    const res = await fetch(`${API_BASE}/traces/${encodeURIComponent(traceId)}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = (await res.json()) as TraceTree;
    return { data, fromLiveBackend: true };
  } catch {
    const fallback = DEMO_TRACES[traceId] ?? DEMO_TRACES['tr-checkout-err-9021'];
    return { data: fallback, fromLiveBackend: false };
  }
}

export async function fetchTopology(): Promise<FetchResult<ServiceDependency[]>> {
  try {
    const res = await fetch(`${API_BASE}/topology`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = (await res.json()) as ServiceDependency[];
    return { data, fromLiveBackend: true };
  } catch {
    return { data: DEMO_TOPOLOGY, fromLiveBackend: false };
  }
}

export function subscribeInvestigationStream(
  incidentId: string,
  onStep: (step: InvestigationStep) => void,
  onComplete: () => void,
  onError: () => void,
): () => void {
  const source = new EventSource(
    `${API_BASE}/incidents/${encodeURIComponent(incidentId)}/investigate/stream`,
  );

  let finished = false;

  source.addEventListener('step', (event: MessageEvent<string>) => {
    try {
      const parsed = JSON.parse(event.data) as InvestigationStep;
      onStep(parsed);
      if (parsed.stepType === 'CONCLUSION') {
        finished = true;
        source.close();
        onComplete();
      }
    } catch {
      onStep({
        incidentId,
        stepType: 'THOUGHT',
        content: event.data,
        toolName: '',
        toolInputJson: '',
        toolOutputJson: '',
        timestampEpochMs: Date.now(),
      });
    }
  });

  source.onerror = () => {
    source.close();
    if (!finished) {
      onError();
    }
  };

  return () => {
    source.close();
  };
}
