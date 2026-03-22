"""Tools available to the LangGraph agent via LangChain tool calling."""

import json
import logging
from pathlib import Path

from langchain_core.tools import tool

from app.config import settings
from app.rag.store import query_knowledge_base

logger = logging.getLogger(__name__)


def _load_suppliers() -> list[dict]:
    path = Path(settings.knowledge_base_dir) / "suppliers.json"
    if path.exists():
        return json.loads(path.read_text())
    return []


def _load_products() -> list[dict]:
    path = Path(settings.knowledge_base_dir) / "products.json"
    if path.exists():
        return json.loads(path.read_text())
    return []


def _match_supplier(name: str) -> dict | None:
    """Direct fuzzy match against supplier names and aliases."""
    name_lower = name.lower().strip()
    for s in _load_suppliers():
        candidates = [s["name"].lower()] + [a.lower() for a in s.get("aliases", [])]
        for candidate in candidates:
            if name_lower in candidate or candidate in name_lower:
                return s
    return None


def _match_product(description: str, code: str = "") -> dict | None:
    """Direct match against product codes and names."""
    desc_lower = description.lower().strip()
    code_lower = code.lower().strip()
    for p in _load_products():
        if code_lower and p["code"].lower() == code_lower:
            return p
        if p["name"].lower() in desc_lower or desc_lower in p["name"].lower():
            return p
    return None


@tool
def lookup_supplier(supplier_name: str) -> str:
    """Look up a supplier in the knowledge base to check if they are known and approved.
    Returns supplier details including status, credit limit, and payment terms."""
    # Direct lookup first
    match = _match_supplier(supplier_name)
    if match:
        return json.dumps({"found": True, "source": "direct", "supplier": match})

    # Fallback to RAG
    try:
        docs = query_knowledge_base(
            f"Supplier {supplier_name}", k=3, filter_type="supplier"
        )
        if docs:
            results = [{"content": doc.page_content, "metadata": doc.metadata} for doc in docs]
            return json.dumps({"found": True, "source": "rag", "matches": results})
    except Exception as e:
        logger.warning(f"RAG lookup failed: {e}")

    return json.dumps({
        "found": False,
        "message": f"No supplier matching '{supplier_name}' found in knowledge base.",
    })


@tool
def lookup_product(product_description: str) -> str:
    """Look up a product in the catalog to verify pricing and availability.
    Pass the product name and optionally include the product code.
    Returns product details including catalog price, order limits, and lead time."""
    # Try to extract a product code from the description
    code = ""
    for word in product_description.replace(",", " ").split():
        if "-" in word and any(c.isdigit() for c in word):
            code = word
            break

    # Direct lookup first
    match = _match_product(product_description, code)
    if match:
        return json.dumps({"found": True, "source": "direct", "product": match})

    # Fallback to RAG
    try:
        docs = query_knowledge_base(
            f"Product {product_description}", k=3, filter_type="product"
        )
        if docs:
            results = [{"content": doc.page_content, "metadata": doc.metadata} for doc in docs]
            return json.dumps({"found": True, "source": "rag", "matches": results})
    except Exception as e:
        logger.warning(f"RAG lookup failed: {e}")

    return json.dumps({
        "found": False,
        "message": f"No product matching '{product_description}' found in catalog.",
    })


@tool
def check_procurement_policy(question: str) -> str:
    """Query procurement policies to check compliance. Ask questions like:
    'What is the approval threshold for a $15,000 order?' or
    'What are the rules for suspended suppliers?'"""
    docs = query_knowledge_base(question, k=3, filter_type="policy")
    if not docs:
        return "No relevant procurement policies found."
    policy_texts = [doc.page_content for doc in docs]
    return "\n\n---\n\n".join(policy_texts)


@tool
def save_approved_order(order_json: str) -> str:
    """Save an approved purchase order to the processed data store.
    Input should be a JSON string of the purchase order data."""
    data_dir = Path(settings.data_dir) / "processed"
    data_dir.mkdir(parents=True, exist_ok=True)
    try:
        order_data = json.loads(order_json)
        po_number = order_data.get("po_number", "unknown")
        filepath = data_dir / f"PO_{po_number}.json"
        filepath.write_text(json.dumps(order_data, indent=2, default=str))
        return json.dumps({
            "success": True,
            "message": f"Order PO_{po_number} saved to {filepath}",
        })
    except Exception as e:
        return json.dumps({"success": False, "error": str(e)})


@tool
def flag_for_review(order_json: str, reason: str) -> str:
    """Flag a purchase order for human review. Provide the order data and the reason for flagging."""
    data_dir = Path(settings.data_dir) / "flagged"
    data_dir.mkdir(parents=True, exist_ok=True)
    try:
        order_data = json.loads(order_json)
        po_number = order_data.get("po_number", "unknown")
        review_data = {
            "order": order_data,
            "flag_reason": reason,
            "status": "pending_review",
        }
        filepath = data_dir / f"REVIEW_PO_{po_number}.json"
        filepath.write_text(json.dumps(review_data, indent=2, default=str))
        return json.dumps({
            "success": True,
            "message": f"Order PO_{po_number} flagged for review: {reason}",
        })
    except Exception as e:
        return json.dumps({"success": False, "error": str(e)})


ALL_TOOLS = [
    lookup_supplier,
    lookup_product,
    check_procurement_policy,
    save_approved_order,
    flag_for_review,
]
