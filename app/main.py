"""FastAPI application — email webhook intake for PO processing."""

import json
import logging
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse

from app.agent.graph import get_compiled_graph
from app.config import settings
from app.models.schemas import (
    ConfidenceScore,
    HealthResponse,
    ProcessingResult,
    ProcessingResponse,
    ProcessingStatus,
    PurchaseOrder,
    ValidationResult,
)
from app.rag.store import seed_knowledge_base
from app.routing.router import route_result

logging.basicConfig(
    level=getattr(logging, settings.log_level),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Seed the knowledge base on startup."""
    logger.info("Starting PO Processing Agent...")
    try:
        seed_knowledge_base()
        logger.info("Knowledge base seeded successfully")
    except Exception as e:
        logger.warning(f"Could not seed knowledge base (ChromaDB may not be ready): {e}")
    yield
    logger.info("Shutting down PO Processing Agent")


app = FastAPI(
    title="PO Processing Agent",
    description="AI-powered Purchase Order processing with RAG validation",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", response_model=HealthResponse)
async def health():
    return HealthResponse()


@app.post("/webhook/email", response_model=ProcessingResponse)
async def receive_email(
    sender: str = Form(...),
    subject: str = Form(""),
    body: str = Form(""),
    attachment: UploadFile = File(...),
):
    """Webhook endpoint that receives an email with a file attachment.

    Processes the attachment through the AI agent pipeline:
    1. Extract structured PO data
    2. Validate via RAG against knowledge base
    3. Route to approved or flagged for review
    """
    logger.info(f"Received email from {sender}: {subject} | Attachment: {attachment.filename}")

    file_content = await attachment.read()
    content_type = attachment.content_type or "application/octet-stream"

    # Run the LangGraph agent
    graph = get_compiled_graph()
    initial_state = {
        "file_content": file_content,
        "filename": attachment.filename or "unknown",
        "content_type": content_type,
        "email_subject": subject,
        "email_sender": sender,
        "email_body": body,
        "messages": [],
        "rag_context": [],
        "validations": [],
        "extraction_confidence": 0.0,
        "purchase_order": None,
        "confidence": None,
        "status": None,
        "status_reason": "",
        "error": None,
    }

    try:
        result_state = graph.invoke(initial_state)
    except Exception as e:
        logger.error(f"Agent pipeline failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Processing failed: {str(e)}")

    # Build the processing result
    po = result_state.get("purchase_order")
    if po is None:
        raise HTTPException(status_code=422, detail="Could not extract purchase order from attachment")

    confidence = result_state.get("confidence") or ConfidenceScore(
        overall=result_state.get("extraction_confidence", 0.0),
        extraction=result_state.get("extraction_confidence", 0.0),
        supplier_match=0.0,
        product_match=0.0,
        policy_compliance=0.0,
    )
    validations = result_state.get("validations", [])
    status = result_state.get("status", ProcessingStatus.FLAGGED)
    status_reason = result_state.get("status_reason", "")

    processing_result = ProcessingResult(
        email_subject=subject,
        email_sender=sender,
        filename=attachment.filename or "unknown",
        purchase_order=po,
        confidence=confidence,
        validations=validations,
        status=status,
        status_reason=status_reason,
        rag_context=result_state.get("rag_context", []),
    )

    # Persist via router
    route_result(processing_result)

    flags = list(dict.fromkeys(v.message for v in validations))
    return ProcessingResponse(
        id=processing_result.id,
        status=status,
        confidence=confidence.overall,
        flags=flags,
        message=status_reason,
    )


@app.get("/orders", response_model=dict)
async def list_orders():
    """List all processed orders (approved and flagged)."""
    data_dir = Path(settings.data_dir)
    orders = {"approved": [], "flagged": []}

    processed = data_dir / "processed"
    if processed.exists():
        for f in sorted(processed.glob("*.json")):
            orders["approved"].append(json.loads(f.read_text()))

    flagged = data_dir / "flagged"
    if flagged.exists():
        for f in sorted(flagged.glob("*.json")):
            orders["flagged"].append(json.loads(f.read_text()))

    return orders


@app.get("/orders/{po_number}")
async def get_order(po_number: str):
    """Get a specific order by PO number."""
    data_dir = Path(settings.data_dir)
    for subdir in ["processed", "flagged"]:
        dirpath = data_dir / subdir
        if dirpath.exists():
            for f in dirpath.glob("*.json"):
                data = json.loads(f.read_text())
                po = data.get("purchase_order", data.get("order", {}))
                if po.get("po_number") == po_number:
                    return data
    raise HTTPException(status_code=404, detail=f"Order {po_number} not found")


@app.post("/seed")
async def reseed_knowledge_base():
    """Manually re-seed the knowledge base."""
    try:
        seed_knowledge_base()
        return {"status": "ok", "message": "Knowledge base re-seeded"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/", response_class=HTMLResponse)
async def dashboard():
    """Simple dashboard UI for testing."""
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <title>PO Processing Agent</title>
        <style>
            * { margin: 0; padding: 0; box-sizing: border-box; }
            body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
                   background: #f5f7fa; color: #333; padding: 2rem; }
            .container { max-width: 900px; margin: 0 auto; }
            h1 { margin-bottom: 0.5rem; color: #1a1a2e; }
            .subtitle { color: #666; margin-bottom: 2rem; }
            .card { background: white; border-radius: 12px; padding: 2rem;
                    box-shadow: 0 2px 8px rgba(0,0,0,0.08); margin-bottom: 1.5rem; }
            .card h2 { margin-bottom: 1rem; color: #1a1a2e; font-size: 1.2rem; }
            label { display: block; margin-bottom: 0.5rem; font-weight: 500; }
            input, textarea { width: 100%; padding: 0.6rem; border: 1px solid #ddd;
                              border-radius: 6px; margin-bottom: 1rem; font-size: 0.95rem; }
            button { background: #4361ee; color: white; border: none; padding: 0.8rem 2rem;
                     border-radius: 6px; cursor: pointer; font-size: 1rem; font-weight: 500; }
            button:hover { background: #3a56d4; }
            button:disabled { background: #aaa; cursor: not-allowed; }
            .result { margin-top: 1rem; padding: 1rem; border-radius: 8px;
                      font-family: monospace; font-size: 0.85rem; white-space: pre-wrap; }
            .approved { background: #d4edda; border: 1px solid #c3e6cb; }
            .flagged { background: #fff3cd; border: 1px solid #ffeaa7; }
            .error { background: #f8d7da; border: 1px solid #f5c6cb; }
            .orders-list { margin-top: 1rem; }
            .order-item { padding: 0.8rem; border-bottom: 1px solid #eee; }
            .badge { display: inline-block; padding: 0.2rem 0.6rem; border-radius: 12px;
                     font-size: 0.75rem; font-weight: 600; }
            .badge-approved { background: #d4edda; color: #155724; }
            .badge-flagged { background: #fff3cd; color: #856404; }
            .spinner { display: none; margin-left: 1rem; }
            .spinner.active { display: inline-block; animation: spin 1s linear infinite; }
            @keyframes spin { to { transform: rotate(360deg); } }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>Purchase Order Processing Agent</h1>
            <p class="subtitle">AI-powered PO extraction, validation, and routing</p>

            <div class="card">
                <h2>Submit Email with PO Attachment</h2>
                <form id="emailForm">
                    <label>Sender Email</label>
                    <input type="email" id="sender" placeholder="john@company.com" required>
                    <label>Subject</label>
                    <input type="text" id="subject" placeholder="PO #12345 - Monthly supplies">
                    <label>Email Body</label>
                    <textarea id="body" rows="3" placeholder="Please process the attached PO..."></textarea>
                    <label>Attachment (PDF, CSV, or Image)</label>
                    <input type="file" id="attachment" accept=".pdf,.csv,.png,.jpg,.jpeg,.webp" required>
                    <button type="submit" id="submitBtn">Process PO</button>
                    <span class="spinner" id="spinner">&#9881;</span>
                </form>
                <div id="result"></div>
            </div>

            <div class="card">
                <h2>Processed Orders</h2>
                <button onclick="loadOrders()">Refresh</button>
                <div id="ordersList" class="orders-list"></div>
            </div>
        </div>

        <script>
            document.getElementById('emailForm').addEventListener('submit', async (e) => {
                e.preventDefault();
                const btn = document.getElementById('submitBtn');
                const spinner = document.getElementById('spinner');
                btn.disabled = true;
                spinner.classList.add('active');
                document.getElementById('result').innerHTML = '';

                const formData = new FormData();
                formData.append('sender', document.getElementById('sender').value);
                formData.append('subject', document.getElementById('subject').value);
                formData.append('body', document.getElementById('body').value);
                formData.append('attachment', document.getElementById('attachment').files[0]);

                try {
                    const res = await fetch('/webhook/email', { method: 'POST', body: formData });
                    const data = await res.json();
                    const cls = data.status === 'approved' ? 'approved' :
                                data.status === 'flagged_for_review' ? 'flagged' : 'error';
                    document.getElementById('result').innerHTML =
                        `<div class="result ${cls}">${JSON.stringify(data, null, 2)}</div>`;
                    loadOrders();
                } catch (err) {
                    document.getElementById('result').innerHTML =
                        `<div class="result error">Error: ${err.message}</div>`;
                } finally {
                    btn.disabled = false;
                    spinner.classList.remove('active');
                }
            });

            async function loadOrders() {
                try {
                    const res = await fetch('/orders');
                    const data = await res.json();
                    let html = '';
                    for (const order of data.approved || []) {
                        const po = order.purchase_order || {};
                        html += `<div class="order-item">
                            <span class="badge badge-approved">APPROVED</span>
                            <strong>${po.po_number || 'N/A'}</strong> - ${po.supplier_name || 'Unknown'}
                            - $${po.total || '?'} (confidence: ${(order.confidence?.overall || 0).toFixed(2)})
                        </div>`;
                    }
                    for (const order of data.flagged || []) {
                        const po = order.purchase_order || order.order || {};
                        html += `<div class="order-item">
                            <span class="badge badge-flagged">FLAGGED</span>
                            <strong>${po.po_number || 'N/A'}</strong> - ${po.supplier_name || 'Unknown'}
                            - ${order.status_reason || order.flag_reason || ''}
                        </div>`;
                    }
                    document.getElementById('ordersList').innerHTML = html || '<p>No orders yet</p>';
                } catch (err) {
                    document.getElementById('ordersList').innerHTML = '<p>Could not load orders</p>';
                }
            }

            loadOrders();
        </script>
    </body>
    </html>
    """
