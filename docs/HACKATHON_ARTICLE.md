# Giving MSMEs Institutional Memory: Building an Autonomous Procurement Negotiator with Hindsight and Groq

Small and medium manufacturing enterprises (MSMEs) lose 4–8% of operating margin every year not because they lack negotiation skill, but because they lack **institutional memory**. Supplier quotes arrive across scattered threads, purchase managers change roles, and historical concessions evaporate. When a supplier returns next quarter with a 15–20% price hike, the buyer negotiates from scratch.

To solve this, we built **MSME Negotiator AI** — an enterprise procurement co-pilot powered by **Hindsight** for persistent agent memory, **Groq** (`llama-3.3-70b-versatile`) for sub-second strategic reasoning, **FastAPI + PostgreSQL** for multi-tenant isolation, and **React + TypeScript + Tailwind CSS** for a dark-mode command center.

---

## Why Standard RAG Wasn't Enough

Storing past chats in a generic vector store or appending conversation history into a prompt breaks down in real B2B procurement:
- Quotes span months and multiple product SKUs.
- A buyer needs **exact quantitative recall** (quoted vs target vs final settled price) alongside behavioral patterns (e.g., *"XYZ Components conceded 10% when offered Net 45 and 500-unit commitments"*).
- Different businesses on the platform must have **zero cross-tenant memory leakage**.

**Hindsight** solves this natively through three primitives:
1. **`aretain`**: Ingests deal transcripts, pricing metadata, and business policies into structured facts (`world`, `experience`, `observation`) and links entities (`ABC Manufacturing`, `XYZ Components`).
2. **`arecall`**: Executes multi-strategy TEMPR retrieval (semantic, keyword, entity graph, and temporal) scoped by `bank_id` and `tags`.
3. **`areflect`**: Synthesizes accumulated memories into a coherent strategic briefing before the LLM drafts a counteroffer.

---

## Architecture & Workflow

Every negotiation analysis follows a deterministic 6-stage pipeline (`NegotiationAgentService`):

```text
User Quote Input
   -> Business Policy Context (margin floor, max hike tolerance, style)
   -> Hindsight Recall (supplier-tagged historical deals)
   -> Hindsight Reflect (concession synthesis)
   -> Groq LPU Inference (counteroffer ladder + evidence-based reasoning)
   -> Deal Outcome Capture -> Hindsight Retention
```

### Multi-Tenant Business Isolation
Every onboarded business receives:
- A dedicated PostgreSQL workspace scoped by `X-Business-Id` and HMAC-verified `X-Business-Key`.
- A dedicated Hindsight memory bank (`hindsight_bank_id`), ensuring Business B can never recall or reflect on Business A's supplier pricing.

---

## The Two-Negotiation Proof

To verify real cross-session learning:
1. **Deal #1**: `ABC Manufacturing` receives a `₹100` quote from `XYZ Components` (target `₹80`) and closes at `₹90`. The transcript and outcome are retained in Hindsight.
2. **Deal #2 (New Session / Post-Restart)**: `XYZ Components` quotes `₹110`. The agent queries Hindsight, extracts the `₹90` historical benchmark from the recalled memory, computes the `+22.2%` jump against the company's `5%` hike tolerance, and generates a grounded counteroffer and ready-to-send supplier reply via Groq.

---

## Multi-Agent Delivery with Band Desktop

During development, we coordinated specialized backend, memory, frontend, and QA agents inside **Band Desktop**, using scoped `@mentions` and persistent room decisions to ship and verify the complete stack cleanly.
