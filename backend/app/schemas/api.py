from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field


# --- Health & Diagnostics ---
class ServiceStatus(BaseModel):
    configured: bool
    reachable: bool
    authenticated: bool = False
    operational: bool = False
    status: str
    detail: str


class SystemDiagnosticsResponse(BaseModel):
    app_name: str
    environment: str
    backend_status: str = "Online"
    database_engine: str
    database: ServiceStatus
    hindsight: ServiceStatus
    llm_provider: ServiceStatus
    active_llm_provider: str
    active_llm_model: str
    groq: ServiceStatus
    active_groq_model: str


# --- Business Schemas ---
class BusinessCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    industry: str = Field(default="Manufacturing", min_length=2, max_length=120)
    location: str = Field(default="India", min_length=2, max_length=120)
    currency: str = Field(default="₹", min_length=1, max_length=10)
    negotiation_style: Literal[
        "collaborative-firm", "aggressive-cost", "relationship-first"
    ] = "collaborative-firm"
    target_margin_pct: float = Field(default=18.0, ge=0.0, le=90.0)
    max_price_tolerance_pct: float = Field(default=5.0, ge=0.0, le=100.0)
    preferred_payment_terms: str = Field(default="Net 45", min_length=2, max_length=120)
    is_demo: bool = False


class BusinessUpdate(BaseModel):
    industry: str | None = Field(default=None, min_length=2, max_length=120)
    location: str | None = Field(default=None, min_length=2, max_length=120)
    currency: str | None = Field(default=None, min_length=1, max_length=10)
    negotiation_style: Literal[
        "collaborative-firm", "aggressive-cost", "relationship-first"
    ] | None = None
    target_margin_pct: float | None = Field(default=None, ge=0.0, le=90.0)
    max_price_tolerance_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    preferred_payment_terms: str | None = Field(default=None, min_length=2, max_length=120)


class BusinessResponse(BaseModel):
    id: str
    name: str
    industry: str
    location: str
    currency: str
    negotiation_style: str
    target_margin_pct: float
    max_price_tolerance_pct: float
    preferred_payment_terms: str
    hindsight_bank_id: str
    is_demo: bool
    workspace_key: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# --- Supplier Schemas ---
class SupplierCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    category: str = Field(default="Components", min_length=2, max_length=120)
    contact_email: str = Field(default="", max_length=150)
    contact_phone: str = Field(default="", max_length=50)
    payment_terms: str = Field(default="Net 30", max_length=100)
    lead_time_days: int = Field(default=14, ge=1, le=365)
    reliability_score: float = Field(default=85.0, ge=0.0, le=100.0)
    notes: str = Field(default="")
    is_demo: bool = False


class SupplierUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    category: str | None = Field(default=None, min_length=2, max_length=120)
    contact_email: str | None = Field(default=None, max_length=150)
    contact_phone: str | None = Field(default=None, max_length=50)
    payment_terms: str | None = Field(default=None, max_length=100)
    lead_time_days: int | None = Field(default=None, ge=1, le=365)
    reliability_score: float | None = Field(default=None, ge=0.0, le=100.0)
    notes: str | None = None


class SupplierResponse(BaseModel):
    id: str
    business_id: str
    name: str
    category: str
    contact_email: str
    contact_phone: str
    payment_terms: str
    lead_time_days: int
    reliability_score: float
    notes: str
    is_demo: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# --- Deal & Negotiation Schemas ---
class DealCreate(BaseModel):
    supplier_id: str
    title: str = Field(..., min_length=2, max_length=200)
    item_name: str = Field(default="Industrial Component", min_length=2, max_length=160)
    unit: str = Field(default="unit", min_length=1, max_length=40)
    quantity: float = Field(default=100.0, gt=0)
    quoted_price: float = Field(..., gt=0)
    target_price: float = Field(..., gt=0)
    payment_terms: str | None = Field(default=None, max_length=100)
    delivery_days: int | None = Field(default=None, ge=1, le=365)
    idempotency_key: str | None = Field(default=None, max_length=120)
    is_demo: bool = False


class DealOutcomeUpdate(BaseModel):
    status: Literal["open", "negotiating", "closed_won", "closed_lost"]
    final_price: float | None = Field(default=None, gt=0)
    payment_terms: str | None = Field(default=None, max_length=100)
    delivery_days: int | None = Field(default=None, ge=1, le=365)
    outcome_notes: str = Field(default="")
    retain_to_hindsight: bool = True


