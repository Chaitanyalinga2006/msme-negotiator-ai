export interface ServiceStatus {
  configured: boolean;
  reachable: boolean;
  authenticated?: boolean;
  operational?: boolean;
  status: string;
  detail: string;
}

export interface SystemDiagnostics {
  app_name: string;
  environment: string;
  backend_status?: string;
  database_engine?: string;
  database: ServiceStatus;
  hindsight: ServiceStatus;
  llm_provider?: ServiceStatus;
  active_llm_provider?: string;
  active_llm_model?: string;
  groq: ServiceStatus;
  active_groq_model: string;
}

export interface Business {
  id: string;
  name: string;
  industry: string;
  location: string;
  currency: string;
  negotiation_style: "collaborative-firm" | "aggressive-cost" | "relationship-first";
  target_margin_pct: number;
  max_price_tolerance_pct: number;
  preferred_payment_terms: string;
  hindsight_bank_id: string;
  is_demo: boolean;
  workspace_key?: string | null;
  created_at: string;
  updated_at: string;
}

export interface Supplier {
  id: string;
  business_id: string;
  name: string;
  category: string;
  contact_email: string;
  contact_phone: string;
  payment_terms: string;
  lead_time_days: number;
  reliability_score: number;
  notes: string;
  is_demo: boolean;
  created_at: string;
  updated_at: string;
}

export interface NegotiationMessage {
  id: string;
  deal_id: string;
  business_id: string;
  role: "supplier" | "buyer" | "ai_agent" | "system";
  content: string;
  quoted_price?: number | null;
  counteroffer_price?: number | null;
  metadata_json?: Record<string, unknown> | null;
  created_at: string;
}

export interface Deal {
  id: string;
  session_id?: string;
  business_id: string;
  supplier_id: string;
  supplier_name?: string | null;
  title: string;
  item_name: string;
  unit: string;
  quantity: number;
  quoted_price: number;
  target_price: number;
  ai_recommended_counteroffer?: number | null;
  final_price?: number | null;
  status: "open" | "negotiating" | "closed_won" | "closed_lost";
  payment_terms?: string | null;
  delivery_days?: number | null;
  ai_reasoning?: string | null;
  retrieved_memory_summary?: string | null;
  outcome_notes?: string | null;
  hindsight_retained: boolean;
  hindsight_document_id?: string | null;
  is_demo: boolean;
  created_at: string;
  updated_at: string;
  closed_at?: string | null;
  messages?: NegotiationMessage[];
}

export interface RetrievedMemoryItem {
  memory_id?: string | null;
  memory_type: string;
  text: string;
  context?: string | null;
  occurred_at?: string | null;
  relevance_score?: number | null;
  metadata?: Record<string, string> | null;
}

export interface CounterofferLadder {
  opening_counteroffer: number;
  recommended_counteroffer: number;
  target_price: number;
  walk_away_price: number;
  acceptable_range_min?: number;
  acceptable_range_max?: number;
  justification?: string;
  risk_level?: "low" | "medium" | "high";
  confidence_level?: "low" | "medium" | "high";
  expected_savings_per_unit: number;
  expected_total_savings: number;
}

export interface ReasoningBreakdown {
  historical_facts: string[];
  ai_estimates: string[];
  memory_influence_summary: string;
}

export interface NegotiationAnalysis {
  deal_id?: string | null;
  session_id?: string;
  business_id: string;
  business_name: string;
  supplier_id: string;
  supplier_name: string;
  current_quoted_price: number;
  previous_negotiated_price?: number | null;
  price_delta_vs_previous?: number | null;
  price_delta_pct?: number | null;
  hindsight_bank_id: string;
  memory_retrieval_status?: string;
  ai_execution_status?: string;
  retrieved_memories: RetrievedMemoryItem[];
  hindsight_reflection: string;
  counteroffer: CounterofferLadder;
  recommended_strategy?: string;
  reasoning: string;
  reasoning_breakdown?: ReasoningBreakdown;
  evidence_points: string[];
  non_price_levers: string[];
  draft_reply_to_supplier: string;
  confidence_score: number;
  llm_provider_used?: string;
  llm_model_used?: string;
  groq_model_used: string;
  pipeline_trace: Array<Record<string, unknown>>;
}

export interface MemoryAuditLog {
  id: string;
  business_id: string;
  deal_id?: string | null;
  supplier_id?: string | null;
  operation: string;
  bank_id: string;
  query_or_summary: string;
  result_count: number;
  status: string;
  latency_ms: number;
  error_detail?: string | null;
  created_at: string;
}

export interface DashboardData {
  business: {
    id: string;
    name: string;
    currency: string;
    hindsight_bank_id: string;
    negotiation_style: string;
    is_demo: boolean;
  };
  kpis: {
    total_deals: number;
    active_deals: number;
    closed_won_deals: number;
    total_suppliers: number;
    total_savings: number;
    avg_concession_pct: number;
    hindsight_retains: number;
    hindsight_recalls: number;
    hindsight_reflects: number;
  };
  deal_timeline: Array<{
    id: string;
    title: string;
    supplier_name: string;
    quoted_price: number;
    target_price: number;
    recommended_counteroffer?: number | null;
    final_price?: number | null;
    effective_price?: number | null;
    savings: number;
    status: string;
    hindsight_retained: boolean;
    created_at: string;
  }>;
  supplier_breakdown: Array<{
    supplier_id: string;
    supplier_name: string;
    category: string;
    deals_count: number;
    won_count: number;
    last_negotiated_price?: number | null;
    total_savings: number;
    reliability_score: number;
  }>;
}

export interface SecondDealDemoResult {
  step: string;
  session_id?: string;
  current_quotation?: number;
  current_supplier_quote: number;
  previous_negotiated_price?: number | null;
  price_delta_vs_previous?: number | null;
  price_delta_pct?: number | null;
  retrieved_memory: RetrievedMemoryItem[];
  memory_relevance?: Array<{
    memory_id?: string | null;
    memory_type: string;
    relevance_score?: number | null;
  }>;
  hindsight_reflection: string;
  ai_generated_counteroffer: CounterofferLadder;
  recommended_strategy?: string;
  reasoning: string;
  reasoning_breakdown?: ReasoningBreakdown;
  evidence_points: string[];
  non_price_levers: string[];
  draft_reply_to_supplier: string;
  deal_id?: string | null;
  hindsight_bank_id: string;
  memory_retrieval_status?: string;
  ai_execution_status?: string;
  database_persistence_status?: string;
  database_engine?: string;
  llm_provider_used?: string;
  llm_model_used?: string;
  groq_model_used: string;
  pipeline_trace: Array<Record<string, unknown>>;
  execution_timestamp?: string;
}

export type AppTab =
  | "dashboard"
  | "demo"
  | "negotiate"
  | "counteroffer"
  | "suppliers"
  | "deals"
  | "memory"
  | "reports"
  | "settings";
