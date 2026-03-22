import base64
import csv
import io
import json
import logging
from pathlib import Path

import anthropic
from pypdf import PdfReader

from app.config import settings
from app.models.schemas import PurchaseOrder

logger = logging.getLogger(__name__)

EXTRACTION_PROMPT = """You are an expert document processor specializing in purchase orders.
Extract ALL structured data from this purchase order document into the exact JSON schema below.

Be thorough and accurate. Handle messy formatting, abbreviations, and partial data gracefully.
If a field cannot be determined, use null. For amounts, extract numeric values only.

JSON Schema:
{
  "po_number": "string (required)",
  "date": "string or null (ISO format YYYY-MM-DD if possible)",
  "supplier_name": "string (required)",
  "supplier_address": "string or null",
  "supplier_contact": "string or null (email or phone)",
  "buyer_name": "string or null",
  "buyer_company": "string or null",
  "shipping_address": "string or null",
  "payment_terms": "string or null",
  "delivery_date": "string or null",
  "line_items": [
    {
      "item_number": "int",
      "description": "string",
      "quantity": "float",
      "unit": "string (EA, PK, BX, FT, SH, RL, PC, etc.)",
      "unit_price": "float",
      "total_price": "float",
      "product_code": "string or null"
    }
  ],
  "subtotal": "float or null",
  "tax": "float or null",
  "total": "float or null",
  "notes": "string or null"
}

Also provide an extraction_confidence score from 0 to 1 indicating how confident you are in the
accuracy of the extracted data. Consider: document clarity, completeness of fields, ambiguous values.

Return ONLY valid JSON with two top-level keys: "purchase_order" and "extraction_confidence".
"""


def read_pdf(file_content: bytes) -> str:
    """Extract text from a PDF file."""
    reader = PdfReader(io.BytesIO(file_content))
    text_parts = []
    for page in reader.pages:
        text = page.extract_text()
        if text:
            text_parts.append(text)
    return "\n".join(text_parts)


def read_csv(file_content: bytes) -> str:
    """Convert CSV content to a readable string."""
    text = file_content.decode("utf-8", errors="replace")
    reader = csv.reader(io.StringIO(text))
    rows = list(reader)
    return "\n".join([", ".join(row) for row in rows])


def extract_from_document(
    file_content: bytes,
    filename: str,
    content_type: str,
) -> tuple[PurchaseOrder, float]:
    """Extract purchase order data from a document using Claude.

    Returns (PurchaseOrder, extraction_confidence).
    """
    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)

    # Determine how to send the content to Claude
    messages_content = []

    if content_type in ("image/png", "image/jpeg", "image/gif", "image/webp"):
        # Send as image for vision processing
        media_type = content_type
        b64_data = base64.b64encode(file_content).decode("utf-8")
        messages_content.append(
            {
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": media_type,
                    "data": b64_data,
                },
            }
        )
        messages_content.append(
            {"type": "text", "text": f"Extract the purchase order data from this image (filename: {filename})."}
        )
    elif content_type == "application/pdf":
        # Extract text from PDF
        text = read_pdf(file_content)
        if not text.strip():
            # If PDF has no extractable text, try sending as document
            b64_data = base64.b64encode(file_content).decode("utf-8")
            messages_content.append(
                {
                    "type": "document",
                    "source": {
                        "type": "base64",
                        "media_type": "application/pdf",
                        "data": b64_data,
                    },
                }
            )
            messages_content.append(
                {"type": "text", "text": f"Extract the purchase order data from this PDF (filename: {filename})."}
            )
        else:
            messages_content.append(
                {"type": "text", "text": f"Document filename: {filename}\n\nExtracted text:\n{text}"}
            )
    elif content_type in ("text/csv", "application/csv"):
        text = read_csv(file_content)
        messages_content.append(
            {"type": "text", "text": f"CSV filename: {filename}\n\nCSV content:\n{text}"}
        )
    else:
        # Try as plain text
        try:
            text = file_content.decode("utf-8", errors="replace")
        except Exception:
            text = str(file_content)
        messages_content.append(
            {"type": "text", "text": f"Document filename: {filename}\n\nContent:\n{text}"}
        )

    response = client.messages.create(
        model=settings.model_name,
        max_tokens=4096,
        system=EXTRACTION_PROMPT,
        messages=[{"role": "user", "content": messages_content}],
    )

    # Parse the response
    response_text = response.content[0].text

    # Try to extract JSON from response
    try:
        # Handle potential markdown code blocks
        if "```json" in response_text:
            response_text = response_text.split("```json")[1].split("```")[0]
        elif "```" in response_text:
            response_text = response_text.split("```")[1].split("```")[0]

        data = json.loads(response_text.strip())
        po_data = data.get("purchase_order", data)
        confidence = float(data.get("extraction_confidence", 0.5))
        purchase_order = PurchaseOrder(**po_data)
        return purchase_order, confidence
    except (json.JSONDecodeError, KeyError, TypeError) as e:
        logger.error(f"Failed to parse extraction response: {e}")
        logger.debug(f"Raw response: {response_text}")
        raise ValueError(f"Could not parse extraction result: {e}")
