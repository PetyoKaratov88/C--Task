"""MCP (Model Context Protocol) server exposing PO processing tools.

This provides an MCP-compatible interface so external AI systems can
interact with the PO processing pipeline via the standard MCP protocol.
"""

import json
import logging
from pathlib import Path

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Resource, TextContent, Tool

from app.agent.tools import _match_supplier, _match_product, _load_suppliers, _load_products
from app.config import settings
from app.rag.store import query_knowledge_base

logger = logging.getLogger(__name__)

mcp_app = Server("po-processor")


@mcp_app.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="lookup_supplier",
            description="Look up a supplier in the knowledge base to check approval status, credit limit, and terms.",
            inputSchema={
                "type": "object",
                "properties": {
                    "supplier_name": {
                        "type": "string",
                        "description": "Name of the supplier to look up",
                    }
                },
                "required": ["supplier_name"],
            },
        ),
        Tool(
            name="lookup_product",
            description="Look up a product in the catalog to verify pricing and order limits.",
            inputSchema={
                "type": "object",
                "properties": {
                    "product_description": {
                        "type": "string",
                        "description": "Product name, description, or product code to search for",
                    }
                },
                "required": ["product_description"],
            },
        ),
        Tool(
            name="check_policy",
            description="Query procurement policies for compliance rules.",
            inputSchema={
                "type": "object",
                "properties": {
                    "question": {
                        "type": "string",
                        "description": "Policy question to check",
                    }
                },
                "required": ["question"],
            },
        ),
        Tool(
            name="list_processed_orders",
            description="List all processed purchase orders (approved and flagged).",
            inputSchema={"type": "object", "properties": {}},
        ),
    ]


@mcp_app.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    if name == "lookup_supplier":
        supplier_name = arguments["supplier_name"]
        # Direct lookup first
        match = _match_supplier(supplier_name)
        if match:
            return [TextContent(type="text", text=json.dumps({"found": True, "source": "direct", "supplier": match}, indent=2))]
        # Fallback to RAG
        try:
            docs = query_knowledge_base(f"Supplier {supplier_name}", k=3, filter_type="supplier")
            if docs:
                results = [{"content": d.page_content, "metadata": d.metadata} for d in docs]
                return [TextContent(type="text", text=json.dumps({"found": True, "source": "rag", "matches": results}, indent=2))]
        except Exception as e:
            logger.warning(f"RAG lookup failed: {e}")
        return [TextContent(type="text", text=json.dumps({"found": False, "message": f"No supplier matching '{supplier_name}' found"}))]

    elif name == "lookup_product":
        desc = arguments["product_description"]
        code = ""
        for word in desc.replace(",", " ").split():
            if "-" in word and any(c.isdigit() for c in word):
                code = word
                break
        match = _match_product(desc, code)
        if match:
            return [TextContent(type="text", text=json.dumps({"found": True, "source": "direct", "product": match}, indent=2))]
        try:
            docs = query_knowledge_base(f"Product {desc}", k=3, filter_type="product")
            if docs:
                results = [{"content": d.page_content, "metadata": d.metadata} for d in docs]
                return [TextContent(type="text", text=json.dumps({"found": True, "source": "rag", "matches": results}, indent=2))]
        except Exception as e:
            logger.warning(f"RAG lookup failed: {e}")
        return [TextContent(type="text", text=json.dumps({"found": False, "message": f"No product matching '{desc}' found"}))]

    elif name == "check_policy":
        docs = query_knowledge_base(arguments["question"], k=3, filter_type="policy")
        texts = [d.page_content for d in docs]
        return [TextContent(type="text", text="\n\n---\n\n".join(texts) if texts else "No relevant policies found.")]

    elif name == "list_processed_orders":
        data_dir = Path(settings.data_dir)
        orders = {"approved": [], "flagged": []}
        processed = data_dir / "processed"
        flagged = data_dir / "flagged"
        if processed.exists():
            for f in processed.glob("*.json"):
                orders["approved"].append(json.loads(f.read_text()))
        if flagged.exists():
            for f in flagged.glob("*.json"):
                orders["flagged"].append(json.loads(f.read_text()))
        return [TextContent(type="text", text=json.dumps(orders, indent=2, default=str))]

    return [TextContent(type="text", text=f"Unknown tool: {name}")]


@mcp_app.list_resources()
async def list_resources() -> list[Resource]:
    return [
        Resource(
            uri="po://knowledge-base/suppliers",
            name="Supplier Database",
            description="List of known and approved suppliers",
        ),
        Resource(
            uri="po://knowledge-base/products",
            name="Product Catalog",
            description="Product catalog with pricing and order limits",
        ),
        Resource(
            uri="po://knowledge-base/policies",
            name="Procurement Policies",
            description="Company procurement policies and approval thresholds",
        ),
    ]


@mcp_app.read_resource()
async def read_resource(uri: str) -> str:
    kb_dir = Path(settings.knowledge_base_dir)
    if uri == "po://knowledge-base/suppliers":
        return (kb_dir / "suppliers.json").read_text()
    elif uri == "po://knowledge-base/products":
        return (kb_dir / "products.json").read_text()
    elif uri == "po://knowledge-base/policies":
        return (kb_dir / "policies.md").read_text()
    return f"Resource not found: {uri}"


async def run_mcp_server():
    """Run the MCP server over stdio."""
    async with stdio_server() as (read_stream, write_stream):
        await mcp_app.run(read_stream, write_stream)
