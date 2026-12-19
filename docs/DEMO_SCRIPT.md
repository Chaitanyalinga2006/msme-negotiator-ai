# Live Hackathon Demo Script — MSME Negotiator AI

**Total Runtime:** ~3 minutes  
**Core Proof:** Cross-session supplier memory using Hindsight + Groq LPU reasoning.

---

## Pre-Demo Checklist
1. Ensure PostgreSQL, Hindsight (`http://localhost:8888` or Hindsight Cloud), and `GROQ_API_KEY` are configured in `backend/.env`.
2. Start backend (`uvicorn app.main:app --port 8000`) and frontend (`npm.cmd run dev` on port `5173`).
3. Verify top-bar health pills show **DB Connected**, **Hindsight Ready**, and **Groq: llama-3.3-70b-versatile**.

---

## Scene 1: The MSME Memory Gap (0:00 – 0:30)
- Open **Dashboard**.
- **Narration**: "Small manufacturers negotiate hundreds of quotes over WhatsApp and email. When a vendor hikes prices six months later, nobody remembers what concession they gave last time. MSME Negotiator AI gives every business its own isolated **Hindsight** memory bank."

## Scene 2: First Deal — Retention into Hindsight (0:30 – 1:15)
- Navigate to **Two-Deal Demo** tab.
- Click **Execute & Retain Deal #1 (₹100 → ₹90)**.
- **Highlight**:
  - Business: `ABC Manufacturing`
  - Supplier: `XYZ Components`
  - Quoted: `₹100` | Target: `₹80` | Final Negotiated: `₹90`
  - Point out the confirmation badge: `Retained to Hindsight` and bank ID `msme-abc-manufacturing-demo`.
- **Narration**: "Deal #1 is closed at ₹90 and retained into Hindsight via `aretain()`, extracting entities, exact prices, and Net 45 concession behavior."

## Scene 3: New Session, Second Deal — Hindsight Recall & Groq Counteroffer (1:15 – 2:20)
- Keep quote at `₹110` for `XYZ Components`.
- Click **Analyze Deal #2 (Quote ₹110) via Hindsight + Groq**.
- **Walk through all 5 displayed proof points**:
  1. **Current supplier quote**: `₹110` (+22.2% over prior deal)
  2. **Previous negotiated price**: `₹90` (extracted from Hindsight memory, not hardcoded)
  3. **Retrieved Hindsight memory**: Show the recalled memory units and Hindsight Reflect synthesis
  4. **AI-generated counteroffer**: Opening anchor, recommended counteroffer, and walk-away ceiling
  5. **Reasoning & supplier draft**: Point to the Groq-generated explanation citing the ₹90 benchmark and the business's 5% price-hike tolerance.

## Scene 4: Business Isolation & Analytics (2:20 – 3:00)
- Open **Hindsight Memory** tab to show live `retain / recall / reflect` latency audit logs.
- Switch workspace in the top bar or open **Settings** to demonstrate that another business has a separate `hindsight_bank_id` and cannot access ABC Manufacturing's negotiations.
- Click **Reports -> Export Deals CSV** to close.
