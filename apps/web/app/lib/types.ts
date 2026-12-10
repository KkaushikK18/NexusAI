export type Space = { id: string; name: string; role: string };

export type Role = "viewer" | "analyst" | "operator" | "administrator";

export type Document = {
  id: string;
  name: string;
  state: "queued" | "ready" | "failed";
  error: string | null;
  uploaded_at: string;
};

export type Citation = {
  source: number;
  name: string;
  excerpt: string;
  location: string;
  ordinal: number;
  document_id: string;
  page: number | null;
  modality: string;
};

export type KnowledgeAnswer = {
  answer?: string;
  citations: Citation[];
  provider?: string;
  retrieval?: {
    variant: string;
    reranker: string;
    corrective_pass: boolean;
  };
};

export type Tool = {
  name: string;
  server: string;
  description: string;
  capability: string;
};

export type Audit = {
  id: string;
  actor_id: string;
  server: string;
  tool: string;
  status: string;
  row_count: number;
  started_at: string;
  finished_at: string | null;
};

export type Observation = {
  id: number;
  tool: string;
  rows: Record<string, string | number>[];
};

export type InvestigationProgress = {
  event: "tool";
  step: number;
  tool: string;
  status: string;
  records: number;
};

export type InvestigationResult = {
  event: "done";
  status: string;
  reason: string;
  answer: string | null;
  sources: Observation[];
  reserved_tokens: number;
  estimated_reserved_usd: string;
};

export type PlanStep = {
  id: string;
  worker: string;
  objective: string;
  depends_on: string[];
};

export type Workflow = {
  id: string;
  revision: number;
  status: string;
  created_at?: string;
  updated_at?: string;
  state: {
    objective: string;
    mode: string;
    plan: PlanStep[];
    results: Record<
      string,
      {
        status: string;
        rows: Record<string, unknown>[];
        audit_id: string | null;
      }
    >;
    replanned: boolean;
  };
};

export type MemoryKind =
  | "conversation"
  | "episodic"
  | "semantic"
  | "procedural";

export type MemoryEntry = {
  id: string;
  kind: MemoryKind;
  content: string;
  provenance: string;
  shared: boolean;
  created_at?: string;
  expires_at: string;
  invalidated_at: string | null;
  verification: string;
};

export type RecallSelection = {
  items: { id: string; kind: MemoryKind; text: string }[];
  estimated_tokens: number;
  budget: number;
  strategy: string;
};

export type ReportSummary = { id: string; objective: string };

export type ResearchEvidence = {
  id: string;
  kind: string;
  source: string;
  content: string;
  location: string;
  quality: string;
  retrieved_at: string;
};

export type ResearchReport = {
  id: string;
  objective: string;
  summary: string;
  questions: string[];
  claims: { status: string; finding: string; citations: string[] }[];
  evidence: ResearchEvidence[];
  limitations: string[];
  monthly_gross_cents: Record<string, number>;
  recommendations: string[];
};

export type SalesRow = {
  month: string;
  orders: number;
  gross_cents: number;
};

export type AnalyticsResult = {
  metric: string;
  dimension: string;
  rows: { label: string; value: number }[];
  unit: string;
  total: number;
  median: number | null;
  verified: boolean;
  source: string;
  statistics: {
    mean: number | null;
    min: number | null;
    max: number | null;
    population_sd: number | null;
    outlier_labels: string[];
    time_correlation: number | null;
  };
  latest_change_percent: number | null;
  sql: string;
  as_of: string;
  query_id: string;
  chart: { type: string; x: string; y: string };
};

export type Usage = {
  attempts: number;
  budget_tokens: number;
  provider_tokens: number;
  unconfirmed_attempts: number;
  estimated_usd_for_priced_attempts: string | null;
};

export type Checks = { postgres: boolean; redis: boolean };