class NegotiationMessageResponse(BaseModel):
    id: str
    deal_id: str
    business_id: str
    role: str
    content: str
    quoted_price: float | None = None
    counteroffer_price: float | None = None
    metadata_json: dict[str, Any] | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class DealResponse(BaseModel):
    id: str
    session_id: str
    business_id: str
    supplier_id: str
    supplier_name: str | None = None
    title: str
    item_name: str
    unit: str
    quantity: float
    quoted_price: float
    target_price: float
    ai_recommended_counteroffer: float | None = None
    final_price: float | None = None
    status: str
    payment_terms: str | None = None
    delivery_days: int | None = None
    ai_reasoning: str | None = None
    retrieved_memory_summary: str | None = None
    outcome_notes: str | None = None
    hindsight_retained: bool
    hindsight_document_id: str | None = None
    is_demo: bool
    created_at: datetime
    updated_at: datetime
    closed_at: datetime | None = None

    model_config = {"from_attributes": True}


class DealDetailResponse(DealResponse):
    messages: list[NegotiationMessageResponse] = []


# --- AI Negotiation Agent Pipeline Schemas ---
class NegotiationAnalyzeRequest(BaseModel):
    deal_id: str | None = None
    session_id: str | None = None
    idempotency_key: str | None = Field(default=None, max_length=120)
    supplier_id: str
    item_name: str = Field(default="Precision Component", min_length=2, max_length=160)
    quantity: float = Field(default=100.0, gt=0)
    unit: str = Field(default="unit", min_length=1, max_length=40)
    quoted_price: float = Field(..., gt=0)
    target_price: float | None = Field(default=None, gt=0)
    supplier_message: str = Field(
        default="",
        description="Latest supplier quote or negotiation message",
    )
    payment_terms: str | None = None
    delivery_days: int | None = Field(default=None, ge=1, le=365)
    create_or_update_deal: bool = True
    is_demo: bool = False


class RetrievedMemoryItem(BaseModel):
    memory_id: str | None = None
    memory_type: str = "experience"
    text: str
    context: str | None = None
    occurred_at: str | None = None
    relevance_score: float | None = None
    metadata: dict[str, Any] | None = None


class CounterofferLadder(BaseModel):
    opening_counteroffer: float
    recommended_counteroffer: float
    target_price: float
    walk_away_price: float
    acceptable_range_min: float
    acceptable_range_max: float
    justification: str
    risk_level: Literal["low", "medium", "high"] = "medium"
    confidence_level: Literal["low", "medium", "high"] = "medium"
    expected_savings_per_unit: float
    expected_total_savings: float


class ReasoningBreakdown(BaseModel):
    historical_facts: list[str]
    ai_estimates: list[str]
    memory_influence_summary: str


class NegotiationAnalyzeResponse(BaseModel):
    deal_id: str | None = None
    session_id: str
    business_id: str
    business_name: str
    supplier_id: str
    supplier_name: str
    current_quoted_price: float
    previous_negotiated_price: float | None = None
    price_delta_vs_previous: float | None = None
    price_delta_pct: float | None = None
    hindsight_bank_id: str
    memory_retrieval_status: str
    ai_execution_status: str
    retrieved_memories: list[RetrievedMemoryItem]
    hindsight_reflection: str
    counteroffer: CounterofferLadder
    recommended_strategy: str
    reasoning: str
    reasoning_breakdown: ReasoningBreakdown
    evidence_points: list[str]
    non_price_levers: list[str]
    draft_reply_to_supplier: str
    confidence_score: float
    llm_provider_used: str
    llm_model_used: str
    groq_model_used: str
    pipeline_trace: list[dict[str, Any]]


# --- Counteroffer Simulator Schema ---
class CounterofferSimulateRequest(BaseModel):
    supplier_id: str
    quoted_price: float = Field(..., gt=0)
    target_price: float = Field(..., gt=0)
    quantity: float = Field(default=100.0, gt=0)
    payment_terms: str = Field(default="Net 45")
    bulk_discount_lever: bool = True
    early_payment_lever: bool = False


# --- Memory API Schemas ---
class MemoryRetainRequest(BaseModel):
    content: str = Field(..., min_length=5)
    context: str = Field(default="manual-negotiation-note")
    supplier_id: str | None = None
    deal_id: str | None = None
    tags: list[str] = []


class MemoryQueryRequest(BaseModel):
    query: str = Field(..., min_length=2)
    supplier_name: str | None = None
    budget: Literal["low", "mid", "high"] = "mid"
    max_tokens: int = Field(default=2048, ge=128, le=8192)


class MemoryAuditLogResponse(BaseModel):
    id: str
    business_id: str
    deal_id: str | None = None
    supplier_id: str | None = None
    operation: str
    bank_id: str
    query_or_summary: str
    result_count: int
    status: str
    latency_ms: float
    error_detail: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}
