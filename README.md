# Purchase Order Processing Agent

AI-powered system that receives emails with purchase order attachments, extracts structured data, validates against a knowledge base using RAG, and routes results for approval or human review.

## Architecture

```
Email (webhook) --> FastAPI --> LangGraph Agent --> Decision
                                   |
                         +---------+---------+
                         |         |         |
                    Extract    Validate    Route
                   (Claude)   (RAG+Tools)  (Save/Flag)
                                   |
                              ChromaDB
                          (Vector Store)
```

**Scenario**: Purchase Order processing for a manufacturing company. The agent:
1. Receives emails with PO attachments (PDF, CSV, images)
2. Extracts structured PO data using Claude (Anthropic)
3. Validates supplier, products, and pricing via RAG against internal knowledge base
4. Routes: approved orders get stored, uncertain ones get flagged for human review

## Tech Stack

| Component | Technology |
|-----------|-----------|
| LLM | Anthropic Claude (via `langchain-anthropic`) |
| Agent Framework | LangGraph + LangChain |
| Vector Store | ChromaDB |
| API | FastAPI |
| MCP Server | Model Context Protocol (stdio) |
| Containerization | Docker + Docker Compose |

## Quick Start

### 1. Clone and configure

```bash
cp .env.example .env
# Edit .env and add your ANTHROPIC_API_KEY
```

### 2. Run with Docker

```bash
docker compose up --build
```

The app starts at **http://localhost:8080** with a web dashboard.

### 3. Test it

Open http://localhost:8080 in your browser and use the dashboard to upload a PO file.

Or use the API directly:

```bash
curl -X POST http://localhost:8080/webhook/email \
  -F "sender=sarah@company.com" \
  -F "subject=PO-2026-0042 Monthly supplies" \
  -F "body=Please process the attached PO" \
  -F "attachment=@sample_emails/sample_po.csv;type=text/csv"
```

Or run the test suite:

```bash
python tests/test_api.py
```

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/` | Web dashboard |
| GET | `/health` | Health check |
| POST | `/webhook/email` | Email intake webhook (multipart form) |
| GET | `/orders` | List all processed orders |
| GET | `/orders/{po_number}` | Get specific order details |
| POST | `/seed` | Re-seed the knowledge base |

## Knowledge Base

The RAG system is seeded with three reference document sets:

- **`knowledge_base/suppliers.json`** - Known suppliers with approval status, credit limits, aliases
- **`knowledge_base/products.json`** - Product catalog with pricing, order limits, lead times
- **`knowledge_base/policies.md`** - Procurement policies (approval thresholds, compliance rules)

The agent uses these to:
- Verify if a supplier is known and approved (catches suspended suppliers)
- Cross-reference product codes and validate pricing (5% tolerance)
- Check policy compliance (order thresholds, payment terms, rush orders)

## How Routing Works

| Condition | Result |
|-----------|--------|
| All checks pass, high confidence | **Approved** - saved to `data/processed/` |
| Unknown/suspended supplier | **Flagged** - saved to `data/flagged/` |
| Price deviation > 5% | **Flagged** for procurement review |
| Order exceeds policy threshold | **Flagged** with required approval level |
| Low extraction confidence | **Flagged** for manual verification |
| 3+ warnings | **Flagged** for review |

## MCP Server

An MCP (Model Context Protocol) server is included for integration with external AI systems:

```bash
python run_mcp.py
```

Exposes tools: `lookup_supplier`, `lookup_product`, `check_policy`, `list_processed_orders`

## Sample Test Files

- `sample_emails/sample_po.csv` - Clean PO from approved supplier (Acme Industrial) - should be approved
- `sample_emails/sample_po_messy.csv` - Messy PO from suspended supplier (Redline LP) with rush delivery and unknown products - should be flagged

## Project Structure

```
.
├── app/
│   ├── main.py              # FastAPI app + webhook + dashboard
│   ├── config.py             # Settings (env vars)
│   ├── agent/
│   │   ├── graph.py          # LangGraph pipeline (extract -> validate -> route)
│   │   ├── state.py          # Agent state definition
│   │   └── tools.py          # LangChain tools (supplier lookup, product check, etc.)
│   ├── extraction/
│   │   └── extractor.py      # Document parsing + Claude extraction
│   ├── rag/
│   │   └── store.py          # ChromaDB vector store + seeding
│   ├── routing/
│   │   └── router.py         # Decision routing + persistence
│   ├── models/
│   │   └── schemas.py        # Pydantic models
│   └── mcp/
│       └── server.py         # MCP server for external AI integration
├── knowledge_base/           # Reference docs for RAG
├── sample_emails/            # Test PO files
├── data/                     # Processed/flagged orders (runtime)
├── tests/
│   └── test_api.py
├── docker-compose.yml
├── Dockerfile
└── requirements.txt
```
