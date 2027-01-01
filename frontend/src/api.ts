/** Typed client for the platform API. All data shown in the UI comes from these calls. */

export type AuditStatus =
  | "queued" | "running" | "completed" | "partial" | "failed" | "timed_out" | "cancelled" | "interrupted";

export type StageState = "pending" | "running" | "completed" | "failed" | "timed_out";

export interface Audit {
  id: string;
  url: string;
  host: string;
  status: AuditStatus;
  max_pages: number;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  progress: { stages?: Record<string, StageState>; current?: string | null };
  error: string | null;
  readiness_score: number | null;
  readiness_band: string | null;
  total_findings: number | null;
  critical_count: number | null;
  high_count: number | null;
  medium_count: number | null;
  proactive_count: number | null;
  pages_checked: number | null;
  partial: boolean | null;
  engine_version: string | null;
  report_version: number | null;
  /** Per-audit consent for Wikipedia/Wikidata lookups; null for audits created before consent was recorded. */
  external_corroboration?: boolean | null;
  competitor_id?: string | null;
}

export interface Competitor { id: string; owner_id: string; url: string; host: string; label: string; created_at: string }
export interface CompetitiveView {
  base: { audit_id: string; url: string; overall: number | null; readiness: number | null; pages_checked: number | null;
    evidence_coverage: { observed: number; unavailable: number; inconclusive: number } };
  competitor: CompetitiveView["base"];
  model: string; comparable: boolean; caveats: string[];
  categories: Record<string, { base: number | null; competitor: number | null; delta: number | null;
    base_coverage: number | null; competitor_coverage: number | null }>;
  observed_gaps: { check_id: string; category: string; evidence: string; source_urls: string[]; severity: string; confidence: number }[];
  observed_strengths: CompetitiveView["observed_gaps"];
  note: string;
}
export interface TimelinePoint {
  audit_id: string; at: string; status: string; readiness: number | null; engine_version: string | null;
  scoring_model: string; readiness_method: string | null; pages_checked: number | null;
  categories: Record<string, number | null>; coverage: { observed: number; unavailable: number; inconclusive: number };
  change: { new: number; resolved: number; recurring: number; inconclusive: number; readiness_delta: number | null } | null;
  comparable_to_previous: boolean | null; caveats: string[];
}
export interface Timeline { host: string; from: string | null; to: string | null; points: TimelinePoint[]; count: number; note: string }
export interface WatchedSite { id: string; owner_id: string; url: string; host: string; frequency: "daily" | "weekly" | "monthly";
  enabled: number; next_due_at: string; last_audit_id: string | null; notified_audit_id: string | null;
  retry_count: number; last_error: string | null; created_at: string }
export interface Notification { id: string; kind: string; message: string; audit_id: string | null; created_at: string; read_at: string | null }

export type Severity = "critical" | "high" | "medium";
export type Category = "technical" | "trust" | "engagement";

export interface PriorityFactor {
  name: string;
  value: number;
  input: string | number;
  explanation: string;
}

export interface Finding {
  id: number;
  audit_id: string;
  finding_code: string;
  fingerprint: string;
  title: string;
  category: Category;
  severity: Severity;
  confidence: number;
  proactive: boolean;
  affected_pages: string[];
  evidence: string;
  suggested_action: { summary?: string; priority?: string; how_to_fix?: string; proactive?: boolean };
  priority: { model: string; score: number; rank: number; factors: PriorityFactor[] } | null;
}

export interface UnavailableCheck {
  category: Category;
  check: string;
  evidence: string;
}

export interface EngineReport {
  site: string;
  audited_at: string;
  summary: { total_findings: number; critical: number; high: number; medium: number; proactive_suggestions_count: number };
  scope: {
    pages_checked: number;
    robots_checked: boolean;
    sitemap_checked: boolean;
    sitemap_found?: boolean;
    /** Sitemaps declared in robots.txt on another host: skipped, never fetched (security phase 6). */
    sitemaps_skipped_offsite?: string[];
    render_check: boolean;
    render_status?: string;
    external_sources_checked: number;
    audited_urls?: string[];
    external_corroboration?: "skipped_by_user" | "unavailable" | "performed" | "not_run";
  };
  execution: {
    partial: boolean;
    missing_categories?: string[];
    unavailable_categories?: string[];
    unavailable_checks?: UnavailableCheck[];
    skipped_checks?: UnavailableCheck[];
    failed_pages?: string[];
    /** Pages larger than 2 MB, analysed on their first 2 MB only. Informational (security phase 6). */
    truncated_pages?: string[];
    errors?: string[];
    runtime_seconds?: number;
    note?: string;
  };
  readiness?: { score: number; band: string; dimensions: Record<Category, number>; method: string };
  checks?: AuditCheck[];
}

export interface AuditCheck {
  id: string;
  category: Category;
  check: string;
  status: "passed" | "failed" | "unavailable" | "inconclusive";
  raw_status: string;
  severity: Severity | null;
  confidence: number | null;
  source_urls: string[];
  recorded_at: string;
  provenance: { stage: Category; method: string };
  evidence: string;
}

