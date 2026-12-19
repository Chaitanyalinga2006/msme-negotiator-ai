# REST API Reference

Base URL: `http://localhost:8000`  
Interactive OpenAPI Docs: `http://localhost:8000/docs`

## Authentication & Business Isolation Headers

All business-scoped endpoints require:
- `X-Business-Id`: UUID of the active business workspace
- `X-Business-Key`: Workspace access key returned upon business creation/listing

---

## Endpoints

### Health & Diagnostics
- `GET /api/health` — Returns live status of PostgreSQL/Database, Hindsight Memory Engine, and Groq API.

### Businesses
- `GET /api/businesses?include_demo=true` — List onboarded business workspaces.
- `POST /api/businesses` — Onboard a new business, generate an isolated `hindsight_bank_id`, provision the Hindsight bank, and retain initial preferences.
- `GET /api/businesses/current` — Get active business profile.
- `PATCH /api/businesses/current` — Update negotiation style, margin floor, max price tolerance, or payment terms and sync to Hindsight.

### Suppliers
- `GET /api/suppliers` — List suppliers for the active business.
- `POST /api/suppliers` — Create a supplier.
- `GET /api/suppliers/{supplier_id}` — Get supplier details (404 if owned by another business).
- `PATCH /api/suppliers/{supplier_id}` — Update supplier metadata.
- `DELETE /api/suppliers/{supplier_id}` — Delete supplier.

### Deals & Transcripts
- `GET /api/deals` — List deals for active business (`status_filter`, `supplier_id`).
- `POST /api/deals` — Create a deal.
- `GET /api/deals/{deal_id}` — Get deal details + full conversation messages.
- `POST /api/deals/{deal_id}/messages` — Append supplier/buyer negotiation turn.
- `PATCH /api/deals/{deal_id}/outcome` — Record final status (`closed_won` / `closed_lost`) and `final_price`, and retain full transcript + outcome to Hindsight.

### AI Negotiation Agent & Counteroffer Engine
- `POST /api/negotiations/analyze` — Runs the full pipeline: Business Context -> Hindsight `arecall` & `areflect` -> Groq `llama-3.3-70b-versatile` reasoning -> Counteroffer ladder -> Quote event retention.
- `POST /api/negotiations/simulate` — Smart Counteroffer Engine simulating a 3-round concession ladder using Hindsight history and volume/payment levers.

### Hindsight Memory Engine
- `POST /api/memory/provision` — Provision/update Hindsight bank for active business.
- `POST /api/memory/retain` — Retain a custom procurement fact or directive into Hindsight.
- `POST /api/memory/recall` — Run TEMPR `arecall` query against active business's Hindsight bank.
- `POST /api/memory/reflect` — Run `areflect` synthesis against active business's Hindsight bank.
- `GET /api/memory/items` — List memory units stored in the active business's Hindsight bank.
- `GET /api/memory/audit-logs` — Retrieve Hindsight operation audit telemetry.
- `GET /api/memory/analytics` — Aggregated operation counts, average latency, and recent memory logs.

### Reports & Exports
- `GET /api/reports/dashboard` — KPIs, deal price timeline, and supplier savings breakdown.
- `GET /api/reports/export.csv` — Download deals & savings CSV report for the active business.

### Two-Negotiation Demo (Phase 4)
- `POST /api/demo/setup` — Provision `ABC Manufacturing` + `XYZ Components` (`is_demo=True`).
- `POST /api/demo/first-deal` — Execute Deal #1 (`₹100` quote, `₹80` target, `₹90` final) and retain to Hindsight.
- `POST /api/demo/second-deal` — Execute Deal #2 (`₹110` quote) retrieving Deal #1 from Hindsight and generating Groq counteroffer & reasoning.
- `POST /api/demo/reset` — Reset local demo deals and audit logs.
