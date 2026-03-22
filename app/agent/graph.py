"""LangGraph agent that orchestrates the full PO processing pipeline."""

import json
import logging

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langgraph.graph import END, StateGraph
from langgraph.prebuilt import ToolNode

from app.agent.state import AgentState
from app.agent.tools import ALL_TOOLS
from app.config import settings
from app.extraction.extractor import extract_from_document
from app.models.schemas import (
    ConfidenceScore,
    ProcessingStatus,
    ValidationFlag,
    ValidationResult,
)
from app.routing.router import apply_threshold_rules

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are an intelligent Purchase Order processing agent. Your job is to validate
extracted purchase order data against the company's knowledge base and procurement policies.

You have access to the following tools:
- lookup_supplier: Check if a supplier is known and approved
- lookup_product: Verify product details and pricing against the catalog
- check_procurement_policy: Query procurement policies for compliance rules
- save_approved_order: Save a validated, approved order
- flag_for_review: Flag an order that needs human attention

Your workflow:
1. Review the extracted purchase order data
2. Use lookup_supplier to verify the supplier
3. Use lookup_product for each line item to validate products and pricing
4. Use check_procurement_policy for any compliance concerns (thresholds, terms, etc.)
5. Based on your findings, either save_approved_order or flag_for_review

Be thorough but efficient. If the supplier is unknown or suspended, that's a critical flag.
If prices deviate >5% from catalog, flag it. If the order total exceeds policy thresholds, note it.

