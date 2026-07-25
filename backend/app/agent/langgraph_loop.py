"""
LangGraph port of the Day 5 hand-rolled loop (loop.py). Same system
prompt, same three tools, same TOOL_SCHEMAS/execute_tool from tools.py.

What LangGraph actually buys you over the hand-rolled while-loop,
concretely, having built both:
  - The agent/tool-execution/route-back cycle is declared as a graph
    (nodes + conditional edges) instead of manually tracked with a
    `while` loop and an `if not tool_use_blocks: break`. For 3 tools and
    a linear investigate-then-answer flow this is a wash in code size.
  - State (message history) is threaded through automatically via
    add_messages, instead of manually appending to a `messages` list at
    every turn — a small but real reduction in bookkeeping.
  - The real payoff shows up once the flow stops being linear: branching
    (e.g. skip to search_past_incidents first, only run propose_action
    on high confidence) becomes graph edges instead of nested if/else,
    and swapping in checkpointing/persistence or multi-agent handoff
    later is a LangGraph primitive instead of a rewrite.
  - Cost: another framework's abstractions to learn and debug through,
    and less visibility into exactly what's being sent to the model on
    each turn compared to the hand-rolled version's plain list of dicts.

This is the version left wired into the live path (see main.py); the
hand-rolled loop.py stays in the repo as the reference the above is
based on, and still runs standalone if invoked directly.
"""
import operator
import re
import uuid
from typing import Annotated, TypedDict

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import BaseMessage, HumanMessage, ToolMessage
from langchain_core.tools import StructuredTool
from langgraph.graph import END, StateGraph
from langgraph.graph.message import add_messages
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.agent.remediation import propose_action
from app.agent.retrieval import embed_and_store_incident, search_past_incidents
from app.agent.tools import execute_tool, get_metric_history, get_recent_deploys, query_logs
from app.api.ws_manager import manager
from app.core.config import settings
from app.core.logging import get_logger
from app.db.session import SessionLocal
from app.models.agent_step import AgentStep
from app.models.incident import Incident

log = get_logger(__name__)

MODEL = "claude-sonnet-5"
MAX_STEPS = 6

SYSTEM_PROMPT = """You are SentinelOps, an SRE investigation agent. You have been given \
an incident detected by an automated anomaly detector, including its Incident ID. Your \
job is to investigate the likely root cause using the tools available to you. Call tools \
to gather evidence — do not guess without evidence. Consider checking \
search_past_incidents early — a highly similar past incident is a strong prior — then \
confirm or refine with logs, recent deploys, and metric history before concluding \
anything.

If your confidence in the root cause is reasonably high (roughly 0.6 or above) and a \
specific remediation is appropriate, call propose_action (using the Incident ID you were \
given) before giving your final answer. Do not propose an action if confidence is low —\
in that case, just state the hypothesis.

Once you have enough evidence to state a root cause — whether or not you proposed an \
action — respond with plain text (no further tool calls) in EXACTLY this format, and \
nothing else:

ROOT_CAUSE: <one paragraph explaining the likely root cause, citing the specific evidence you found>
CONFIDENCE: <a number between 0.0 and 1.0>
"""

# LangChain tool wrappers around the exact same functions the hand-rolled
# loop calls — one implementation of each tool, shared by both loops.
_LANGCHAIN_TOOLS = [
    StructuredTool.from_function(func=query_logs, name="query_logs", description="Fetch recent log entries for a service, optionally filtered by level (INFO, WARN, ERROR)."),
    StructuredTool.from_function(func=get_recent_deploys, name="get_recent_deploys", description="Fetch recent deployments for a service, most recent first."),
    StructuredTool.from_function(func=get_metric_history, name="get_metric_history", description="Fetch recent time-series history for a metric (error_rate, latency_p99_ms, request_count) on a service."),
    StructuredTool.from_function(func=search_past_incidents, name="search_past_incidents", description="Search previously investigated incidents for similar symptoms via semantic similarity. Use early — a highly similar past incident is a strong prior."),
    StructuredTool.from_function(func=propose_action, name="propose_action", description="Propose a remediation (restart_pod, rollback_deploy, or scale_up). Creates a pending action requiring human approval — does not execute anything. Only call once confidence in the root cause is reasonably high."),
]