export interface Intelligence {
  model: string;
  overall: number | null;
  categories: Record<string, { score: number | null; assessed: boolean; checks_assessed: number; checks_expected: number;
    coverage: number; unavailable: string[]; inconclusive: string[]; missing_confidence?: string[];
    penalties: { check: string; severity: Severity; confidence: number; penalty: number; source_urls: string[] }[] }>;
  evidence_coverage: { observed: number; unavailable: number; inconclusive: number; mean_confidence: number | null };
  method: string;
}

export interface AgentRecommendation {
  id: string; check_id: string; category: string; issue: string; evidence: string; source_url: string;
  severity: Severity; confidence: number; expected_benefit: string; implementation_difficulty: string; estimated_effort: string;
  implementation_steps: string[]; example: string | null; verification_method: string; dependencies: string[];
  ai_generated_steps?: boolean;
}

export interface AgentAnalysis {
  model: string; provider: string; status?: string; agent_status: Record<string, string>;
  progress: { completed: number; total: number }; recommendations: AgentRecommendation[];
  action_plan: { groups: Record<string, { recommendation_id: string; estimated_effort: string; dependencies: string[] }[]>; note: string };
  evidence_note: string; token_usage?: { input: number; output: number };
}

export interface AssistantAnswer { answer: string; citations: string[]; provider?: string }

export interface CompareItem {
  fingerprint: string;
  title: string;
  category: Category;
  severity: Severity;
  confidence: number;
  affected_pages: string[];
  priority_score: number | null;
  previous_severity?: Severity;
  severity_changed?: boolean;
  reason?: string;
  side?: "base" | "target";
}

export interface CompareResult {
  base: Pick<Audit, "id" | "url" | "status" | "created_at" | "readiness_score">;
  target: Pick<Audit, "id" | "url" | "status" | "created_at" | "readiness_score">;
  readiness_delta: number | null;
  counts: Record<"persistent" | "new" | "resolved" | "inconclusive", number>;
  caveats: string[];
  persistent: CompareItem[];
  new: CompareItem[];
  resolved: CompareItem[];
  inconclusive: CompareItem[];
}

export interface PublicConfig {
  max_pages_cap: number;
  default_max_pages: number;
  allowed_ports: number[];
  max_concurrent_jobs: number;
  max_queued_jobs: number;
  runtime_limit_seconds: number;
  rendering_enabled: boolean;
  priority_model: string;
  engine_version: string;
  external_corroboration_available: boolean;
}

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public requestId?: string,
    public details?: { field: string; message: string }[],
  ) {
    super(message);
    this.name = "ApiError";
  }
}

const BASE = "/api";
let csrfToken = "";
export interface AuthUser { id: string; email: string; display_name: string; created_at: string }
export interface AuthSession { user: AuthUser; csrf_token: string; expires_at?: string }

function rememberSession(session: AuthSession): AuthSession {
  csrfToken = session.csrf_token;
  return session;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(BASE + path, {
      ...init,
      headers: { Accept: "application/json", ...(init?.body ? { "Content-Type": "application/json" } : {}),
        ...(init?.method && init.method !== "GET" && csrfToken ? { "X-CSRF-Token": csrfToken } : {}), ...init?.headers },
    });
  } catch {
    throw new ApiError(0, "network_error", "The API could not be reached. Check that the backend is running.");
  }
  const text = await response.text();
  let body: unknown = null;
  try {
    body = text ? JSON.parse(text) : null;
  } catch {
    body = null;
  }
  if (!response.ok) {
    if (response.status === 401 && !path.startsWith("/auth/login")) window.dispatchEvent(new Event("brand-auth-expired"));
    const err = (body as { error?: { code?: string; message?: string; request_id?: string; details?: never } } | null)?.error;
    throw new ApiError(
      response.status,
      err?.code ?? "http_error",
      err?.message ?? `Request failed with status ${response.status}.`,
      err?.request_id ?? response.headers.get("X-Request-ID") ?? undefined,
      err?.details,
    );
  }
  return body as T;
}