After using tools, provide your final assessment as a JSON object with:
{
  "validations": [{"field": "...", "flag": "...", "message": "...", "severity": "warning|critical"}],
  "confidence": {
    "overall": 0.0-1.0,
    "extraction": 0.0-1.0,
    "supplier_match": 0.0-1.0,
    "product_match": 0.0-1.0,
    "policy_compliance": 0.0-1.0
  },
  "decision": "approved|flagged_for_review|rejected",
  "decision_reason": "..."
}
"""


def build_llm():
    return ChatAnthropic(
        model=settings.model_name,
        anthropic_api_key=settings.anthropic_api_key,
        max_tokens=4096,
        temperature=0,
    ).bind_tools(ALL_TOOLS)


# --- Graph Nodes ---


def extract_node(state: AgentState) -> dict:
    """Extract structured data from the document."""
    logger.info(f"Extracting data from {state['filename']}")
    try:
        po, confidence = extract_from_document(
            state["file_content"],
            state["filename"],
            state["content_type"],
        )
        return {
            "purchase_order": po,
            "extraction_confidence": confidence,
            "messages": [
                HumanMessage(
                    content=(
                        f"I have extracted the following purchase order from '{state['filename']}' "
                        f"(sent by {state.get('email_sender', 'unknown')} "
                        f"with subject '{state.get('email_subject', '')}').\n\n"
                        f"Extraction confidence: {confidence:.2f}\n\n"
                        f"Extracted PO data:\n"
                        f"```json\n{po.model_dump_json(indent=2)}\n```\n\n"
                        "Please validate this purchase order against our knowledge base and policies. "
                        "Check the supplier, verify product details and pricing, and ensure policy compliance. "
                        "Then either approve or flag for review."
                    )
                )
            ],
        }
    except Exception as e:
        logger.error(f"Extraction failed: {e}")
        return {
            "error": str(e),
            "extraction_confidence": 0.0,
            "messages": [
                HumanMessage(content=f"Extraction failed for {state['filename']}: {e}")
            ],
        }


def validate_node(state: AgentState) -> dict:
    """LLM agent validates the PO using tools."""
    if state.get("error"):
        return {
            "validations": [
                ValidationResult(
                    field="document",
                    flag=ValidationFlag.LOW_EXTRACTION_CONFIDENCE,
                    message=f"Extraction failed: {state['error']}",
                    severity="critical",
                )
            ],
            "confidence": ConfidenceScore(
                overall=0.0,
                extraction=0.0,
                supplier_match=0.0,
                product_match=0.0,
                policy_compliance=0.0,
            ),
            "status": ProcessingStatus.FLAGGED,
            "status_reason": f"Extraction error: {state['error']}",
        }

    llm = build_llm()
    messages = [SystemMessage(content=SYSTEM_PROMPT)] + state["messages"]
    response = llm.invoke(messages)
    return {"messages": [response]}


def tool_executor(state: AgentState) -> dict:
    """Execute tools called by the LLM."""
    tool_node = ToolNode(ALL_TOOLS)
    result = tool_node.invoke(state)
    return result


def assessment_node(state: AgentState) -> dict:
    """LLM provides final assessment after tool use."""
    llm = build_llm()
    messages = [SystemMessage(content=SYSTEM_PROMPT)] + state["messages"]
    messages.append(
        HumanMessage(
            content=(
                "Based on all the information gathered, provide your final assessment. "
                "Include your validation findings, confidence scores, and decision. "
                "Then take the appropriate action: save_approved_order or flag_for_review."
            )
        )
    )
    response = llm.invoke(messages)
    return {"messages": [response]}


def route_decision_node(state: AgentState) -> dict:
    """Parse the final decision from the agent's messages and set state."""
    messages = state["messages"]
    po = state.get("purchase_order")

    # Find the last AI message that contains a decision
    validations = []
    confidence = ConfidenceScore(
        overall=state.get("extraction_confidence", 0.5),
        extraction=state.get("extraction_confidence", 0.5),
        supplier_match=0.5,
        product_match=0.5,
        policy_compliance=0.5,
    )
    status = ProcessingStatus.FLAGGED
    status_reason = "Could not determine decision from agent"

    rag_context = []
    for msg in messages:
        if hasattr(msg, "content") and isinstance(msg.content, str):
            content = msg.content
            # Collect RAG context
            if "Supplier:" in content or "Product:" in content or "policy" in content.lower():
                rag_context.append(content[:500])

            # Try parsing JSON from agent response
            try:
                # Find JSON in the message
                if "{" in content and "decision" in content:
                    start = content.index("{")
                    # Find the matching closing brace
                    depth = 0
                    end = start
                    for i, c in enumerate(content[start:], start):
                        if c == "{":
                            depth += 1
                        elif c == "}":
                            depth -= 1
                            if depth == 0:
                                end = i + 1
                                break
                    json_str = content[start:end]
                    data = json.loads(json_str)

                    if "confidence" in data:
                        conf_data = data["confidence"]
                        confidence = ConfidenceScore(
                            overall=conf_data.get("overall", 0.5),
                            extraction=conf_data.get("extraction", state.get("extraction_confidence", 0.5)),
                            supplier_match=conf_data.get("supplier_match", 0.5),
                            product_match=conf_data.get("product_match", 0.5),
                            policy_compliance=conf_data.get("policy_compliance", 0.5),
                        )

                    if "validations" in data:
                        for v in data["validations"]:
                            try:
                                validations.append(ValidationResult(**v))
                            except Exception:
                                pass

                    decision = data.get("decision", "flagged_for_review")
                    if decision == "approved":
                        status = ProcessingStatus.APPROVED
                    elif decision == "rejected":
                        status = ProcessingStatus.REJECTED
                    else:
                        status = ProcessingStatus.FLAGGED
                    status_reason = data.get("decision_reason", "")
            except (json.JSONDecodeError, ValueError):
                continue

    # Safety net: apply threshold rules to catch cases the LLM might miss
    if status == ProcessingStatus.APPROVED and po:
        rule_status, rule_reason = apply_threshold_rules(po, confidence, validations)
        if rule_status != ProcessingStatus.APPROVED:
            logger.info(f"Safety net override: LLM approved but rules say {rule_status}: {rule_reason}")
            status = rule_status
            status_reason = rule_reason

    return {
        "validations": validations,
        "confidence": confidence,
        "status": status,
        "status_reason": status_reason,
        "rag_context": rag_context[-5:],
    }


# --- Routing Functions ---


def should_use_tools(state: AgentState) -> str:
    """Check if the last message has tool calls."""
    messages = state["messages"]
    if not messages:
        return "assess"
    last_message = messages[-1]
    if hasattr(last_message, "tool_calls") and last_message.tool_calls:
        return "tools"
    return "assess"


def should_continue_tools(state: AgentState) -> str:
    """After tool execution, go back to validation for more tool calls or assessment."""
    return "validate"


# --- Build Graph ---


def build_graph() -> StateGraph:
    """Build the LangGraph processing pipeline."""
    graph = StateGraph(AgentState)

    # Add nodes
    graph.add_node("extract", extract_node)
    graph.add_node("validate", validate_node)
    graph.add_node("tools", tool_executor)
    graph.add_node("assess", assessment_node)
    graph.add_node("route", route_decision_node)

    # Set entry point
    graph.set_entry_point("extract")

    # Add edges
    graph.add_edge("extract", "validate")
    graph.add_conditional_edges(
        "validate",
        should_use_tools,
        {"tools": "tools", "assess": "assess"},
    )
    graph.add_edge("tools", "validate")
    graph.add_conditional_edges(
        "assess",
        should_use_tools,
        {"tools": "tools", "assess": "route"},
    )
    graph.add_edge("route", END)

    return graph


def get_compiled_graph():
    """Return a compiled graph ready for invocation."""
    graph = build_graph()
    return graph.compile()
