import { buildAdminQuery } from "@/lib/admin-helpers";
import { clearSession, getSession, updateTokens } from "@/lib/auth";

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  status: number;
  code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

type RequestOptions = {
  method?: string;
  body?: unknown;
  organizationId?: string;
  auth?: boolean;
};

async function parseResponse<T>(response: Response): Promise<T> {
  if (response.status === 204) return undefined as T;
  const text = await response.text();
  const data = text ? JSON.parse(text) : undefined;
  if (!response.ok) {
    const error = data?.error;
    throw new ApiError(
      response.status,
      error?.code ?? "http_error",
      error?.message ?? `Request failed with status ${response.status}`,
    );
  }
  return data as T;
}

export async function tryRefresh(): Promise<boolean> {
  const session = getSession();
  if (!session?.refreshToken) return false;
  const response = await fetch(`${API_URL}/api/v1/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: session.refreshToken }),
  });
  if (!response.ok) {
    clearSession();
    return false;
  }
  const tokens = (await response.json()) as { access_token: string; refresh_token: string };
  updateTokens(tokens.access_token, tokens.refresh_token);
  return true;
}

export async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = "GET", body, organizationId, auth = true } = options;
  const headers: Record<string, string> = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";

  const session = getSession();
  if (auth && session) headers["Authorization"] = `Bearer ${session.accessToken}`;
  const orgId = organizationId ?? session?.organizationId;
  if (auth && orgId) headers["X-Organization-Id"] = orgId;

  const init: RequestInit = {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  };

  let response = await fetch(`${API_URL}${path}`, init);
  if (response.status === 401 && auth && session?.refreshToken) {
    const refreshed = await tryRefresh();
    if (refreshed) {
      const newSession = getSession();
      if (newSession) {
        headers["Authorization"] = `Bearer ${newSession.accessToken}`;
        if (newSession.organizationId) headers["X-Organization-Id"] = newSession.organizationId;
      }
      response = await fetch(`${API_URL}${path}`, { ...init, headers });
    }
  }
  return parseResponse<T>(response);
}

// ---- Typed endpoints -------------------------------------------------------

export type AuthResponse = {
  user_id: string;
  organization_id: string;
  role: string;
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
};

export type Organization = {
  id: string;
  name: string;
  slug: string;
  status: string;
  created_at: string;
};

export type MembershipSummary = {
  organization_id: string;
  organization_name: string;
  role: string;
};

export type MeResponse = {
  user: {
    id: string;
    email: string;
    full_name: string | null;
    is_active: boolean;
    is_superuser: boolean;
    is_platform_admin: boolean;
    created_at: string;
  };
  memberships: MembershipSummary[];
};


export type TaskItem = {
  id: string;
  organization_id: string;
  title: string;
  description: string | null;
  status: string;
  priority: string;
  assignee_id: string | null;
  created_by: string;
  due_date: string | null;
  completed_at: string | null;
  sort_order: number;
  comment_count: number;
  created_at: string;
  updated_at: string;
};

export type TaskComment = {
  id: string;
  task_id: string;
  author_id: string;
  body: string;
  created_at: string;
};

export type TaskList = {
  items: TaskItem[];
  total: number;
  limit: number;
  offset: number;
};

export type WorkflowStep = {
  type: "create_task" | "notification" | "noop";
  config: Record<string, unknown>;
};

export type WorkflowItem = {
  id: string;
  organization_id: string;
  name: string;
  description: string | null;
  status: string;
  version: number;
  trigger_type: string;
  steps: WorkflowStep[];
  created_by: string;
  published_at: string | null;
  created_at: string;
  updated_at: string;
};

export type WorkflowRun = {
  id: string;
  workflow_id: string;
  status: string;
  trigger: string;
  input_payload: Record<string, unknown>;
  output_payload: Record<string, unknown>;
  error_message: string | null;
  idempotency_key: string | null;
  started_at: string;
  finished_at: string | null;
  created_at: string;
};

export type WorkflowValidation = {
  valid: boolean;
  errors: string[];
};

export type WorkflowSimulation = {
  actions: { type: string; summary: string; priority?: string }[];
};

export type KnowledgeArticle = {
  id: string;
  title: string;
  body: string;
  tags: string[];
  status: string;
  created_by: string;
  updated_by: string;
  created_at: string;
  updated_at: string;
};

export type KnowledgeList = { items: KnowledgeArticle[]; total: number };

export type MarketplaceItem = {
  id: string;
  name: string;
  description: string;
  category: string;
  steps: WorkflowStep[];
};

export type MarketplaceListing = MarketplaceItem & {
  organization_id: string;
  created_by: string;
  updated_by: string;
  status: string;
  version: number;
  rejection_reason: string | null;
  reviewed_by: string | null;
  reviewed_at: string | null;
  submitted_at: string | null;
  published_at: string | null;
  previous_version_id: string | null;
  created_at: string;
  updated_at: string;
};

export type Connector = {
  id: string;
  name: string;
  kind: string;
  config: Record<string, unknown>;
  status: string;
  created_by: string;
  created_at: string;
  updated_at: string;
};

export type ConnectorTestResult = {
  ok: boolean;
  result: Record<string, unknown> | null;
  error: string | null;
};

export type ActivityEvent = {
  id: string;
  action: string;
  resource_type: string;
  resource_id: string | null;
  result: string;
  meta: Record<string, unknown>;
  created_at: string;
};

export type ActivityList = { items: ActivityEvent[]; total: number };

export type Prediction = {
  id: string | null;
  values: number[];
  horizon: number;
  forecast: number[];
  slope: number;
  intercept: number;
  r2: number;
  trend: "up" | "down" | "flat";
  anomaly_indices: number[];
  created_at: string | null;
};

export type PredictionList = { items: Prediction[]; total: number };

export type SandboxStats = {
  count: number;
  sum: number;
  mean: number;
  median: number;
  min: number;
  max: number;
  std_dev: number;
  anomaly_indices: number[];
};

export type BillingUsage = {
  plan: {
    id: string;
    code: string;
    name: string;
    description: string | null;
    price_monthly: number;
    currency: string;
    features: { key: string; label: string; limit_value: number | null; unit: string | null }[];
  };
  period: string;
  features: {
    key: string;
    label: string;
    limit: number | null;
    used: number;
    remaining: number | null;
    unit: string | null;
  }[];
  over_quota: boolean;
  over_quota_features: string[];
  credits: {
    balance: number;
    monthly_balance: number;
    pack_balance: number;
    period_start: string | null;
  };
};

export type CreditPack = {
  code: string;
  name: string;
  credits: number;
  price_eur: number;
  currency: string;
};

export type PackPurchase = {
  pack: CreditPack;
  credits_added: number;
  payment_reference: string;
  status: string;
  checkout_url: string | null;
  balance: number;
  monthly_balance: number;
  pack_balance: number;
};

export type CreditTransaction = {
  id: string;
  amount: number;
  reason: string;
  created_by: string | null;
  created_at: string;
  kind: string;
  cost_eur: number;
  balance_after: number | null;
  reference: string | null;
  meta: Record<string, unknown> | null;
};

export type PaymentStatus = {
  id: string;
  reference: string;
  provider: string;
  kind: string;
  status: string;
  provider_reference: string | null;
  amount_cents: number;
  currency: string;
  plan_code: string | null;
  pack_code: string | null;
  credits: number | null;
  checkout_url: string | null;
  paid_at: string | null;
  created_at: string;
};

export type PlanFeature = {
  key: string;
  label: string;
  limit_value: number | null;
  unit: string | null;
  sort_order: number;
};

export type PlanDefinition = {
  id: string;
  code: string;
  name: string;
  description: string | null;
  price_monthly: number;
  currency: string;
  features: PlanFeature[];
};

export type AdminPlan = PlanDefinition & {
  is_public: boolean;
  is_active: boolean;
  sort_order: number;
  is_customized: boolean;
  subscriber_count: number;
  created_at: string;
  updated_at: string;
};

export type AdminPlanFeaturePayload = {
  key: string;
  label: string;
  limit_value: number | null;
  unit: string | null;
  sort_order: number;
};

export type AdminPlanPayload = {
  code: string;
  name: string;
  description?: string | null;
  price_monthly: number;
  currency: string;
  is_public: boolean;
  is_active: boolean;
  sort_order: number;
  features: AdminPlanFeaturePayload[];
};

export type AdminPlanUpdatePayload = Partial<
  Omit<AdminPlanPayload, "code"> & { code: string }
>;

export type AdminSubscription = {
  id: string;
  status: string;
  started_at: string;
  current_period_end: string | null;
  plan: PlanDefinition;
  plan_snapshot: PlanDefinition | null;
  payment_reference: string | null;
  payment_status: string | null;
  checkout_url: string | null;
};

export type AuditLogItem = {
  id: string;
  organization_id: string | null;
  actor_id: string | null;
  actor_email: string | null;
  actor_name: string | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  result: string;
  meta: Record<string, unknown>;
  created_at: string;
};

export type AuditLogList = { items: AuditLogItem[]; total: number };

export type AuditLogQuery = {
  limit?: number;
  offset?: number;
  action?: string;
  resource_type?: string;
  result?: string;
  actor_id?: string;
  q?: string;
  date_from?: string;
  date_to?: string;
};

export type AdminInvoice = {
  id: string;
  organization_id: string;
  payment_id: string;
  provider: string;
  number: string;
  provider_invoice_id: string | null;
  status: string;
  amount_cents: number;
  currency: string;
  description: string | null;
  issued_at: string;
  paid_at: string | null;
  meta: Record<string, unknown> | null;
  created_at: string;
  payment_reference: string | null;
  payment_kind: string | null;
  payment_status: string | null;
  plan_code: string | null;
  pack_code: string | null;
};

export type AdminInvoiceList = { items: AdminInvoice[]; total: number };

export type AdminInvoiceQuery = {
  limit?: number;
  offset?: number;
  status?: string;
  q?: string;
  date_from?: string;
  date_to?: string;
};

export type Member = {
  user_id: string;
  email: string;
  full_name: string | null;
  role: string;
  created_at: string;
};

export type DocumentItem = {
  id: string;
  organization_id: string;
  collection_id: string | null;
  title: string;
  source_filename: string;
  mime_type: string;
  extension: string;
  size_bytes: number;
  checksum: string;
  status: string;
  document_type: string;
  classification_confidence: number;
  classified_at: string | null;
  embedding_status: string;
  chunk_count: number;
  error_message: string | null;
  processed_at: string | null;
  created_at: string;
  updated_at: string;
};

export type DocumentList = {
  items: DocumentItem[];
  total: number;
  limit: number;
  offset: number;
};

export type DocumentVersion = {
  id: string;
  version_number: number;
  size_bytes: number;
  mime_type: string;
  checksum: string;
  status: string;
  processed_at: string | null;
  created_at: string;
};

export type DocumentChunk = {
  id: string;
  version_id: string;
  chunk_index: number;
  content: string;
  page_number: number | null;
  sheet_name: string | null;
  locator: string | null;
  token_count: number | null;
};

export type ChunkList = {
  items: DocumentChunk[];
  total: number;
  limit: number;
  offset: number;
};

export type SearchResult = {
  chunk_id: string;
  document_id: string;
  document_title: string;
  version_number: number;
  content: string;
  page_number: number | null;
  sheet_name: string | null;
  locator: string | null;
  score: number;
};

export type SearchResponse = {
  query: string;
  mode: string;
  results: SearchResult[];
};

export type Collection = {
  id: string;
  name: string;
  description: string | null;
  created_at: string;
};

export type Agent = {
  key: string;
  name: string;
  description: string;
  tools: string[];
  permissions: string[];
  max_tokens: number;
};

export type MessageSource = {
  id: string;
  document_id: string | null;
  chunk_id: string | null;
  document_title: string;
  locator: string | null;
  page_number: number | null;
  sheet_name: string | null;
  snippet: string;
  score: number;
};

export type ConversationMessage = {
  id: string;
  role: string;
  content: string;
  abstained: boolean;
  provider: string | null;
  model: string | null;
  prompt_tokens: number;
  completion_tokens: number;
  cost_estimate: number;
  latency_ms: number;
  created_at: string;
  sources?: MessageSource[];
};

export type Conversation = {
  id: string;
  title: string;
  status: string;
  created_at: string;
  updated_at: string;
};

export type ConversationDetail = {
  conversation: Conversation;
  messages: ConversationMessage[];
};

export type ExchangeResponse = {
  user_message: ConversationMessage;
  assistant_message: ConversationMessage;
};

export type UsageSummary = {
  period_start: string;
  period_end: string;
  calls: number;
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
  cost_estimate: number;
};

export type MissionStep = {
  id: string;
  step_index: number;
  agent: string;
  title: string;
  status: string;
  output_text: string | null;
  provider: string | null;
  model: string | null;
  prompt_tokens: number;
  completion_tokens: number;
  cost_estimate: number;
  latency_ms: number;
  requires_approval: boolean;
  approved_by: string | null;
  approved_at: string | null;
  created_at: string;
};

export type MissionSummary = {
  id: string;
  objective: string;
  status: string;
  document_ids: string[] | null;
  error_message: string | null;
  created_at: string;
  updated_at: string;
};

export type MissionDetail = MissionSummary & {
  steps: MissionStep[];
};

export type DeliverableTemplateSection = {
  key: string;
  heading: string;
  kind: string;
};

export type DeliverableTemplate = {
  key: string;
  name: string;
  description: string;
  version: string;
  formats: string[];
  requires_approval: boolean;
  sections: DeliverableTemplateSection[];
};

export type DeliverableVersion = {
  id: string;
  version_number: number;
  format: string;
  status: string;
  size_bytes: number;
  checksum: string;
  generator: string;
  provider: string;
  model: string;
  parameters: Record<string, unknown>;
  reviewed_by: string | null;
  reviewed_at: string | null;
  created_at: string;
};

export type DeliverableSummary = {
  id: string;
  title: string;
  template_key: string;
  template_version: string;
  format: string;
  status: string;
  current_version: number;
  source_document_ids: string[];
  instruction: string | null;
  created_at: string;
  updated_at: string;
};

export type DeliverableDetail = DeliverableSummary & {
  versions: DeliverableVersion[];
};

export type DeliverableSpecSection = {
  key: string;
  heading: string;
  kind: string;
  body?: string | null;
  bullets?: string[];
  columns?: string[];
  rows?: unknown[][];
};

export type DeliverableSpecSource = {
  index: number;
  document_id: string | null;
  chunk_id: string | null;
  document_title: string;
  version_number: number;
  locator: string | null;
  page_number: number | null;
  sheet_name: string | null;
  snippet: string;
  score: number;
};

export type DeliverableSpec = {
  title: string;
  template: { key: string; name: string; version: string };
  generator: { provider: string; model: string };
  instruction: string | null;
  source_document_count: number;
  sections: DeliverableSpecSection[];
  sources: DeliverableSpecSource[];
};

export type DeliverablePreview = {
  deliverable_id: string;
  title: string;
  template_key: string;
  template_version: string;
  format: string;
  version_number: number;
  version_status: string;
  spec: DeliverableSpec;
};

export type DashboardColumnProfile = {
  key: string;
  kind: string;
  missing: number;
  non_missing: number;
};

export type DashboardDataset = {
  id: string;
  dashboard_id: string;
  document_id: string;
  document_title: string;
  extension: string;
  version_number: number;
  sheet_name: string | null;
  row_count: number;
  column_count: number;
  missing_total: number;
  columns: DashboardColumnProfile[];
  preview_rows: unknown[][];
  status: string;
  computed_at: string;
  created_at: string;
  updated_at: string;
};

export type DashboardKpiSeriesPoint = {
  label: string;
  value: number;
};

export type DashboardKpiSpec = {
  aggregation: string;
  column: string;
  filters: { column: string; operator: string; value: unknown }[];
  period: {
    column: string;
    granularity: string;
    value: string;
    compare_previous: boolean;
  } | null;
  group_by: string | null;
};

export type DashboardKpi = {
  id: string;
  dashboard_id: string;
  dataset_id: string;
  name: string;
  definition: string;
  unit: string;
  period: string;
  formula: string;
  spec: DashboardKpiSpec;
  value: number | null;
  previous_value: number | null;
  delta: number | null;
  delta_pct: number | null;
  series: DashboardKpiSeriesPoint[];
  row_count: number;
  status: string;
  computed_at: string | null;
  source_document_id: string;
  source_document_title: string;
  created_at: string;
  updated_at: string;
};

export type DashboardSummary = {
  id: string;
  title: string;
  description: string | null;
  dataset_count: number;
  kpi_count: number;
  created_at: string;
  updated_at: string;
};

export type DashboardDetail = DashboardSummary & {
  datasets: DashboardDataset[];
  kpis: DashboardKpi[];
};

export type ReportFrequency = "daily" | "weekly" | "monthly";

export type ReportCheckSummary = {
  complete: boolean;
  fresh: boolean;
  source_total: number;
  source_available: number;
  warnings: string[];
};

export type ReportRunSummary = {
  id: string;
  report_id: string;
  run_number: number;
  attempt: number;
  period_start: string;
  period_end: string;
  status: string;
  checks: Partial<ReportCheckSummary>;
  generator: string;
  generated_at: string | null;
  error_message: string | null;
  comment: string | null;
  approved_by: string | null;
  approved_at: string | null;
  rejected_by: string | null;
  rejected_at: string | null;
  published_by: string | null;
  published_at: string | null;
  archived_at: string | null;
  created_at: string;
};

export type ReportSourceItem = {
  document_id: string;
  title: string;
  source_filename: string;
  extension: string;
  version_number: number;
  status: string;
  processed_at: string | null;
  age_days: number | null;
  fresh: boolean;
};

export type ReportKpiItem = {
  id: string;
  name: string;
  definition: string;
  formula: string;
  unit: string;
  period: string;
  value: number | null;
  previous_value: number | null;
  delta: number | null;
  delta_pct: number | null;
  status: string;
  computed_at: string | null;
  source_document_id: string;
  source_document_title: string;
  previous_report_value: number | null;
  report_delta: number | null;
  series: { label: string; value: number }[];
};

export type ReportContent = {
  generator: string;
  generated_at: string;
  report: {
    id: string;
    title: string;
    description: string | null;
    frequency: string;
    timezone: string;
    period_start: string;
    period_end: string;
    compare_previous: boolean;
    dashboard_id: string | null;
  };
  checks: ReportCheckSummary;
  dashboard: { id: string; title: string; kpi_count: number } | null;
  sources: ReportSourceItem[];
  kpis: ReportKpiItem[];
  previous_run: {
    id: string;
    period_start: string;
    period_end: string;
  } | null;
  highlights: string[];
  warnings: string[];
};

export type ReportRun = ReportRunSummary & {
  content: Partial<ReportContent>;
};

export type ReportSummary = {
  id: string;
  title: string;
  description: string | null;
  status: string;
  frequency: ReportFrequency;
  timezone: string;
  document_ids: string[];
  dashboard_id: string | null;
  compare_previous: boolean;
  schedule_enabled: boolean;
  next_run_at: string | null;
  last_run_at: string | null;
  latest_run: ReportRunSummary | null;
  created_at: string;
  updated_at: string;
};

export type ReportDetail = ReportSummary & {
  runs: ReportRunSummary[];
};

export type NotificationItem = {
  id: string;
  kind: string;
  title: string;
  body: string;
  resource_type: string | null;
  resource_id: string | null;
  read_at: string | null;
  created_at: string;
};

export async function requestForm<T>(path: string, form: FormData): Promise<T> {
  const session = getSession();
  const headers: Record<string, string> = {};
  if (session) {
    headers["Authorization"] = `Bearer ${session.accessToken}`;
    if (session.organizationId) headers["X-Organization-Id"] = session.organizationId;
  }

  let response = await fetch(`${API_URL}${path}`, { method: "POST", headers, body: form });
  if (response.status === 401 && session?.refreshToken) {
    const refreshed = await tryRefresh();
    const next = getSession();
    if (refreshed && next) {
      headers["Authorization"] = `Bearer ${next.accessToken}`;
      if (next.organizationId) headers["X-Organization-Id"] = next.organizationId;
      response = await fetch(`${API_URL}${path}`, { method: "POST", headers, body: form });
    }
  }
  return parseResponse<T>(response);
}

export async function downloadDocumentBlob(documentId: string): Promise<Blob> {
  const session = getSession();
  const headers: Record<string, string> = {};
  if (session) {
    headers["Authorization"] = `Bearer ${session.accessToken}`;
    if (session.organizationId) headers["X-Organization-Id"] = session.organizationId;
  }
  const url = `${API_URL}/api/v1/documents/${documentId}/download`;
  let response = await fetch(url, { headers });
  if (response.status === 401 && session?.refreshToken) {
    const refreshed = await tryRefresh();
    const next = getSession();
    if (refreshed && next) {
      headers["Authorization"] = `Bearer ${next.accessToken}`;
      if (next.organizationId) headers["X-Organization-Id"] = next.organizationId;
      response = await fetch(url, { headers });
    }
  }
  if (!response.ok) {
    throw new ApiError(response.status, "download_failed", "Téléchargement impossible");
  }
  return response.blob();
}

export async function downloadDeliverableBlob(
  deliverableId: string,
  versionNumber?: number,
): Promise<Blob> {
  const session = getSession();
  const headers: Record<string, string> = {};
  if (session) {
    headers["Authorization"] = `Bearer ${session.accessToken}`;
    if (session.organizationId) headers["X-Organization-Id"] = session.organizationId;
  }
  const suffix = versionNumber ? `?version_number=${versionNumber}` : "";
  const url = `${API_URL}/api/v1/deliverables/${deliverableId}/download${suffix}`;
  let response = await fetch(url, { headers });
  if (response.status === 401 && session?.refreshToken) {
    const refreshed = await tryRefresh();
    const next = getSession();
    if (refreshed && next) {
      headers["Authorization"] = `Bearer ${next.accessToken}`;
      if (next.organizationId) headers["X-Organization-Id"] = next.organizationId;
      response = await fetch(url, { headers });
    }
  }
  if (!response.ok) {
    throw new ApiError(response.status, "download_failed", "Téléchargement impossible");
  }
  return response.blob();
}

export async function authenticatedBlob(path: string): Promise<Blob> {
  const session = getSession();
  const headers: Record<string, string> = {};
  if (session) {
    headers["Authorization"] = `Bearer ${session.accessToken}`;
    if (session.organizationId) headers["X-Organization-Id"] = session.organizationId;
  }
  const url = `${API_URL}${path}`;
  let response = await fetch(url, { headers });
  if (response.status === 401 && session?.refreshToken) {
    const refreshed = await tryRefresh();
    const next = getSession();
    if (refreshed && next) {
      headers["Authorization"] = `Bearer ${next.accessToken}`;
      if (next.organizationId) headers["X-Organization-Id"] = next.organizationId;
      response = await fetch(url, { headers });
    }
  }
  if (!response.ok) {
    throw new ApiError(response.status, "download_failed", "Téléchargement impossible");
  }
  return response.blob();
}

export function downloadDashboardExportBlob(
  dashboardId: string,
  format: "json" | "csv",
): Promise<Blob> {
  return authenticatedBlob(`/api/v1/dashboards/${dashboardId}/export?format=${format}`);
}

export function downloadDatasetBlob(
  dashboardId: string,
  datasetId: string,
): Promise<Blob> {
  return authenticatedBlob(
    `/api/v1/dashboards/${dashboardId}/datasets/${datasetId}/export`,
  );
}

export type ReportExportFormat = "json" | "csv" | "docx" | "pdf" | "xlsx";

export function downloadReportRunBlob(
  reportId: string,
  runId: string,
  format: ReportExportFormat,
): Promise<Blob> {
  return authenticatedBlob(
    `/api/v1/reports/${reportId}/runs/${runId}/export?format=${format}`,
  );
}

export function downloadLatestReportBlob(
  reportId: string,
  format: ReportExportFormat,
): Promise<Blob> {
  return authenticatedBlob(`/api/v1/reports/${reportId}/export?format=${format}`);
}

export const api = {
  register(payload: {
    email: string;
    password: string;
    full_name?: string;
    organization_name: string;
  }) {
    return request<AuthResponse>("/api/v1/auth/register", {
      method: "POST",
      body: payload,
      auth: false,
    });
  },
  login(payload: { email: string; password: string }) {
    return request<AuthResponse>("/api/v1/auth/login", {
      method: "POST",
      body: payload,
      auth: false,
    });
  },
  logout(refreshToken: string) {
    return request<void>("/api/v1/auth/logout", {
      method: "POST",
      body: { refresh_token: refreshToken },
      auth: false,
    });
  },
  me() {
    return request<MeResponse>("/api/v1/users/me");
  },
  updateMe(payload: { full_name?: string | null; email?: string }) {
    return request<MeResponse>("/api/v1/users/me", {
      method: "PATCH",
      body: payload,
    });
  },
  listOrganizations() {
    return request<Organization[]>("/api/v1/organizations");
  },
  currentOrganization(organizationId?: string) {
    return request<Organization>("/api/v1/organizations/current", { organizationId });
  },
  listMembers(organizationId?: string) {
    return request<Member[]>("/api/v1/organizations/current/members", { organizationId });
  },
  createOrganization(name: string) {
    return request<Organization>("/api/v1/organizations", { method: "POST", body: { name } });
  },
  addMember(email: string, role: string, organizationId?: string) {
    return request<Member>("/api/v1/organizations/current/members", {
      method: "POST",
      body: { email, role },
      organizationId,
    });
  },

  listDocuments(params: {
    status?: string;
    collectionId?: string;
    q?: string;
    limit?: number;
    offset?: number;
  } = {}) {
    const search = new URLSearchParams();
    if (params.status) search.set("status", params.status);
    if (params.collectionId) search.set("collection_id", params.collectionId);
    if (params.q) search.set("q", params.q);
    if (params.limit !== undefined) search.set("limit", String(params.limit));
    if (params.offset !== undefined) search.set("offset", String(params.offset));
    const suffix = search.toString() ? `?${search.toString()}` : "";
    return request<DocumentList>(`/api/v1/documents${suffix}`);
  },
  getDocument(documentId: string) {
    return request<DocumentItem>(`/api/v1/documents/${documentId}`);
  },
  uploadDocument(file: File, options: { title?: string; collectionId?: string } = {}) {
    const form = new FormData();
    form.append("file", file);
    if (options.title) form.append("title", options.title);
    if (options.collectionId) form.append("collection_id", options.collectionId);
    return requestForm<DocumentItem>("/api/v1/documents", form);
  },
  uploadVersion(documentId: string, file: File) {
    const form = new FormData();
    form.append("file", file);
    return requestForm<DocumentItem>(`/api/v1/documents/${documentId}/versions`, form);
  },
  deleteDocument(documentId: string) {
    return request<void>(`/api/v1/documents/${documentId}`, { method: "DELETE" });
  },
  reindexDocument(documentId: string) {
    return request<DocumentItem>(`/api/v1/documents/${documentId}/reindex`, {
      method: "POST",
    });
  },
  updateDocumentClassification(documentId: string, documentType: string) {
    return request<DocumentItem>(`/api/v1/documents/${documentId}/classification`, {
      method: "PATCH",
      body: JSON.stringify({ document_type: documentType }),
    });
  },
  cancelDocument(documentId: string) {
    return request<DocumentItem>(`/api/v1/documents/${documentId}/cancel`, {
      method: "POST",
    });
  },
  retryDocument(documentId: string) {
    return request<DocumentItem>(`/api/v1/documents/${documentId}/retry`, {
      method: "POST",
    });
  },
  listVersions(documentId: string) {
    return request<DocumentVersion[]>(`/api/v1/documents/${documentId}/versions`);
  },
  listChunks(documentId: string, params: { versionId?: string; limit?: number; offset?: number } = {}) {
    const search = new URLSearchParams();
    if (params.versionId) search.set("version_id", params.versionId);
    if (params.limit !== undefined) search.set("limit", String(params.limit));
    if (params.offset !== undefined) search.set("offset", String(params.offset));
    const suffix = search.toString() ? `?${search.toString()}` : "";
    return request<ChunkList>(`/api/v1/documents/${documentId}/chunks${suffix}`);
  },
  searchDocuments(query: string, limit = 10, documentId?: string) {
    return request<SearchResponse>("/api/v1/documents/search", {
      method: "POST",
      body: { query, limit, document_id: documentId ?? null },
    });
  },
  listCollections() {
    return request<Collection[]>("/api/v1/collections");
  },
  createCollection(name: string, description?: string) {
    return request<Collection>("/api/v1/collections", {
      method: "POST",
      body: { name, description: description || null },
    });
  },

  listAgents() {
    return request<Agent[]>("/api/v1/assistant/agents");
  },
  listConversations() {
    return request<Conversation[]>("/api/v1/assistant/conversations");
  },
  createConversation(title?: string) {
    return request<Conversation>("/api/v1/assistant/conversations", {
      method: "POST",
      body: { title: title || null },
    });
  },
  getConversation(conversationId: string) {
    return request<ConversationDetail>(`/api/v1/assistant/conversations/${conversationId}`);
  },
  deleteConversation(conversationId: string) {
    return request<void>(`/api/v1/assistant/conversations/${conversationId}`, {
      method: "DELETE",
    });
  },
  sendMessage(conversationId: string, question: string) {
    return request<ExchangeResponse>(
      `/api/v1/assistant/conversations/${conversationId}/messages`,
      { method: "POST", body: { question } },
    );
  },
  getUsage() {
    return request<UsageSummary>("/api/v1/assistant/usage");
  },

  listMissions() {
    return request<MissionSummary[]>("/api/v1/copilot/missions");
  },
  getMission(missionId: string) {
    return request<MissionDetail>(`/api/v1/copilot/missions/${missionId}`);
  },
  createMission(objective: string, documentIds?: string[]) {
    return request<MissionDetail>("/api/v1/copilot/missions", {
      method: "POST",
      body: { objective, document_ids: documentIds?.length ? documentIds : null },
    });
  },
  approveMission(missionId: string) {
    return request<MissionDetail>(`/api/v1/copilot/missions/${missionId}/approve`, {
      method: "POST",
    });
  },
  rejectMission(missionId: string) {
    return request<MissionDetail>(`/api/v1/copilot/missions/${missionId}/reject`, {
      method: "POST",
    });
  },

  listDeliverableTemplates() {
    return request<DeliverableTemplate[]>("/api/v1/deliverables/templates");
  },
  listDeliverables() {
    return request<DeliverableSummary[]>("/api/v1/deliverables");
  },
  createDeliverable(payload: {
    title: string;
    template_key: string;
    format: string;
    instruction?: string;
    document_ids: string[];
  }) {
    return request<DeliverableDetail>("/api/v1/deliverables", {
      method: "POST",
      body: payload,
    });
  },
  getDeliverable(deliverableId: string) {
    return request<DeliverableDetail>(`/api/v1/deliverables/${deliverableId}`);
  },
  getDeliverablePreview(deliverableId: string, versionNumber?: number) {
    const suffix = versionNumber ? `?version_number=${versionNumber}` : "";
    return request<DeliverablePreview>(`/api/v1/deliverables/${deliverableId}/preview${suffix}`);
  },
  regenerateDeliverable(
    deliverableId: string,
    payload: {
      title?: string;
      format?: string;
      instruction?: string;
      section_keys?: string[];
      edits?: Record<string, string>;
    },
  ) {
    return request<DeliverableDetail>(`/api/v1/deliverables/${deliverableId}/regenerate`, {
      method: "POST",
      body: payload,
    });
  },
  approveDeliverable(deliverableId: string) {
    return request<DeliverableDetail>(`/api/v1/deliverables/${deliverableId}/approve`, {
      method: "POST",
    });
  },
  rejectDeliverable(deliverableId: string) {
    return request<DeliverableDetail>(`/api/v1/deliverables/${deliverableId}/reject`, {
      method: "POST",
    });
  },
  deleteDeliverable(deliverableId: string) {
    return request<void>(`/api/v1/deliverables/${deliverableId}`, { method: "DELETE" });
  },

  listDashboards() {
    return request<DashboardSummary[]>("/api/v1/dashboards");
  },
  createDashboard(title: string, description?: string) {
    return request<DashboardDetail>("/api/v1/dashboards", {
      method: "POST",
      body: { title, description: description || null },
    });
  },
  getDashboard(dashboardId: string) {
    return request<DashboardDetail>(`/api/v1/dashboards/${dashboardId}`);
  },
  deleteDashboard(dashboardId: string) {
    return request<void>(`/api/v1/dashboards/${dashboardId}`, { method: "DELETE" });
  },
  createDashboardDataset(
    dashboardId: string,
    documentId: string,
    sheetName?: string,
  ) {
    return request<DashboardDataset>(`/api/v1/dashboards/${dashboardId}/datasets`, {
      method: "POST",
      body: { document_id: documentId, sheet_name: sheetName || null },
    });
  },
  deleteDashboardDataset(dashboardId: string, datasetId: string) {
    return request<void>(
      `/api/v1/dashboards/${dashboardId}/datasets/${datasetId}`,
      { method: "DELETE" },
    );
  },
  createDashboardKpi(
    dashboardId: string,
    payload: {
      dataset_id: string;
      name: string;
      definition: string;
      unit: string;
      period_label?: string | null;
      spec: DashboardKpiSpec;
    },
  ) {
    return request<DashboardKpi>(`/api/v1/dashboards/${dashboardId}/kpis`, {
      method: "POST",
      body: payload,
    });
  },
  updateDashboardKpi(
    dashboardId: string,
    kpiId: string,
    payload: {
      name?: string;
      definition?: string;
      unit?: string;
      period_label?: string | null;
      spec?: DashboardKpiSpec;
    },
  ) {
    return request<DashboardKpi>(
      `/api/v1/dashboards/${dashboardId}/kpis/${kpiId}`,
      { method: "PATCH", body: payload },
    );
  },
  computeDashboardKpi(dashboardId: string, kpiId: string) {
    return request<DashboardKpi>(
      `/api/v1/dashboards/${dashboardId}/kpis/${kpiId}/compute`,
      { method: "POST" },
    );
  },
  deleteDashboardKpi(dashboardId: string, kpiId: string) {
    return request<void>(`/api/v1/dashboards/${dashboardId}/kpis/${kpiId}`, {
      method: "DELETE",
    });
  },


  listKnowledge(params: { q?: string; tag?: string; status?: string } = {}) {
    const search = new URLSearchParams();
    if (params.q) search.set("q", params.q);
    if (params.tag) search.set("tag", params.tag);
    if (params.status) search.set("status", params.status);
    const suffix = search.toString() ? `?${search.toString()}` : "";
    return request<KnowledgeList>(`/api/v1/knowledge${suffix}`);
  },
  createKnowledge(payload: {
    title: string;
    body: string;
    tags: string[];
    status: string;
  }) {
    return request<KnowledgeArticle>("/api/v1/knowledge", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  updateKnowledge(articleId: string, payload: Record<string, unknown>) {
    return request<KnowledgeArticle>(`/api/v1/knowledge/${articleId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },
  deleteKnowledge(articleId: string) {
    return request<void>(`/api/v1/knowledge/${articleId}`, { method: "DELETE" });
  },
  listMarketplace() {
    return request<MarketplaceItem[]>("/api/v1/marketplace");
  },
  installMarketplaceItem(itemId: string) {
    return request<WorkflowItem>(`/api/v1/marketplace/${itemId}/install`, {
      method: "POST",
    });
  },
  listOwnMarketplaceListings() {
    return request<MarketplaceListing[]>("/api/v1/marketplace/listings");
  },
  createMarketplaceListing(payload: {
    name: string;
    description: string;
    category: string;
    steps: WorkflowStep[];
  }) {
    return request<MarketplaceListing>("/api/v1/marketplace/listings", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  submitMarketplaceListing(listingId: string) {
    return request<MarketplaceListing>(`/api/v1/marketplace/listings/${listingId}/submit`, {
      method: "POST",
    });
  },
  publishMarketplaceListing(listingId: string) {
    return request<MarketplaceListing>(`/api/v1/marketplace/listings/${listingId}/publish`, {
      method: "POST",
    });
  },
  listMarketplaceModerationQueue() {
    return request<MarketplaceListing[]>("/api/v1/marketplace/moderation/queue");
  },
  approveMarketplaceListing(listingId: string) {
    return request<MarketplaceListing>(`/api/v1/marketplace/moderation/${listingId}/approve`, {
      method: "POST",
    });
  },
  rejectMarketplaceListing(listingId: string, reason: string) {
    return request<MarketplaceListing>(`/api/v1/marketplace/moderation/${listingId}/reject`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    });
  },
  listConnectors() {
    return request<Connector[]>("/api/v1/connectors");
  },
  createConnector(payload: { name: string; kind: string; config: Record<string, unknown> }) {
    return request<Connector>("/api/v1/connectors", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  updateConnector(connectorId: string, payload: Record<string, unknown>) {
    return request<Connector>(`/api/v1/connectors/${connectorId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },
  testConnector(connectorId: string) {
    return request<ConnectorTestResult>(`/api/v1/connectors/${connectorId}/test`, {
      method: "POST",
    });
  },
  deleteConnector(connectorId: string) {
    return request<void>(`/api/v1/connectors/${connectorId}`, { method: "DELETE" });
  },
  listActivity(limit = 50, offset = 0) {
    return request<ActivityList>(`/api/v1/activity?limit=${limit}&offset=${offset}`);
  },
  predict(values: number[], horizon = 3) {
    return request<Prediction>("/api/v1/capabilities/predict", {
      method: "POST",
      body: JSON.stringify({ values, horizon }),
    });
  },
  listPredictionHistory(limit = 20, offset = 0) {
    return request<PredictionList>(
      `/api/v1/capabilities/predict/history?limit=${limit}&offset=${offset}`,
    );
  },
  sandbox(values: number[]) {
    return request<SandboxStats>("/api/v1/capabilities/sandbox", {
      method: "POST",
      body: JSON.stringify({ values }),
    });
  },
  getBillingUsage() {
    return request<BillingUsage>("/api/v1/billing/usage");
  },
  getPaymentProvider() {
    return request<{ provider: string }>("/api/v1/billing/payment-provider");
  },
  listCreditPacks() {
    return request<CreditPack[]>("/api/v1/billing/credits/packs");
  },
  listCreditTransactions() {
    return request<CreditTransaction[]>("/api/v1/billing/credits/transactions");
  },
  purchaseCreditPack(packCode: string) {
    return request<PackPurchase>(`/api/v1/billing/credits/packs/${packCode}/purchase`, {
      method: "POST",
    });
  },
  getPayment(reference: string) {
    return request<PaymentStatus>(
      `/api/v1/billing/payments/${encodeURIComponent(reference)}`,
    );
  },
  listAdminPlans() {
    return request<AdminPlan[]>("/api/v1/admin/plans");
  },
  createAdminPlan(payload: AdminPlanPayload) {
    return request<AdminPlan>("/api/v1/admin/plans", { method: "POST", body: payload });
  },
  updateAdminPlan(planId: string, payload: AdminPlanUpdatePayload) {
    return request<AdminPlan>(`/api/v1/admin/plans/${planId}`, {
      method: "PATCH",
      body: payload,
    });
  },
  getAdminSubscription() {
    return request<AdminSubscription>("/api/v1/admin/subscription");
  },
  assignAdminSubscription(planCode: string) {
    return request<AdminSubscription>("/api/v1/admin/subscription", {
      method: "PUT",
      body: { plan_code: planCode },
    });
  },
  listAdminAuditLogs(params: AuditLogQuery = {}) {
    return request<AuditLogList>(`/api/v1/admin/audit-logs${buildAdminQuery(params)}`);
  },
  exportAdminAuditLogs(params: Omit<AuditLogQuery, "limit" | "offset"> = {}, format: "csv" | "json" = "csv") {
    return authenticatedBlob(
      `/api/v1/admin/audit-logs/export${buildAdminQuery({ ...params, format })}`,
    );
  },
  listAdminInvoices(params: AdminInvoiceQuery = {}) {
    return request<AdminInvoiceList>(`/api/v1/admin/invoices${buildAdminQuery(params)}`);
  },
  getAdminInvoice(invoiceId: string) {
    return request<AdminInvoice>(`/api/v1/admin/invoices/${invoiceId}`);
  },
  exportAdminInvoices(params: Omit<AdminInvoiceQuery, "limit" | "offset"> = {}, format: "csv" | "json" = "csv") {
    return authenticatedBlob(
      `/api/v1/admin/invoices/export${buildAdminQuery({ ...params, format })}`,
    );
  },
  exportAdminInvoice(invoiceId: string, format: "csv" | "json" = "csv") {
    return authenticatedBlob(
      `/api/v1/admin/invoices/${invoiceId}/export${buildAdminQuery({ format })}`,
    );
  },
  listTasks(params: { status?: string; assigneeId?: string; q?: string } = {}) {
    const search = new URLSearchParams();
    if (params.status) search.set("status", params.status);
    if (params.assigneeId) search.set("assignee_id", params.assigneeId);
    if (params.q) search.set("q", params.q);
    const suffix = search.toString() ? `?${search.toString()}` : "";
    return request<TaskList>(`/api/v1/tasks${suffix}`);
  },
  createTask(payload: {
    title: string;
    description?: string | null;
    priority: string;
    assignee_id?: string | null;
    due_date?: string | null;
  }) {
    return request<TaskItem>("/api/v1/tasks", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  updateTask(taskId: string, payload: Record<string, unknown>) {
    return request<TaskItem>(`/api/v1/tasks/${taskId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },
  deleteTask(taskId: string) {
    return request<void>(`/api/v1/tasks/${taskId}`, { method: "DELETE" });
  },
  listTaskComments(taskId: string) {
    return request<TaskComment[]>(`/api/v1/tasks/${taskId}/comments`);
  },
  addTaskComment(taskId: string, body: string) {
    return request<TaskComment>(`/api/v1/tasks/${taskId}/comments`, {
      method: "POST",
      body: JSON.stringify({ body }),
    });
  },
  listWorkflows() {
    return request<WorkflowItem[]>("/api/v1/workflows");
  },
  createWorkflow(payload: {
    name: string;
    description?: string | null;
    steps: WorkflowStep[];
  }) {
    return request<WorkflowItem>("/api/v1/workflows", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  validateWorkflow(workflowId: string) {
    return request<WorkflowValidation>(`/api/v1/workflows/${workflowId}/validate`, {
      method: "POST",
    });
  },
  simulateWorkflow(workflowId: string) {
    return request<WorkflowSimulation>(`/api/v1/workflows/${workflowId}/simulate`, {
      method: "POST",
    });
  },
  publishWorkflow(workflowId: string) {
    return request<WorkflowItem>(`/api/v1/workflows/${workflowId}/publish`, {
      method: "POST",
    });
  },
  runWorkflow(workflowId: string, idempotencyKey?: string) {
    return request<WorkflowRun>(`/api/v1/workflows/${workflowId}/run`, {
      method: "POST",
      body: JSON.stringify({ idempotency_key: idempotencyKey ?? null, input: {} }),
    });
  },
  listWorkflowRuns(workflowId: string) {
    return request<WorkflowRun[]>(`/api/v1/workflows/${workflowId}/runs`);
  },
  listReports() {
    return request<ReportSummary[]>("/api/v1/reports");
  },
  createReport(payload: {
    title: string;
    description?: string | null;
    frequency: ReportFrequency;
    timezone: string;
    document_ids: string[];
    dashboard_id?: string | null;
    compare_previous: boolean;
    schedule_enabled: boolean;
  }) {
    return request<ReportDetail>("/api/v1/reports", {
      method: "POST",
      body: payload,
    });
  },
  getReport(reportId: string) {
    return request<ReportDetail>(`/api/v1/reports/${reportId}`);
  },
  updateReport(
    reportId: string,
    payload: {
      title?: string;
      description?: string | null;
      frequency?: ReportFrequency;
      timezone?: string;
      document_ids?: string[];
      dashboard_id?: string | null;
      compare_previous?: boolean;
      schedule_enabled?: boolean;
    },
  ) {
    return request<ReportDetail>(`/api/v1/reports/${reportId}`, {
      method: "PATCH",
      body: payload,
    });
  },
  deleteReport(reportId: string) {
    return request<void>(`/api/v1/reports/${reportId}`, { method: "DELETE" });
  },
  runReport(
    reportId: string,
    period?: { period_start: string; period_end: string },
  ) {
    return request<ReportRun>(`/api/v1/reports/${reportId}/run`, {
      method: "POST",
      body: period ?? {},
    });
  },
  listReportRuns(reportId: string) {
    return request<ReportRunSummary[]>(`/api/v1/reports/${reportId}/runs`);
  },
  getReportRun(reportId: string, runId: string) {
    return request<ReportRun>(`/api/v1/reports/${reportId}/runs/${runId}`);
  },
  approveReportRun(reportId: string, runId: string, comment?: string) {
    return request<ReportRun>(
      `/api/v1/reports/${reportId}/runs/${runId}/approve`,
      { method: "POST", body: { comment: comment || null } },
    );
  },
  rejectReportRun(reportId: string, runId: string, comment?: string) {
    return request<ReportRun>(
      `/api/v1/reports/${reportId}/runs/${runId}/reject`,
      { method: "POST", body: { comment: comment || null } },
    );
  },
  publishReportRun(reportId: string, runId: string) {
    return request<ReportRun>(
      `/api/v1/reports/${reportId}/runs/${runId}/publish`,
      { method: "POST" },
    );
  },
  archiveReportRun(reportId: string, runId: string) {
    return request<ReportRun>(
      `/api/v1/reports/${reportId}/runs/${runId}/archive`,
      { method: "POST" },
    );
  },

  listNotifications(params: { unreadOnly?: boolean; limit?: number } = {}) {
    const search = new URLSearchParams();
    if (params.unreadOnly) search.set("unread_only", "true");
    if (params.limit !== undefined) search.set("limit", String(params.limit));
    const suffix = search.toString() ? `?${search.toString()}` : "";
    return request<NotificationItem[]>(`/api/v1/notifications${suffix}`);
  },
  markNotificationRead(notificationId: string) {
    return request<NotificationItem>(
      `/api/v1/notifications/${notificationId}/read`,
      { method: "POST" },
    );
  },
  readAllNotifications() {
    return request<{ updated: number }>("/api/v1/notifications/read-all", {
      method: "POST",
    });
  },
};