export const api = {
  me: () => request<AuthSession>("/auth/me").then(rememberSession),
  register: (email: string, displayName: string, password: string) => request<AuthSession>("/auth/register", {
    method: "POST", body: JSON.stringify({ email, display_name: displayName, password }),
  }).then(rememberSession),
  login: (email: string, password: string) => request<AuthSession>("/auth/login", {
    method: "POST", body: JSON.stringify({ email, password }),
  }).then(rememberSession),
  logout: async () => { const result = await request<{ status: string }>("/auth/logout", { method: "POST" }); csrfToken = ""; return result; },
  updateProfile: (displayName: string) => request<AuthUser>("/auth/profile", {
    method: "PATCH", body: JSON.stringify({ display_name: displayName }),
  }),
  changePassword: async (currentPassword: string, newPassword: string) => {
    const result = await request<{ status: string }>("/auth/password", {
      method: "POST", body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
    }); csrfToken = ""; return result;
  },
  config: () => request<PublicConfig>("/config"),
  createAudit: (url: string, maxPages: number, externalCorroboration = false) =>
    request<Audit>("/audits", {
      method: "POST",
      body: JSON.stringify({ url, max_pages: maxPages, external_corroboration: externalCorroboration }),
    }),
  listAudits: (params: { status?: string; q?: string; host?: string; limit?: number; offset?: number } = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "") qs.set(k, String(v));
    });
    return request<{ items: Audit[]; total: number; limit: number; offset: number }>(`/audits?${qs}`);
  },
  getAudit: (id: string) => request<Audit>(`/audits/${encodeURIComponent(id)}`),
  cancelAudit: (id: string) => request<Audit>(`/audits/${encodeURIComponent(id)}/cancel`, { method: "POST" }),
  findings: (id: string) => request<{ items: Finding[]; total: number }>(`/audits/${encodeURIComponent(id)}/findings`),
  report: (id: string) => request<{ audit: Audit; report: EngineReport; intelligence?: Intelligence }>(`/audits/${encodeURIComponent(id)}/report`),
  intelligence: (id: string) => request<Intelligence>(`/audits/${encodeURIComponent(id)}/intelligence`),
  recommendations: (id: string) => request<AgentAnalysis>(`/audits/${encodeURIComponent(id)}/recommendations`),
  enhanceRecommendations: (id: string) => request<AgentAnalysis>(`/audits/${encodeURIComponent(id)}/recommendations/enhance`, { method: "POST" }),
  askAssistant: (id: string, question: string) => request<AssistantAnswer>(`/audits/${encodeURIComponent(id)}/assistant`,
    { method: "POST", body: JSON.stringify({ question }) }),
  conversation: (id: string) => request<{ items: { id: string; role: "user" | "assistant"; content: string;
    citations: string[]; created_at: string }[] }>(`/audits/${encodeURIComponent(id)}/conversation`),
  compare: (base: string, target: string) =>
    request<CompareResult>(`/compare?base=${encodeURIComponent(base)}&target=${encodeURIComponent(target)}`),
  competitors: () => request<{ items: Competitor[] }>("/competitors"),
  addCompetitor: (url: string, label: string) => request<Competitor>("/competitors", {
    method: "POST", body: JSON.stringify({ url, label }),
  }),
  removeCompetitor: (id: string) => request<{ status: string }>(`/competitors/${encodeURIComponent(id)}`, { method: "DELETE" }),
  auditCompetitor: (id: string) => request<Audit>(`/competitors/${encodeURIComponent(id)}/audit`, { method: "POST" }),
  compareCompetitor: (base: string, target: string) => request<CompetitiveView>(`/competitors/compare?base=${encodeURIComponent(base)}&target=${encodeURIComponent(target)}`),
  competitorExportUrl: (base: string, target: string, format: "csv" | "pdf") =>
    `${BASE}/competitors/compare.${format}?base=${encodeURIComponent(base)}&target=${encodeURIComponent(target)}`,
  timeline: (host: string, start?: string, end?: string) => {
    const q = new URLSearchParams({ host }); if (start) q.set("start", start); if (end) q.set("end", end);
    return request<Timeline>(`/analytics/timeline?${q}`);
  },
  timelineExportUrl: (host: string, format: "csv" | "pdf", start?: string, end?: string) => {
    const q = new URLSearchParams({ host }); if (start) q.set("start", start); if (end) q.set("end", end);
    return `${BASE}/analytics/timeline.${format}?${q}`;
  },
  watchlist: () => request<{ items: WatchedSite[] }>("/watchlist"),
  addWatch: (url: string, frequency: WatchedSite["frequency"]) => request<WatchedSite>("/watchlist", {
    method: "POST", body: JSON.stringify({ url, frequency }),
  }),
  updateWatch: (id: string, frequency: WatchedSite["frequency"], enabled: boolean) => request<WatchedSite>(`/watchlist/${encodeURIComponent(id)}`, {
    method: "PATCH", body: JSON.stringify({ frequency, enabled }),
  }),
  removeWatch: (id: string) => request<{ status: string }>(`/watchlist/${encodeURIComponent(id)}`, { method: "DELETE" }),
  runWatch: (id: string) => request<Audit>(`/watchlist/${encodeURIComponent(id)}/run`, { method: "POST" }),
  cancelWatch: (id: string) => request<{ status: string }>(`/watchlist/${encodeURIComponent(id)}/cancel`, { method: "POST" }),
  notifications: () => request<{ items: Notification[] }>("/notifications"),
  readNotification: (id: string) => request<{ status: string }>(`/notifications/${encodeURIComponent(id)}/read`, { method: "POST" }),
  exportUrl: (id: string, format: "json" | "pdf") => `${BASE}/audits/${encodeURIComponent(id)}/report.${format}`,
};

export const ACTIVE_STATUSES: AuditStatus[] = ["queued", "running"];
export const isActive = (s: AuditStatus) => ACTIVE_STATUSES.includes(s);
export const hasReport = (a: Audit) => a.report_version !== null && (a.status === "completed" || a.status === "partial");
