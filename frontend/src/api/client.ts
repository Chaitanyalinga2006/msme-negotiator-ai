import type {
  Business,
  DashboardData,
  Deal,
  MemoryAuditLog,
  NegotiationAnalysis,
  RetrievedMemoryItem,
  SecondDealDemoResult,
  Supplier,
  SystemDiagnostics,
} from "../types";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "";

export class ApiError extends Error {
  status: number;
  service?: string;
  code?: string;

  constructor(message: string, status: number, service?: string, code?: string) {
    super(message);
    this.status = status;
    this.service = service;
    this.code = code;
  }
}

interface WorkspaceCredentials {
  businessId?: string;
  workspaceKey?: string | null;
}

let activeCredentials: WorkspaceCredentials = {};

export function setWorkspaceCredentials(creds: WorkspaceCredentials) {
  activeCredentials = creds;
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };

  if (activeCredentials.businessId) {
    headers["X-Business-Id"] = activeCredentials.businessId;
  }
  if (activeCredentials.workspaceKey) {
    headers["X-Business-Key"] = activeCredentials.workspaceKey;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    let service: string | undefined;
    let code: string | undefined;
    try {
      const errBody = await res.json();
      detail = errBody.detail || errBody.message || detail;
      service = errBody.service;
      code = errBody.error;
    } catch {
      // keep default detail
    }
    throw new ApiError(detail, res.status, service, code);
  }

  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

export const api = {
  getHealth: () => request<SystemDiagnostics>("/api/health"),

  listBusinesses: () => request<Business[]>("/api/businesses"),
  createBusiness: (payload: {
    name: string;
    industry: string;
    location: string;
    currency: string;
    negotiation_style: string;
    target_margin_pct: number;
    max_price_tolerance_pct: number;
    preferred_payment_terms: string;
  }) => request<Business>("/api/businesses", { method: "POST", body: JSON.stringify(payload) }),
  updateCurrentBusiness: (payload: Partial<Business>) =>
    request<Business>("/api/businesses/current", { method: "PATCH", body: JSON.stringify(payload) }),

  listSuppliers: () => request<Supplier[]>("/api/suppliers"),
  createSupplier: (payload: Partial<Supplier> & { name: string }) =>
    request<Supplier>("/api/suppliers", { method: "POST", body: JSON.stringify(payload) }),
  deleteSupplier: (id: string) => request<void>(`/api/suppliers/${id}`, { method: "DELETE" }),

  listDeals: () => request<Deal[]>("/api/deals"),
  getDeal: (id: string) => request<Deal>(`/api/deals/${id}`),
  createDeal: (payload: {
    supplier_id: string;
    title: string;
    item_name: string;
    unit: string;
    quantity: number;
    quoted_price: number;
    target_price: number;
    payment_terms?: string;
    delivery_days?: number;
  }) => request<Deal>("/api/deals", { method: "POST", body: JSON.stringify(payload) }),
  recordDealOutcome: (
    dealId: string,
    payload: {
      status: "open" | "negotiating" | "closed_won" | "closed_lost";
      final_price?: number;
      payment_terms?: string;
      outcome_notes: string;
      retain_to_hindsight: boolean;
    }
  ) =>
    request<Deal>(`/api/deals/${dealId}/outcome`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  analyzeNegotiation: (payload: {
    deal_id?: string;
    supplier_id: string;
    item_name: string;
    quantity: number;
    unit: string;
    quoted_price: number;
    target_price?: number;
    supplier_message: string;
    payment_terms?: string;
    create_or_update_deal: boolean;
  }) =>
    request<NegotiationAnalysis>("/api/negotiations/analyze", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  simulateCounteroffer: (payload: {
    supplier_id: string;
    quoted_price: number;
    target_price: number;
    quantity: number;
    payment_terms: string;
    bulk_discount_lever: boolean;
    early_payment_lever: boolean;
  }) =>
    request<{
      business_id: string;
      supplier_id: string;
      supplier_name: string;
      currency: string;
      quoted_price: number;
      target_price: number;
      previous_negotiated_price?: number | null;
      hindsight_status: string;
      memories_used: number;
      rounds: Array<{
        round: number;
        label: string;
        price: number;
        savings_per_unit: number;
        total_savings: number;
        tactic: string;
      }>;
    }>("/api/negotiations/simulate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  provisionMemoryBank: () => request<{ bank_id: string }>("/api/memory/provision", { method: "POST" }),
  retainMemory: (payload: { content: string; context: string; supplier_id?: string; tags?: string[] }) =>
    request<{ success: boolean; bank_id: string; items_count: number }>("/api/memory/retain", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  recallMemories: (payload: { query: string; supplier_name?: string; budget?: "low" | "mid" | "high" }) =>
    request<{ bank_id: string; results: RetrievedMemoryItem[] }>("/api/memory/recall", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  reflectMemories: (payload: { query: string; supplier_name?: string; budget?: "low" | "mid" | "high" }) =>
    request<{ bank_id: string; text: string }>("/api/memory/reflect", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listMemoryItems: () =>
    request<{
      bank_id: string;
      items: Array<{ id: string; text: string; type: string; context?: string; tags: string[]; created_at: string }>;
    }>("/api/memory/items"),
  getMemoryAnalytics: () =>
    request<{
      business_id: string;
      business_name: string;
      hindsight_bank_id: string;
      isolation_mode: string;
      operations_breakdown: Array<{
        operation: string;
        status: string;
        count: number;
        avg_latency_ms: number;
        total_items: number;
      }>;
      recent_operations: MemoryAuditLog[];
    }>("/api/memory/analytics"),

  getDashboard: () => request<DashboardData>("/api/reports/dashboard"),
  getExportCsvUrl: () => `${API_BASE}/api/reports/export.csv`,

  setupDemo: () =>
    request<{
      business: Business;
      primary_supplier: Supplier;
      hindsight_provisioned: boolean;
      hindsight_detail: string;
    }>("/api/demo/setup", { method: "POST" }),
  runFirstDealDemo: () =>
    request<{
      step: string;
      business_name: string;
      supplier_name: string;
      deal_id: string;
      session_id: string;
      original_quotation: number;
      quoted_price: number;
      target_price: number;
      final_negotiated_price: number;
      database_persistence_status: string;
      database_engine: string;
      hindsight_bank_id: string;
      memory_retention_status: string;
      retained_memory_info: { document_id?: string; items_count?: number; summary: string };
      execution_timestamp: string;
      business_id: string;
      supplier_id: string;
      workspace_key: string;
    }>("/api/demo/first-deal", { method: "POST" }),
  runSecondDealDemo: (quotedPrice = 110) =>
    request<SecondDealDemoResult>("/api/demo/second-deal", {
      method: "POST",
      body: JSON.stringify({ quoted_price: quotedPrice }),
    }),
  resetDemo: () => request<{ status: string }>("/api/demo/reset", { method: "POST" }),
};
