# Hindsight Memory Engine Integration & Band AI Desktop Usage

## 1. Why Hindsight Instead of Plain RAG or Chat History

Traditional vector RAG or chat transcripts fail in procurement negotiations because supplier relationships evolve across months, quotes, revisions, and payment terms. **Hindsight** (`hindsight-client`) models structured facts (`world`, `experience`, `observation`), links entities (`supplier`, `business`, `item`), indexes temporal progression, and provides **Reflect** synthesis on top of **TEMPR** multi-strategy retrieval.

## 2. Implementation in `MemoryService`

All Hindsight operations live in `backend/app/services/memory_service.py` (`MemoryService`) using the official async `hindsight_client.Hindsight` SDK (`1.3.2`):

| Application Method | SDK / HTTP Call | Purpose in MSME Negotiator AI |
| :--- | :--- | :--- |
| `check_health()` | `GET /health` (+ `aget_version()` fallback) | Verifies live Hindsight readiness (`Connected` / `Disconnected`) |
| `get_or_create_business_bank()` | `await client.acreate_bank(...)` | Creates/retrieves an isolated memory bank per business with custom `retain_mission` and `reflect_mission` |
| `retain_negotiation_memory()` | `await client.aretain(..., update_mode="replace")` | Stores deal transcripts, quoted/target/final prices, concessions, and business preferences with idempotent `document_id`, `metadata`, `entities`, and `tags` |
| `recall_supplier_memory()` | `await client.arecall(..., tags_match="any_strict")` | Retrieves supplier-specific memories (`tags=["supplier:<slug>"]`) with relevance scores |
| `reflect_on_negotiation_history()` | `await client.areflect(..., include_facts=True)` | Reasons over accumulated supplier history to synthesize concession patterns and strategic posture |
| `retrieve_business_preferences()` | `await client.arecall(..., tags=["business-preferences"])` | Recalls stored business margin, tolerance, and payment preferences |
| `list_bank_memories()` | `await client.alist_memories(...)` | Lists memory units inside the active business's bank for auditability |

### Strict Non-Substitution Policy
- `MemoryService` never falls back to local JSON, browser storage, or SQL chat history as a substitute for Hindsight.
- If Hindsight credentials (`HINDSIGHT_API_KEY` for Cloud) or the Hindsight server (`HINDSIGHT_BASE_URL`) are missing or unreachable, `MemoryService` raises `HindsightServiceError` (HTTP `503` with explicit service diagnostics) and logs the failure to `memory_audit_logs`.

## 3. Business & Supplier Isolation

- **Per-Business Bank**: `bank_id = business.hindsight_bank_id`. Business A (`ABC Manufacturing`) and Business B never share a `bank_id`.
- **Per-Supplier Tagging & Entities**: Every retained deal carries:
  - `tags`: `["business:<business_id>", "supplier:<supplier_slug>", "deal:<deal_id>"]`
  - `entities`: `[{"text": supplier.name, "type": "ORGANIZATION"}, {"text": business.name, "type": "ORGANIZATION"}]`
  - `metadata`: string-encoded `quoted_price`, `target_price`, `final_negotiated_price`, `currency`, `status`.

## 4. Two-Negotiation Memory Verification Flow

1. **Deal #1 Retention (`POST /api/demo/first-deal`)**:
   - Retains `ABC Manufacturing` × `XYZ Components`: Quoted `₹100`, Target `₹80`, Final Negotiated `₹90` along with the 4-turn conversation transcript into `msme-abc-manufacturing-demo`.
2. **Deal #2 Recall & Reflect (`POST /api/demo/second-deal`)**:
   - Supplier quotes `₹110` in a new session (even after backend restart).
   - `MemoryService.recall_supplier_memories` and `MemoryService.reflect_negotiation_strategy` query Hindsight.
   - `MemoryService.extract_previous_negotiated_price` extracts `90.0` directly from the retrieved Hindsight memory metadata/text.
   - `GroqService` synthesizes the counteroffer and historical reasoning citing the `₹90` benchmark.

---

## 5. Band AI Desktop Usage (Hackathon Multi-Agent Workflow)

**Band Desktop** (by Band AI) is used as the local multi-agent orchestration board to coordinate specialized engineering agents while developing, testing, and auditing MSME Negotiator AI:

1. **Workspace & Room Setup in Band Desktop**:
   - Open **Band Desktop** and point a room to this repository (`Mark 4 Doom`).
   - Connect local coding/audit agents (e.g., Backend Architect, Hindsight Memory Engineer, Frontend UI Engineer, QA Auditor) into the shared Band room.
2. **Scoped `@mention` Delegation**:
   - Route tasks cleanly via `@mentions` so each agent only ingests relevant context without polluting other agents' contexts:
     - `@backend` owns `backend/app/` (FastAPI, PostgreSQL models, `MemoryService`, `GroqService`).
     - `@frontend` owns `frontend/src/` (React/Tailwind SaaS workspace and Two-Deal Demo UI).
     - `@qa` runs `pytest`, verifies cross-business isolation, and validates the Two-Negotiation Demo against live Hindsight & Groq endpoints.
3. **Persistent Room Timeline & Decisions**:
   - Record architecture decisions (e.g., Hindsight `bank_id` isolation, `llama-3.3-70b-versatile` JSON schema contract, PostgreSQL async schema) in the Band Desktop decision board so any resumed session inherits exact operational context.
4. **Verification Gate Before Demo**:
   - Use Band Desktop's task board to sign off on:
     - `pytest -v` passing
     - `npm run build` succeeding
     - Live `run_two_negotiation_demo.py` verifying Deal #1 -> Hindsight -> Deal #2 end-to-end.