class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    incident_id: str
    step_number: int


def _broadcast_incident_update(incident: Incident) -> None:
    manager.broadcast_threadsafe({
        "type": "incident_updated",
        "incident": {
            "id": str(incident.id),
            "title": incident.title,
            "service_name": incident.service_name,
            "severity": incident.severity,
            "status": incident.status,
            "detected_metric": incident.detected_metric,
            "detected_value": incident.detected_value,
            "baseline_value": incident.baseline_value,
            "root_cause_hypothesis": incident.root_cause_hypothesis,
            "confidence_score": incident.confidence_score,
            "created_at": incident.created_at.isoformat(),
        },
    })


def _parse_final_answer(text: str) -> tuple[str, float]:
    root_cause_match = re.search(r"ROOT_CAUSE:\s*(.+?)(?=\nCONFIDENCE:|\Z)", text, re.DOTALL)
    confidence_match = re.search(r"CONFIDENCE:\s*([0-9.]+)", text)
    root_cause = root_cause_match.group(1).strip() if root_cause_match else text.strip()
    try:
        confidence = float(confidence_match.group(1)) if confidence_match else 0.5
    except ValueError:
        confidence = 0.5
    return root_cause, max(0.0, min(1.0, confidence))


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    retry=retry_if_exception_type(Exception),
    reraise=True,
)
def _invoke_llm_with_retry(llm_with_tools, messages):
    """
    Retries the LLM call itself up to 3 times with exponential backoff
    (2s, 4s, 8s) before giving up. Covers transient network blips, rate
    limits, and momentary API outages — the kind of failure that's gone
    if you just try again a few seconds later. Retrying on a bare
    Exception is deliberately broad here: langchain_anthropic's error
    types shift between versions, and for a background investigation
    task, a few extra retries on a genuinely non-retryable error costs
    nothing but a few seconds — whereas being too narrow risks silently
    not retrying a transient failure that changed shape.
    """
    return llm_with_tools.invoke(messages)


def _build_graph():
    llm = ChatAnthropic(model=MODEL, api_key=settings.anthropic_api_key, max_tokens=1024)
    llm_with_tools = llm.bind_tools(_LANGCHAIN_TOOLS)

    def agent_node(state: AgentState) -> dict:
        messages = state["messages"]
        response = _invoke_llm_with_retry(llm_with_tools, messages)
        return {"messages": [response]}

    def tools_node(state: AgentState) -> dict:
        last_message = state["messages"][-1]
        db = SessionLocal()
        tool_messages = []
        step_number = state["step_number"]

        try:
            for tool_call in last_message.tool_calls:
                step_number += 1
                try:
                    output = execute_tool(tool_call["name"], tool_call["args"])
                    status = "success"
                    error_message = None
                except Exception as exc:
                    output = {"error": str(exc)}
                    status = "failed"
                    error_message = str(exc)
                    log.warning("tool_call_failed", tool_name=tool_call["name"], error=str(exc))

                db.add(AgentStep(
                    incident_id=state["incident_id"], step_number=step_number,
                    tool_name=tool_call["name"], tool_input=tool_call["args"],
                    tool_output=output, reasoning=None, status=status, error_message=error_message,
                ))
                db.commit()

                tool_messages.append(ToolMessage(content=str(output), tool_call_id=tool_call["id"]))
        finally:
            db.close()

        return {"messages": tool_messages, "step_number": step_number}

    def should_continue(state: AgentState) -> str:
        last_message = state["messages"][-1]
        if getattr(last_message, "tool_calls", None):
            if state["step_number"] >= MAX_STEPS:
                return "end"
            return "tools"
        return "end"

    graph = StateGraph(AgentState)
    graph.add_node("agent", agent_node)
    graph.add_node("tools", tools_node)
    graph.set_entry_point("agent")
    graph.add_conditional_edges("agent", should_continue, {"tools": "tools", "end": END})
    graph.add_edge("tools", "agent")

    return graph.compile()


