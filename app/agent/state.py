from __future__ import annotations

from typing import Annotated, Any, Optional

from langgraph.graph.message import add_messages
from pydantic import BaseModel, Field
from typing_extensions import TypedDict

from app.models.schemas import (
    ConfidenceScore,
    ProcessingStatus,
    PurchaseOrder,
    ValidationResult,
)


class AgentState(TypedDict):
    """State that flows through the LangGraph agent."""

    # Input
    file_content: bytes
    filename: str
    content_type: str
    email_subject: str
    email_sender: str
    email_body: str

    # Extraction
    purchase_order: Optional[PurchaseOrder]
    extraction_confidence: float

    # RAG validation
    rag_context: list[str]
    validations: list[ValidationResult]

    # Scoring
    confidence: Optional[ConfidenceScore]

    # Routing
    status: Optional[ProcessingStatus]
    status_reason: str

    # Messages for LLM
    messages: Annotated[list, add_messages]

    # Error tracking
    error: Optional[str]
