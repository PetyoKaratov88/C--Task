from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


# --- Purchase Order Schema ---

class LineItem(BaseModel):
    item_number: int
    description: str
    quantity: float
    unit: str = "EA"
    unit_price: float
    total_price: float
    product_code: Optional[str] = None


class PurchaseOrder(BaseModel):
    po_number: str
    date: Optional[str] = None
    supplier_name: str
    supplier_address: Optional[str] = None
    supplier_contact: Optional[str] = None
    buyer_name: Optional[str] = None
    buyer_company: Optional[str] = None
    shipping_address: Optional[str] = None
    payment_terms: Optional[str] = None
    delivery_date: Optional[str] = None
    line_items: list[LineItem] = []
    subtotal: Optional[float] = None
    tax: Optional[float] = None
    total: Optional[float] = None
    notes: Optional[str] = None


# --- Validation & Confidence ---

class ValidationFlag(str, Enum):
    UNKNOWN_SUPPLIER = "unknown_supplier"
    UNKNOWN_PRODUCT = "unknown_product"
    PRICE_MISMATCH = "price_mismatch"
    POLICY_VIOLATION = "policy_violation"
    MISSING_FIELD = "missing_field"
    LOW_EXTRACTION_CONFIDENCE = "low_extraction_confidence"


class ValidationResult(BaseModel):
    field: str
    flag: ValidationFlag
    message: str
    severity: str = "warning"  # "warning" or "critical"


class ConfidenceScore(BaseModel):
    overall: float = Field(ge=0, le=1)
    extraction: float = Field(ge=0, le=1)
    supplier_match: float = Field(ge=0, le=1)
    product_match: float = Field(ge=0, le=1)
    policy_compliance: float = Field(ge=0, le=1)


# --- Processing Result ---

class ProcessingStatus(str, Enum):
    APPROVED = "approved"
    FLAGGED = "flagged_for_review"
    REJECTED = "rejected"


class ProcessingResult(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    email_subject: Optional[str] = None
    email_sender: Optional[str] = None
    filename: str
    purchase_order: PurchaseOrder
    confidence: ConfidenceScore
    validations: list[ValidationResult] = []
    status: ProcessingStatus
    status_reason: str = ""
    rag_context: list[str] = []


# --- API Models ---

class EmailPayload(BaseModel):
    sender: str
    subject: str = ""
    body: str = ""
    attachment_filename: str
    attachment_content_type: str = "application/pdf"


class ProcessingResponse(BaseModel):
    id: str
    status: ProcessingStatus
    confidence: float
    flags: list[str] = []
    message: str


class HealthResponse(BaseModel):
    status: str = "ok"
    version: str = "1.0.0"