def run_investigation_langgraph(incident_id: uuid.UUID) -> None:
    if not settings.anthropic_api_key:
        log.warning("investigation_skipped_no_api_key", incident_id=str(incident_id))
        return

    db = SessionLocal()
    try:
        incident = db.query(Incident).filter(Incident.id == incident_id).first()
        if incident is None:
            log.warning("investigation_incident_not_found", incident_id=str(incident_id))
            return

        incident.status = "investigating"
        db.commit()

        initial_message = (
            f"Incident ID: {incident.id}\n"
            f"Incident detected: {incident.title}\n"
            f"Service: {incident.service_name}\n"
            f"Metric: {incident.detected_metric}\n"
            f"Detected value: {incident.detected_value}\n"
            f"Baseline value: {incident.baseline_value}\n"
            f"Severity: {incident.severity}\n\n"
            f"Investigate the likely root cause using your available tools."
        )

        graph = _build_graph()
        log.info("investigation_started", incident_id=str(incident_id), engine="langgraph")

        try:
            result = graph.invoke(
                {
                    "messages": [
                        ("system", SYSTEM_PROMPT),
                        HumanMessage(content=initial_message),
                    ],
                    "incident_id": str(incident_id),
                    "step_number": 0,
                },
                config={"recursion_limit": (MAX_STEPS + 1) * 2},
            )
        except Exception as exc:
            # LLM call failed even after retries (e.g. sustained API outage).
            # Degrade gracefully — flag for manual review rather than leaving
            # the incident stuck in 'investigating' with no explanation.
            incident.status = "investigation_failed"
            incident.root_cause_hypothesis = (
                f"Automated investigation failed after retries ({exc.__class__.__name__}: {exc}). "
                f"Manual review required."
            )
            incident.confidence_score = 0.0
            db.commit()
            log.error("investigation_llm_unavailable", incident_id=str(incident_id), error=str(exc))
            _broadcast_incident_update(incident)
            return

        final_message = result["messages"][-1]
        final_text = final_message.content if isinstance(final_message.content, str) else str(final_message.content)

        if getattr(final_message, "tool_calls", None):
            # Hit the step cap while the model still wanted to call tools —
            # degrade gracefully instead of leaving the incident stuck.
            incident.root_cause_hypothesis = (
                "Investigation did not converge within the step limit. Manual review recommended."
            )
            incident.confidence_score = 0.0
            db.commit()
            log.warning("investigation_max_steps_reached", incident_id=str(incident_id))
            _broadcast_incident_update(incident)
            return

        root_cause, confidence = _parse_final_answer(final_text)

        # propose_action (if the model called it) runs on its own DB
        # session and may have already moved this incident to
        # 'pending_approval' — refresh so we don't stomp on that with
        # 'root_cause_identified' below.
        db.refresh(incident)

        incident.root_cause_hypothesis = root_cause
        incident.confidence_score = confidence
        if incident.status != "pending_approval":
            incident.status = "root_cause_identified"
        db.commit()

        # Day 7: this incident is now searchable for the next similar one.
        try:
            embed_and_store_incident(incident.id)
        except Exception:
            log.exception("embed_and_store_incident_failed", incident_id=str(incident_id))

        log.info(
            "investigation_completed", incident_id=str(incident_id),
            confidence=confidence, steps_taken=result["step_number"], engine="langgraph",
        )
        _broadcast_incident_update(incident)

    except Exception:
        db.rollback()
        log.exception("investigation_loop_error", incident_id=str(incident_id))
    finally:
        db.close()
