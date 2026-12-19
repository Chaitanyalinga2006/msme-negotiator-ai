import pytest


@pytest.mark.asyncio
async def test_health_and_business_isolation(test_env):
    client = test_env["client"]

    # Health check returns structured diagnostics
    health = await client.get("/api/health")
    assert health.status_code == 200
    body = health.json()
    assert body["database"]["reachable"] is True
    assert body["hindsight"]["status"] in ("Connected", "Disconnected")

    # Create Business A and Business B
    biz_a = (
        await client.post(
            "/api/businesses",
            json={
                "name": "Alpha Forge Pvt Ltd",
                "industry": "Metal Forging",
                "location": "Pune",
                "currency": "₹",
                "negotiation_style": "collaborative-firm",
            },
        )
    ).json()
    biz_b = (
        await client.post(
            "/api/businesses",
            json={
                "name": "Beta Plastics LLP",
                "industry": "Polymer Molding",
                "location": "Ahmedabad",
                "currency": "₹",
                "negotiation_style": "aggressive-cost",
            },
        )
    ).json()

    assert biz_a["hindsight_bank_id"] != biz_b["hindsight_bank_id"]

    headers_a = {"X-Business-Id": biz_a["id"], "X-Business-Key": biz_a["workspace_key"]}
    headers_b = {"X-Business-Id": biz_b["id"], "X-Business-Key": biz_b["workspace_key"]}

    # Create supplier in Business A
    sup_a = await client.post(
        "/api/suppliers",
        headers=headers_a,
        json={"name": "XYZ Components", "category": "Fasteners"},
    )
    assert sup_a.status_code == 201
    sup_a_id = sup_a.json()["id"]

    # Business B MUST NOT see Business A's supplier
    b_suppliers = (await client.get("/api/suppliers", headers=headers_b)).json()
    assert len(b_suppliers) == 0

    b_get_sup_a = await client.get(f"/api/suppliers/{sup_a_id}", headers=headers_b)
    assert b_get_sup_a.status_code == 404

    # Invalid workspace key is rejected with 403
    bad_auth = await client.get(
        "/api/suppliers",
        headers={"X-Business-Id": biz_a["id"], "X-Business-Key": "wrong-key"},
    )
    assert bad_auth.status_code == 403
