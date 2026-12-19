# Memory Architecture — PostgreSQL vs Hindsight Separation

MSME Negotiator AI strictly separates transactional system-of-record storage from semantic/episodic AI memory.

## 1. Responsibility Split

| Concern | Store | Purpose |
| :--- | :--- | :--- |
| **PostgreSQL** (`SQLAlchemy Async`) | Relational tables (`businesses`, `suppliers`, `deals`, `negotiation_messages`, `memory_audit_logs`) | Authoritative business workspaces, supplier master data, deal sessions, quotations, counteroffers, final outcomes, idempotency keys, and Hindsight latency/status audit logs. |
| **Hindsight** (`hindsight-client`) | Per-business isolated Memory Banks (`business.hindsight_bank_id`) | Persistent episodic & semantic memory: negotiation conversations, settled price benchmarks, concessions, business policies, supplier behavioral patterns, TEMPR multi-arm recall, and LLM-synthesized reflection. |

## 2. Service Methods (`MemoryService`)

- `get_or_create_business_bank()` -> `client.acreate_bank(...)`
- `retain_negotiation_memory()` -> `client.aretain(..., update_mode="replace")` with deterministic `document_id`
- `recall_supplier_memory()` -> `client.arecall(..., tags=["supplier:<slug>"], tags_match="any_strict")`
- `reflect_on_negotiation_history()` -> `client.areflect(..., include_facts=True)`
- `retrieve_business_preferences()` -> `client.arecall(..., tags=["business-preferences"])`

## 3. Isolation Guarantees

1. **Business Isolation**: Every business has a unique `hindsight_bank_id` (`msme-<slug>-<id>`). Recall and reflect queries never cross bank boundaries.
2. **Supplier Isolation**: Memories carry `supplier:<slug>` tags and `ORGANIZATION` entities; supplier recall uses `tags_match="any_strict"`.
3. **No Silent Substitution**: When Hindsight is unreachable or unconfigured, `MemoryService` raises `HindsightServiceError` (HTTP `503`) rather than falling back to local JSON or SQL chat history.
