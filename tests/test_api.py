"""Test the API endpoint with sample PO files."""

import httpx
import sys


BASE_URL = "http://localhost:8080"


def test_health():
    r = httpx.get(f"{BASE_URL}/health")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "ok"
    print("Health check: OK")


def test_clean_po():
    """Test with a well-formatted PO from a known supplier."""
    with open("sample_emails/sample_po.csv", "rb") as f:
        r = httpx.post(
            f"{BASE_URL}/webhook/email",
            data={
                "sender": "sarah@meridianmfg.com",
                "subject": "PO-2026-0042 - Monthly supplies from Acme",
                "body": "Hi, please process the attached purchase order for our monthly supplies.",
            },
            files={"attachment": ("sample_po.csv", f, "text/csv")},
            timeout=120,
        )
    print(f"\nClean PO response ({r.status_code}):")
    print(r.json())
    assert r.status_code == 200


def test_messy_po():
    """Test with a messy PO from a suspended supplier — should be flagged."""
    with open("sample_emails/sample_po_messy.csv", "rb") as f:
        r = httpx.post(
            f"{BASE_URL}/webhook/email",
            data={
                "sender": "tom@meridianmfg.com",
                "subject": "URGENT - PO 88821-B rush order Redline",
                "body": "Need this processed ASAP, rush delivery required.",
            },
            files={"attachment": ("sample_po_messy.csv", f, "text/csv")},
            timeout=120,
        )
    print(f"\nMessy PO response ({r.status_code}):")
    print(r.json())
    assert r.status_code == 200


def test_list_orders():
    r = httpx.get(f"{BASE_URL}/orders")
    assert r.status_code == 200
    data = r.json()
    print(f"\nOrders: {len(data.get('approved', []))} approved, {len(data.get('flagged', []))} flagged")


if __name__ == "__main__":
    print("=" * 60)
    print("PO Processing Agent - API Tests")
    print("=" * 60)
    try:
        test_health()
        test_clean_po()
        test_messy_po()
        test_list_orders()
        print("\n All tests passed!")
    except Exception as e:
        print(f"\n Test failed: {e}")
        sys.exit(1)
