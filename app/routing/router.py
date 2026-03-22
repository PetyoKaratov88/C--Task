"""Routing logic — decides what happens with a processed PO."""

import json
import logging
from pathlib import Path

from app.config import settings
from app.models.schemas import (
    ConfidenceScore,
    ProcessingResult,
    ProcessingStatus,
    PurchaseOrder,
    ValidationResult,
)

logger = logging.getLogger(__name__)


def route_result(result: ProcessingResult) -> ProcessingResult:
    """Apply routing rules and persist the result."""
    data_dir = Path(settings.data_dir)

    if result.status == ProcessingStatus.APPROVED:
        out_dir = data_dir / "processed"
        out_dir.mkdir(parents=True, exist_ok=True)
        filepath = out_dir / f"PO_{result.purchase_order.po_number}.json"
        filepath.write_text(result.model_dump_json(indent=2))
        logger.info(f"Approved PO {result.purchase_order.po_number} saved to {filepath}")

    elif result.status in (ProcessingStatus.FLAGGED, ProcessingStatus.REJECTED):
        out_dir = data_dir / "flagged"
        out_dir.mkdir(parents=True, exist_ok=True)
        filepath = out_dir / f"REVIEW_{result.purchase_order.po_number}.json"
        filepath.write_text(result.model_dump_json(indent=2))
        logger.info(
            f"Flagged PO {result.purchase_order.po_number} for review: {result.status_reason}"
        )

    return result


def apply_threshold_rules(
    po: PurchaseOrder,
    confidence: ConfidenceScore,
    validations: list[ValidationResult],
) -> tuple[ProcessingStatus, str]:
    """Determine status based on confidence threshold and validation flags."""
    threshold = settings.confidence_threshold

    # Critical flags always require review
    critical_flags = [v for v in validations if v.severity == "critical"]
    if critical_flags:
        reasons = "; ".join(f.message for f in critical_flags)
        return ProcessingStatus.FLAGGED, f"Critical flags: {reasons}"

    # Low overall confidence
    if confidence.overall < threshold:
        return (
            ProcessingStatus.FLAGGED,
            f"Low confidence ({confidence.overall:.2f} < {threshold})",
        )

    # Many warnings
    warnings = [v for v in validations if v.severity == "warning"]
    if len(warnings) >= 3:
        return (
            ProcessingStatus.FLAGGED,
            f"Multiple warnings ({len(warnings)} issues found)",
        )

    return ProcessingStatus.APPROVED, "All checks passed"
