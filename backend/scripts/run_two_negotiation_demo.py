"""
Reproducible Phase 4 Two-Negotiation Demonstration Script.

Runs against a live FastAPI backend (or directly via httpx ASGITransport when --local is passed):
1. Sets up ABC Manufacturing & XYZ Components.
2. Executes FIRST DEAL (Quoted ₹100, Target ₹80, Final ₹90) and retains to Hindsight.
3. Executes SECOND DEAL (New Quote ₹110) which retrieves Deal #1 from Hindsight and calls Groq.
4. Prints all 5 mandatory outputs:
   - Current supplier quote
   - Previous negotiated price
   - Retrieved memory
   - AI-generated counteroffer
   - Reasoning based on historical information
"""

import argparse
import json
import sys
import httpx


def main() -> int:
    parser = argparse.ArgumentParser(description="Run MSME Negotiator AI Two-Negotiation Demo")
    parser.add_argument("--base-url", default="http://localhost:8000", help="Backend API base URL")
    args = parser.parse_args()

    base = args.base_url.rstrip("/")
    print(f"Connecting to MSME Negotiator AI backend at {base}...\n")

    with httpx.Client(base_url=base, timeout=60.0) as client:
        health = client.get("/api/health")
        print("1) System Health:")
        print(json.dumps(health.json(), indent=2))

        print("\n2) Setting up Demo Workspace (ABC Manufacturing + XYZ Components)...")
        setup_resp = client.post("/api/demo/setup")
        if setup_resp.status_code >= 400:
            print(f"Setup failed ({setup_resp.status_code}): {setup_resp.text}")
            return 1
        print(f"   Workspace Ready: {setup_resp.json()['business']['name']}")
        print(f"   Hindsight Bank:  {setup_resp.json()['business']['hindsight_bank_id']}")

        print("\n3) Running FIRST DEAL (Quote ₹100 | Target ₹80 | Final ₹90 -> Retain to Hindsight)...")
        deal1_resp = client.post("/api/demo/first-deal")
        if deal1_resp.status_code >= 400:
            print(f"First Deal failed ({deal1_resp.status_code}): {deal1_resp.text}")
            return 1
        d1 = deal1_resp.json()
        print(f"   Deal #1 ID: {d1['deal_id']} | Session: {d1['session_id']}")
        print(f"   DB Persistence: {d1['database_persistence_status']} ({d1['database_engine']})")
        print(f"   Hindsight Bank: {d1['hindsight_bank_id']} | Retention: {d1['memory_retention_status']}")

        print("\n4) Running SECOND DEAL (New Quote ₹110 -> Hindsight Recall & Reflect -> Groq Counteroffer)...")
        deal2_resp = client.post("/api/demo/second-deal", json={"quoted_price": 110.0})
        if deal2_resp.status_code >= 400:
            print(f"Second Deal failed ({deal2_resp.status_code}): {deal2_resp.text}")
            return 1
        d2 = deal2_resp.json()

        print("\n=== TWO-NEGOTIATION DEMO RESULT ===")
        print(f"Session ID:                   {d2['session_id']} (Deal ID: {d2['deal_id']})")
        print(f"1. Current supplier quote:    ₹{d2['current_supplier_quote']}")
        print(f"2. Previous negotiated price: ₹{d2['previous_negotiated_price']}")
        print(f"3. Retrieved Hindsight memory ({len(d2['retrieved_memory'])} items, status={d2['memory_retrieval_status']}):")
        for idx, mem in enumerate(d2["retrieved_memory"], 1):
            print(f"   [{idx}] ({mem.get('memory_type')}) {mem.get('text')}")
        print(f"   Hindsight Reflection: {d2['hindsight_reflection']}")
        print(f"4. AI-generated counteroffer: ₹{d2['ai_generated_counteroffer']['recommended_counteroffer']}")
        print(
            f"   (Initial: ₹{d2['ai_generated_counteroffer']['opening_counteroffer']}, "
            f"Range: ₹{d2['ai_generated_counteroffer'].get('acceptable_range_min')}–₹{d2['ai_generated_counteroffer'].get('acceptable_range_max')}, "
            f"Max: ₹{d2['ai_generated_counteroffer']['walk_away_price']}, "
            f"Risk: {d2['ai_generated_counteroffer'].get('risk_level')})"
        )
        print(f"5. Reasoning: {d2['reasoning']}")
        return 0


if __name__ == "__main__":
    sys.exit(main())
