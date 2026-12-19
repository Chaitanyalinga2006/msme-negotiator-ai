# System Architecture — MSME Negotiator AI

## 1. High-Level Architecture

```text
+-------------------------------------------------------------------------+
|                    React + TypeScript + Tailwind UI                     |
|  Dashboard | Two-Deal Demo | Negotiation AI | Counteroffer | Memory     |
|  Sends X-Business-Id & X-Business-Key on every workspace API call       |
+------------------------------------+------------------------------------+
                                     | REST (JSON / CSV)
                                     v
+-------------------------------------------------------------------------+
|                       Python FastAPI Backend (Async)                    |
|                                                                         |
|  +------------------+   +--------------------+   +-------------------+  |
|  | Security Layer   |   | Negotiation Agent  |   | Seed & Demo       |  |
|  | Business Scoping |   | Orchestrator       |   | Isolation Layer   |  |
|  +------------------+   +----+----------+----+   +-------------------+  |
|                              |          |                               |
|                +-------------+          +-------------+                 |
|                v                                      v                 |
|  +---------------------------+          +----------------------------+  |
|  | MemoryService             |          | GroqService                |  |
|  | (hindsight-client SDK)    |          | (AsyncGroq LPU Inference)  |  |
|  | acreate_bank / aretain    |          | llama-3.3-70b-versatile    |  |
|  | arecall / areflect        |          | Strict JSON Strategy Output|  |
|  +-------------+-------------+          +--------------+-------------+  |
+----------------|---------------------------------------|----------------+
                 |                                       |
                 v                                       v
+----------------------------------+    +---------------------------------+
| Hindsight Memory Engine          |    | Groq Cloud API                  |
| Per-Business Isolated Banks      |    | High-speed reasoning & drafting |
| (msme-<business>-<id>)           |    +---------------------------------+
+----------------------------------+
                 ^
                 | Operational Telemetry & Transactional Records
+-------------------------------------------------------------------------+
|                        PostgreSQL (SQLAlchemy Async)                    |
|  businesses | suppliers | deals | negotiation_messages | memory_audit   |
+-------------------------------------------------------------------------+
```

## 2. Core Data Flow (Negotiation Agent Pipeline)

Implemented in `backend/app/services/negotiation_agent.py` (`NegotiationAgentService.analyze_negotiation`):

1. **User Input & Business Context**: Validates quote parameters (`supplier_id`, `item_name`, `quantity`, `quoted_price`, `target_price`) and loads business preferences (`negotiation_style`, `target_margin_pct`, `max_price_tolerance_pct`, `preferred_payment_terms`).
2. **Hindsight Bank Provisioning**: Ensures the business's dedicated Hindsight bank (`business.hindsight_bank_id`) exists via `MemoryService.ensure_business_bank`.
3. **Hindsight Recall (`arecall`)**: Queries the business's bank using supplier tags (`supplier:<slug>`) and semantic/TEMPR retrieval across `world`, `experience`, and `observation` fact types.
4. **Hindsight Reflect (`areflect`)**: Synthesizes historical pricing patterns, concessions, and negotiation posture into a grounded reflection.
5. **Historical Price Extraction**: `MemoryService.extract_previous_negotiated_price` extracts the prior settled price strictly from retrieved Hindsight memory metadata/text/reflection.
6. **Groq LLM Reasoning (`GroqService.generate_negotiation_strategy`)**: Feeds business rules, current quote, previous negotiated price, Hindsight memories, and reflection to `llama-3.3-70b-versatile` (`response_format={"type": "json_object"}`) to produce:
   - `opening_counteroffer`, `recommended_counteroffer`, `walk_away_price`
   - Evidence-backed `reasoning` and `evidence_points`
   - `non_price_levers` and `draft_reply_to_supplier`
7. **Persistence & Retention**: Saves deal state and conversation turns in PostgreSQL and retains the active quote evaluation (and later final outcome via `PATCH /api/deals/{deal_id}/outcome`) into Hindsight (`aretain`).

## 3. Multi-Tenant Business Data Separation

- **Database Isolation**: Every `Supplier`, `Deal`, `NegotiationMessage`, and `MemoryAuditLog` row carries a foreign-key `business_id`. Route dependencies (`get_current_business` in `backend/app/core/security.py`) require `X-Business-Id` (and verify `X-Business-Key` via HMAC-SHA256 hash comparison when supplied) and filter all queries by `business.id`.
- **Hindsight Memory Bank Isolation**: Each business receives a unique `hindsight_bank_id` (e.g., `msme-abc-manufacturing-demo` vs `msme-nova-parts-8f3a12bc`). Cross-business recall is structurally impossible because every Hindsight call targets only that business's `bank_id`.
- **Demo vs Real Data Separation**: `Business`, `Supplier`, and `Deal` tables include an explicit `is_demo` boolean flag, and demo Hindsight records are tagged `"demo"`.
