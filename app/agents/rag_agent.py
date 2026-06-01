"""LangGraph-based RAG agent with production-grade workflow."""
import json
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, TypedDict

from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import END, StateGraph
from langgraph.graph.graph import CompiledGraph
from opentelemetry import trace

from app.config.settings import get_logger, settings
from app.guardrails.guardrails import access_control, content_guardrail, rate_limiter
from app.observability import (
    QUERY_CONFIDENCE_SCORE,
    QUERY_FALLBACK_TOTAL,
    QUERY_REQUESTS_TOTAL,
    QUERY_RETRIEVED_DOCUMENTS,
    get_tracer,
)
from app.tools import LEGAL_TOOLS, get_tool_schemas
from app.retrieval.vector_store import vector_store
from app.routing.router import RoutingDecision, query_router
from app.schemas.document import RetrievalResult
from app.schemas.query import QueryRequest, QueryResponse

logger = get_logger(__name__)
tracer = get_tracer(__name__)


class AgentState(TypedDict):
    """State passed through the LangGraph workflow."""

    query_id: str
    original_query: str
    query: str
    rewritten_query: str
    user_id: str
    user_role: str
    request_jurisdiction: Optional[str]
    is_valid: bool
    authorized: bool
    validation_error: Optional[str]
    route: Optional[RoutingDecision]
    route_confidence: float
    retrieval_quality: str
    retrieval_quality_score: float
    retrieved_documents: List[RetrievalResult]
    sources: List[str]
    answer: str
    confidence_score: float
    citation_coverage: float
    claim_support_ratio: float
    metadata: Dict[str, Any]
    memory_summary: str
    recent_messages: List[Dict[str, Any]]
    error: Optional[str]
    escalation_reason: Optional[str]
    audit_log: List[Dict[str, Any]]
    messages: List[Any]  # LangChain Message objects
    pending_tool_calls: List[Dict[str, Any]]  # Tool calls from LLM
    tool_results: List[Dict[str, Any]]  # Results from tool execution
    tool_iterations: int  # Number of tool-call loop iterations


class LegalRAGAgent:
    """Production-grade legal RAG agent with LangGraph workflow."""

    def __init__(self):
        """Initialize RAG agent with LLM and workflow graph."""
        self.llm = ChatOpenAI(
            model_name=settings.OPENAI_MODEL,
            temperature=settings.TEMPERATURE,
            openai_api_key=settings.OPENAI_API_KEY,
            max_retries=settings.MAX_RETRIES,
            request_timeout=settings.REQUEST_TIMEOUT,
        )
        self.graph = self._build_workflow_graph()

    def _build_workflow_graph(self) -> CompiledGraph:
        """Build the LangGraph workflow for RAG processing."""
        workflow = StateGraph(AgentState)

        workflow.add_node("validate_input", self._validate_input_node)
        workflow.add_node("rate_limit_check", self._rate_limit_check_node)
        workflow.add_node("route_query", self._route_query_node)
        workflow.add_node("authorize_request", self._authorize_request_node)
        workflow.add_node("rewrite_or_expand_query", self._rewrite_or_expand_query_node)
        workflow.add_node("retrieve_documents", self._retrieve_documents_node)
        workflow.add_node("rerank_documents", self._rerank_documents_node)
        workflow.add_node(
            "assess_retrieval_quality",
            self._assess_retrieval_quality_node,
        )
        workflow.add_node("generate_answer", self._generate_answer_node)
        workflow.add_node("tool_call", self._tool_call_node)
        workflow.add_node("citation_check", self._citation_check_node)
        workflow.add_node("validate_output", self._validate_output_node)
        workflow.add_node("fallback_or_escalate", self._fallback_or_escalate_node)
        workflow.add_node("persist_audit_log", self._audit_log_node)

        workflow.set_entry_point("validate_input")

        workflow.add_conditional_edges(
            "validate_input",
            self._check_input_validation_condition,
            {
                "invalid": "fallback_or_escalate",
                "valid": "rate_limit_check",
            },
        )
        workflow.add_conditional_edges(
            "rate_limit_check",
            self._check_rate_limit_condition,
            {
                "blocked": "fallback_or_escalate",
                "allowed": "route_query",
            },
        )
        workflow.add_conditional_edges(
            "route_query",
            self._check_route_condition,
            {
                "fallback": "fallback_or_escalate",
                "continue": "authorize_request",
            },
        )
        workflow.add_conditional_edges(
            "authorize_request",
            self._check_authorization_condition,
            {
                "denied": "fallback_or_escalate",
                "allowed": "rewrite_or_expand_query",
            },
        )
        workflow.add_edge("rewrite_or_expand_query", "retrieve_documents")
        workflow.add_edge("retrieve_documents", "rerank_documents")
        workflow.add_edge("rerank_documents", "assess_retrieval_quality")
        workflow.add_conditional_edges(
            "assess_retrieval_quality",
            self._check_retrieval_condition,
            {
                "strong": "generate_answer",
                "weak": "fallback_or_escalate",
                "none": "fallback_or_escalate",
            },
        )
        workflow.add_conditional_edges(
            "generate_answer",
            self._check_tool_call_condition,
            {
                "tools": "tool_call",
                "fallback": "fallback_or_escalate",
                "continue": "citation_check",
            },
        )
        workflow.add_edge("tool_call", "generate_answer")  # Agentic loop: after tools, regenerate answer
        workflow.add_edge("citation_check", "validate_output")
        workflow.add_edge("validate_output", "persist_audit_log")
        workflow.add_edge("fallback_or_escalate", "persist_audit_log")
        workflow.add_edge("persist_audit_log", END)

        return workflow.compile()

    def _record_event(
        self,
        state: AgentState,
        event: str,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Append a workflow audit event."""
        state["audit_log"].append(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "event": event,
                "details": details or {},
            }
        )
        current_span = trace.get_current_span()
        if current_span.is_recording():
            current_span.add_event(event, self._sanitize_span_attributes(details or {}))

    def _sanitize_span_attributes(self, attributes: Dict[str, Any]) -> Dict[str, Any]:
        """Drop unsupported span attribute values such as None from event metadata."""
        sanitized: Dict[str, Any] = {}
        for key, value in attributes.items():
            if value is None:
                continue
            if isinstance(value, (bool, str, bytes, int, float)):
                sanitized[key] = value
                continue
            if isinstance(value, (list, tuple)) and all(
                isinstance(item, (bool, str, bytes, int, float)) for item in value
            ):
                sanitized[key] = list(value)
                continue
            sanitized[key] = str(value)
        return sanitized

    def _keyword_terms(self, text: str) -> set[str]:
        """Extract normalized query keywords for lightweight scoring."""
        return {term for term in re.findall(r"[a-z0-9]+", text.lower()) if len(term) > 2}

    def _build_search_filters(self, request: QueryRequest) -> Dict[str, Any]:
        """Build metadata filters supported by the vector store."""
        filters = dict(request.metadata_filters or {})
        if request.jurisdiction:
            filters.setdefault("jurisdiction", request.jurisdiction)
        if request.document_types and len(request.document_types) == 1:
            filters.setdefault("document_type", request.document_types[0])
        return filters

    def _infer_query_intent(self, query: str, route: Optional[RoutingDecision]) -> str:
        """Infer a lightweight retrieval intent from query text and route."""
        query_lower = query.lower()
        if route == RoutingDecision.COMPARISON or "compare" in query_lower:
            return "comparison"
        if route == RoutingDecision.COMPLIANCE_CHECK or "compliance" in query_lower:
            return "compliance"
        if route == RoutingDecision.SUMMARIZATION or "summar" in query_lower:
            return "summarization"
        if route == RoutingDecision.RISK_ASSESSMENT or "risk" in query_lower:
            return "risk_assessment"
        if "clause" in query_lower or "obligation" in query_lower:
            return "clause_lookup"
        return "general_search"

    def _extract_inferred_filters(self, query: str) -> Dict[str, Any]:
        """Infer metadata filters directly from natural language query text."""
        inferred: Dict[str, Any] = {}
        query_lower = query.lower()

        # Detect common jurisdiction hints.
        jurisdiction_patterns = [
            (r"\b(us-ca|us-ny|eu|uk)\b", None),
            (r"\bcalifornia\b", "US-CA"),
            (r"\bnew\s+york\b", "US-NY"),
            (r"\beuropean\s+union\b|\beu\b", "EU"),
            (r"\bunited\s+kingdom\b|\buk\b", "UK"),
            (r"\bindia\b|\bindian\b", "IN"),
        ]
        for pattern, fixed_value in jurisdiction_patterns:
            match = re.search(pattern, query_lower)
            if match:
                inferred["jurisdiction"] = fixed_value or match.group(1).upper()
                break

        # Detect document type hints.
        doc_type_hints = {
            "agreement": "agreement",
            "contract": "contract",
            "policy": "policy",
            "nda": "nda",
            "terms": "terms",
            "compliance": "compliance",
        }
        for token, doc_type in doc_type_hints.items():
            if token in query_lower:
                inferred["document_type"] = doc_type
                break

        # Detect version hints (e.g. "version 2.1" or "v2").
        version_match = re.search(r"\b(?:version\s*|v)(\d+(?:\.\d+)?)\b", query_lower)
        if version_match:
            inferred["version"] = version_match.group(1)

        # ------------------------------------------------------------------
        # Numeric/date range inference from natural language
        # ------------------------------------------------------------------

        def _parse_amount(raw: str) -> float:
            """Parse number strings like '100k', '1.5m', '250,000' into float."""
            raw = raw.replace(",", "").lower()
            if raw.endswith("m"):
                return float(raw[:-1]) * 1_000_000
            if raw.endswith("k"):
                return float(raw[:-1]) * 1_000
            return float(raw)

        # penalty_amount_usd patterns:
        # "penalty over 100k", "penalties above $250,000", "penalty exceeding 1m"
        # "penalty under 50k", "penalty below $10000", "penalty up to 500000"
        penalty_patterns = [
            (r"penalt(?:y|ies)\s+(?:over|above|exceeding|greater\s+than|more\s+than)\s+\$?([\d,.]+[km]?)", "$gte"),
            (r"penalt(?:y|ies)\s+(?:under|below|less\s+than|up\s+to|at\s+most)\s+\$?([\d,.]+[km]?)", "$lte"),
            (r"penalt(?:y|ies)\s+(?:of\s+at\s+least|minimum|min)\s+\$?([\d,.]+[km]?)", "$gte"),
            (r"\$?([\d,.]+[km]?)\s+(?:or\s+more)\s+penalt", "$gte"),
            (r"\$?([\d,.]+[km]?)\s+(?:or\s+less)\s+penalt", "$lte"),
        ]
        for pat, op in penalty_patterns:
            m = re.search(pat, query_lower)
            if m:
                try:
                    inferred["penalty_amount_usd"] = {op: _parse_amount(m.group(1))}
                except ValueError:
                    pass
                break

        # risk_score patterns:
        # "risk above 0.8", "risk score over 0.5", "high risk above 0.7"
        # "risk below 0.3", "low risk under 0.4"
        risk_patterns = [
            (r"risk(?:\s+score)?\s+(?:above|over|exceeding|greater\s+than|more\s+than|higher\s+than)\s+(0?\.\d+|\d+(?:\.\d+)?)", "$gte"),
            (r"risk(?:\s+score)?\s+(?:below|under|less\s+than|lower\s+than)\s+(0?\.\d+|\d+(?:\.\d+)?)", "$lte"),
            (r"(?:high\s+risk|risky)\s+(?:above|over)\s+(0?\.\d+)", "$gte"),
            (r"(?:low\s+risk|safe)\s+(?:below|under)\s+(0?\.\d+)", "$lte"),
        ]
        for pat, op in risk_patterns:
            m = re.search(pat, query_lower)
            if m:
                try:
                    inferred["risk_score"] = {op: float(m.group(1))}
                except ValueError:
                    pass
                break

        # sla_hours patterns:
        # "SLA within 24 hours", "response within 48h", "SLA under 72 hours"
        sla_patterns = [
            (r"sla\s+(?:within|under|of|at\s+most)\s+(\d+)\s*h(?:ours?)?", "$lte"),
            (r"response\s+(?:within|under|in)\s+(\d+)\s*h(?:ours?)?", "$lte"),
            (r"(?:within|under|in)\s+(\d+)\s*h(?:ours?)?\s+sla", "$lte"),
            (r"sla\s+(?:above|over|at\s+least|minimum)\s+(\d+)\s*h(?:ours?)?", "$gte"),
        ]
        for pat, op in sla_patterns:
            m = re.search(pat, query_lower)
            if m:
                try:
                    inferred["sla_hours"] = {op: int(m.group(1))}
                except ValueError:
                    pass
                break

        # fiscal_year patterns:
        # "after 2025", "since 2026", "before 2027", "fiscal year 2025"
        # "from 2024 onwards", "in 2026"
        fy_patterns = [
            (r"(?:after|since|from)\s+(20\d\d)\b", "$gte"),
            (r"(?:before|until|prior\s+to)\s+(20\d\d)\b", "$lt"),
            (r"fiscal\s+year\s+(20\d\d)\b", "$eq"),
            (r"\bin\s+(20\d\d)\b(?!\s*-)", "$eq"),
            (r"(20\d\d)\s+(?:onwards?|and\s+beyond|or\s+later)", "$gte"),
            (r"(20\d\d)\s+or\s+(?:earlier|before)", "$lte"),
        ]
        for pat, op in fy_patterns:
            m = re.search(pat, query_lower)
            if m:
                try:
                    val = int(m.group(1))
                    inferred["fiscal_year"] = val if op == "$eq" else {op: val}
                except ValueError:
                    pass
                break

        # effective_timestamp: "effective after 2025-06-01", "contracts from 2026"
        # Convert date string to Unix timestamp
        date_patterns = [
            (r"effective\s+(?:after|from|since)\s+(20\d\d-\d{2}-\d{2})", "$gte"),
            (r"effective\s+(?:before|until)\s+(20\d\d-\d{2}-\d{2})", "$lte"),
            (r"(?:signed|starting|commencing)\s+(?:after|from)\s+(20\d\d-\d{2}-\d{2})", "$gte"),
        ]
        for pat, op in date_patterns:
            m = re.search(pat, query_lower)
            if m:
                try:
                    from datetime import datetime, timezone as _tz
                    ts = int(datetime.strptime(m.group(1), "%Y-%m-%d").replace(tzinfo=_tz.utc).timestamp())
                    inferred["effective_timestamp"] = {op: ts}
                except ValueError:
                    pass
                break

        return inferred

    def _resolve_search_filters(
        self,
        state: AgentState,
    ) -> tuple[Dict[str, Any], Dict[str, Any]]:
        """Merge explicit and inferred filters, and return diagnostics metadata."""
        explicit_filters = dict(state["metadata"].get("search_filters") or {})
        inferred_filters = self._extract_inferred_filters(state["original_query"])

        # Explicit API filters always win over inferred values.
        merged_filters = dict(inferred_filters)
        merged_filters.update(explicit_filters)

        intent = self._infer_query_intent(state["original_query"], state.get("route"))
        diagnostics = {
            "query_intent": intent,
            "explicit_filters": explicit_filters,
            "inferred_filters": inferred_filters,
            "effective_filters": merged_filters,
        }
        return merged_filters, diagnostics

    def _build_extract_fallback_answer(self, state: AgentState) -> str:
        """Return an extractive fallback when generation fails."""
        lines = ["I found relevant material but could not complete model generation. Key excerpts:"]
        for doc in state["retrieved_documents"][:3]:
            excerpt = doc.content.split(".")[0].strip()
            lines.append(f"- {doc.document_id}: {excerpt}.")
        lines.append("")
        lines.append(f"Sources: {', '.join(state['sources'])}")
        return "\n".join(lines)

    def _validate_input_node(self, state: AgentState) -> AgentState:
        """Node: Validate input query against guardrails."""
        with tracer.start_as_current_span("agent.validate_input") as span:
            span.set_attribute("query.id", state["query_id"])
            logger.info("validate_input_started", query_id=state["query_id"])
            try:
                is_valid, error = content_guardrail.validate_input_query(state["original_query"])
                state["is_valid"] = is_valid
                state["validation_error"] = error
                self._record_event(state, "validate_input", {"is_valid": is_valid, "error": error})
                if not is_valid:
                    logger.warning("input_validation_failed", query_id=state["query_id"], error=error)
            except Exception as exc:
                logger.exception("validate_input_error", query_id=state["query_id"], error=str(exc))
                state["is_valid"] = False
                state["validation_error"] = str(exc)
                state["error"] = str(exc)
        return state

    def _rate_limit_check_node(self, state: AgentState) -> AgentState:
        """Node: Check rate limiting for user."""
        logger.info("rate_limit_check_started", query_id=state["query_id"], user_id=state["user_id"])
        try:
            if not rate_limiter.is_allowed(state["user_id"]):
                state["error"] = "Rate limit exceeded. Please try again later."
                state["answer"] = state["error"]
                state["confidence_score"] = 0.0
                self._record_event(state, "rate_limit_check", {"allowed": False})
            else:
                self._record_event(state, "rate_limit_check", {"allowed": True})
        except Exception as exc:
            logger.exception("rate_limit_check_error", query_id=state["query_id"], error=str(exc))
            state["error"] = str(exc)
        return state

    def _route_query_node(self, state: AgentState) -> AgentState:
        """Node: Route query to appropriate handler."""
        with tracer.start_as_current_span("agent.route_query") as span:
            logger.info("route_query_started", query_id=state["query_id"], query=state["original_query"])
            try:
                route, confidence = query_router.route_query(state["original_query"])
                state["route"] = route
                state["route_confidence"] = confidence
                state["metadata"]["route"] = route.value
                state["metadata"]["route_confidence"] = confidence
                span.set_attribute("query.route", route.value)
                span.set_attribute("query.route_confidence", confidence)
                self._record_event(
                    state,
                    "route_query",
                    {"route": route.value, "confidence": confidence},
                )
                logger.info("route_query_completed", query_id=state["query_id"], route=route.value, confidence=confidence)
            except Exception as exc:
                logger.exception("route_query_error", query_id=state["query_id"], error=str(exc))
                state["error"] = f"Routing failed: {exc}"
        return state

    def _authorize_request_node(self, state: AgentState) -> AgentState:
        """Node: Apply request-level access control."""
        jurisdiction = state.get("request_jurisdiction")
        allowed = access_control.can_access_document(
            "request",
            state["user_role"],
            jurisdiction,
        )
        state["authorized"] = allowed
        if not allowed:
            state["error"] = "Request is not authorized for the supplied role or jurisdiction."
            state["escalation_reason"] = "authorization_denied"
        self._record_event(
            state,
            "authorize_request",
            {
                "authorized": allowed,
                "user_role": state["user_role"],
                "jurisdiction": jurisdiction,
            },
        )
        return state

    def _rewrite_or_expand_query_node(self, state: AgentState) -> AgentState:
        """Node: Rewrite the query to improve retrieval recall."""
        query = state["original_query"].strip()
        expansions: List[str] = []
        query_lower = query.lower()

        if "clause" in query_lower or "clauses" in query_lower:
            expansions.append("obligations requirements provisions")
        if "data protection" in query_lower or "privacy" in query_lower:
            expansions.append("security breach notification retention processing")
        if state.get("request_jurisdiction"):
            expansions.append(state["request_jurisdiction"])
        if state.get("route") == RoutingDecision.COMPLIANCE_CHECK:
            expansions.append("compliance controls audit obligations")

        rewritten_query = " ".join([query] + expansions).strip()
        state["rewritten_query"] = rewritten_query
        state["query"] = rewritten_query
        state["metadata"]["rewritten_query"] = rewritten_query
        self._record_event(
            state,
            "rewrite_or_expand_query",
            {"rewritten": rewritten_query != query},
        )
        return state

    def _retrieve_documents_node(self, state: AgentState) -> AgentState:
        """Node: Retrieve relevant documents from vector store."""
        route = state.get("route")
        if not route:
            state["retrieved_documents"] = []
            return state

        with tracer.start_as_current_span("agent.retrieve_documents") as span:
            logger.info("retrieve_documents_started", query_id=state["query_id"], route=route.value)
            try:
                if not query_router.should_retrieve_documents(route):
                    state["retrieved_documents"] = []
                    return state

                effective_filters, filter_diagnostics = self._resolve_search_filters(state)
                state["metadata"]["retrieval_intent"] = filter_diagnostics["query_intent"]
                state["metadata"]["search_filters"] = effective_filters
                state["metadata"]["search_filter_diagnostics"] = filter_diagnostics

                results = vector_store.search(
                    state["rewritten_query"],
                    top_k=state["metadata"].get("max_results", 5),
                    metadata_filters=effective_filters,
                )

                valid_results: List[RetrievalResult] = []
                for result in results:
                    result_jurisdiction = result.metadata.jurisdiction or state.get("request_jurisdiction")
                    if not access_control.can_access_document(
                        result.document_id,
                        state["user_role"],
                        result_jurisdiction,
                    ):
                        continue

                    if result.relevance_score >= settings.GUARDRAIL_CONFIDENCE_THRESHOLD:
                        is_content_valid, _, _ = content_guardrail.validate_retrieved_content(
                            result.content,
                            result.document_id,
                        )
                        if is_content_valid:
                            valid_results.append(result)

                if not valid_results and results:
                    for result in results[:3]:
                        is_content_valid, _, _ = content_guardrail.validate_retrieved_content(
                            result.content,
                            result.document_id,
                        )
                        if is_content_valid:
                            valid_results.append(result)

                state["retrieved_documents"] = valid_results
                state["sources"] = list({doc.document_id for doc in valid_results})
                state["metadata"]["documents_retrieved"] = len(valid_results)
                span.set_attribute("retrieval.count", len(valid_results))
                self._record_event(
                    state,
                    "retrieve_documents",
                    {"retrieved": len(valid_results)},
                )
                logger.info("retrieve_documents_completed", query_id=state["query_id"], retrieved=len(valid_results), sources=state["sources"])
            except Exception as exc:
                logger.exception("retrieve_documents_error", query_id=state["query_id"], error=str(exc))
                state["error"] = f"Document retrieval failed: {exc}"
                state["retrieved_documents"] = []
        return state

    def _rerank_documents_node(self, state: AgentState) -> AgentState:
        """Node: Rerank retrieved documents using lightweight lexical overlap."""
        if not state["retrieved_documents"]:
            return state

        query_terms = self._keyword_terms(state["original_query"])

        def rank_key(result: RetrievalResult) -> float:
            content_terms = self._keyword_terms(result.content)
            overlap = len(query_terms & content_terms) / max(len(query_terms), 1)
            return result.relevance_score + (overlap * 0.25)

        state["retrieved_documents"] = sorted(
            state["retrieved_documents"],
            key=rank_key,
            reverse=True,
        )
        self._record_event(
            state,
            "rerank_documents",
            {"reranked_count": len(state["retrieved_documents"])},
        )
        return state

    def _assess_retrieval_quality_node(self, state: AgentState) -> AgentState:
        """Node: Assess whether retrieved evidence is sufficient to answer."""
        retrieved = state["retrieved_documents"]
        if not retrieved:
            state["retrieval_quality"] = "none"
            state["retrieval_quality_score"] = 0.0
        else:
            top_score = retrieved[0].relevance_score
            source_count = len({doc.document_id for doc in retrieved})
            quality = "strong" if top_score >= 0.45 and source_count >= 1 else "weak"
            if state.get("route") == RoutingDecision.COMPARISON and source_count < 2:
                quality = "weak"
            state["retrieval_quality"] = quality
            state["retrieval_quality_score"] = top_score

        state["metadata"]["retrieval_quality"] = state["retrieval_quality"]
        state["metadata"]["retrieval_quality_score"] = state["retrieval_quality_score"]
        self._record_event(
            state,
            "assess_retrieval_quality",
            {
                "quality": state["retrieval_quality"],
                "score": state["retrieval_quality_score"],
            },
        )
        return state

    def _generate_answer_node(self, state: AgentState) -> AgentState:
        """Node: Generate answer from retrieved documents (with tool-calling capability)."""
        logger.info("generate_answer_started", query_id=state["query_id"], retrieved=len(state["retrieved_documents"]))
        try:
            context = "\n\n".join(
                [
                    f"[{doc.document_id} | {doc.metadata.title}] {doc.content}"
                    for doc in state["retrieved_documents"][:3]
                ]
            )
            recent_messages_text = "\n".join(
                [
                    f"- {msg.get('role', 'unknown')}: {str(msg.get('content', ''))[:180]}"
                    for msg in state.get("recent_messages", [])[-4:]
                ]
            )
            memory_summary = state.get("memory_summary") or ""

            system_prompt = (
                "You are a legal document expert assistant with access to specialized tools. "
                "Provide accurate, well-reasoned answers based on the provided legal documents. "
                "You can use tools to lookup contracts, check compliance, calculate penalties, or find precedents. "
                "Always cite source document IDs in square brackets such as [DP-CLAUSE-001]. "
                "If the context is insufficient, you may use the lookup_contract or check_compliance tools. "
                "If the user asks about specific contract penalties, use the calculate_penalty tool. "
                "Do not provide legal advice; only provide factual information from documents."
            )
            user_prompt = (
                f"Based on the following legal documents, answer this query:\n\n"
                f"Query: {state['original_query']}\n\n"
                f"Conversation summary (if relevant):\n{memory_summary or 'None'}\n\n"
                f"Recent conversation turns (if relevant):\n{recent_messages_text or 'None'}\n\n"
                f"Documents:\n{context}\n\n"
                "Provide a concise answer with citations. Use available tools if they would be helpful."
            )

            # Bind tools to the LLM
            tool_schemas = get_tool_schemas()
            llm_with_tools = self.llm.bind_tools(tool_schemas)

            # Keep the most recent tool loop messages so the model can
            # finalize after receiving tool outputs instead of re-calling tools forever.
            prior_messages = state.get("messages", [])[-12:]
            response = llm_with_tools.invoke(
                [
                    SystemMessage(content=system_prompt),
                    HumanMessage(content=user_prompt),
                    *prior_messages,
                ]
            )

            # Store the response (may include tool calls)
            state["messages"].append(response)
            
            # Check if the LLM wants to call tools
            if hasattr(response, "tool_calls") and response.tool_calls:
                state["pending_tool_calls"] = response.tool_calls
                state["answer"] = response.content or "Processing your request with specialized tools..."
            else:
                state["answer"] = response.content
                state["pending_tool_calls"] = []

            self._record_event(state, "generate_answer", {"generated": True, "tool_calls": len(state.get("pending_tool_calls", []))})
        except Exception as exc:
            logger.exception("generate_answer_error", query_id=state["query_id"], error=str(exc))
            state["error"] = f"Answer generation failed: {exc}"
            state["answer"] = "Unable to generate answer due to an error."
            state["confidence_score"] = 0.0
            state["pending_tool_calls"] = []
        return state

    async def _execute_tool_call(self, tool_name: str, tool_input: dict) -> str:
        """Execute a single tool call."""
        if tool_name not in LEGAL_TOOLS:
            return json.dumps({"error": f"Tool '{tool_name}' not found"})
        
        try:
            tool_func = LEGAL_TOOLS[tool_name]["callable"]
            result = await tool_func(**tool_input)
            return json.dumps(result)
        except Exception as e:
            return json.dumps({"error": f"Tool execution failed: {str(e)}"})

    def _tool_call_node(self, state: AgentState) -> AgentState:
        """Node: Execute tool calls from the LLM."""
        logger.info("tool_call_started", query_id=state["query_id"], num_tools=len(state.get("pending_tool_calls", [])))
        
        import asyncio
        
        tool_results = []
        for tool_call in state.get("pending_tool_calls", []):
            tool_name = tool_call.get("name") or tool_call.get("type")
            tool_input = tool_call.get("args", {})
            
            logger.info("tool_call_executing", query_id=state["query_id"], tool=tool_name, input=tool_input)
            
            # Execute the tool (handle both sync and async)
            result = asyncio.run(self._execute_tool_call(tool_name, tool_input))
            tool_results.append({
                "tool": tool_name,
                "input": tool_input,
                "output": result,
            })
            
            # Add tool result to messages for context in next generation.
            # LangChain ToolMessage expects tool_call_id (not tool_use_id).
            state["messages"].append(ToolMessage(content=result, tool_call_id=tool_call.get("id", tool_name)))
        
        state["tool_results"] = tool_results
        state["tool_iterations"] = state.get("tool_iterations", 0) + 1
        self._record_event(state, "tool_call", {"executed": len(tool_results)})
        
        return state

    def _citation_check_node(self, state: AgentState) -> AgentState:
        """Node: Ensure output carries explicit source references."""
        answer = state["answer"]
        if not answer or not state["retrieved_documents"]:
            state["citation_coverage"] = 0.0
            return state

        cited = 0
        for doc in state["retrieved_documents"]:
            if doc.document_id in answer or doc.metadata.title in answer:
                cited += 1

        coverage = cited / max(len(state["retrieved_documents"]), 1)
        state["citation_coverage"] = coverage
        if coverage == 0.0:
            source_line = "Sources: " + ", ".join(
                f"[{doc.document_id}] {doc.metadata.title}"
                for doc in state["retrieved_documents"][:3]
            )
            state["answer"] = f"{answer}\n\n{source_line}"
            state["citation_coverage"] = 1.0

        state["metadata"]["citation_coverage"] = state["citation_coverage"]
        self._record_event(
            state,
            "citation_check",
            {"coverage": state["citation_coverage"]},
        )
        return state

    def _validate_output_node(self, state: AgentState) -> AgentState:
        """Node: Validate generated output against guardrails."""
        with tracer.start_as_current_span("agent.validate_output") as span:
            logger.info("validate_output_started", query_id=state["query_id"])
            try:
                is_valid, error, validation_metadata = content_guardrail.validate_llm_output(
                    state["answer"],
                    state["original_query"],
                    [doc.content for doc in state["retrieved_documents"]],
                    state["sources"],
                )
                claim_support_ratio = validation_metadata.get("claim_support_ratio", 0.0)
                citation_coverage = validation_metadata.get("citation_coverage", state.get("citation_coverage", 0.0))
                state["claim_support_ratio"] = claim_support_ratio
                state["citation_coverage"] = citation_coverage
                state["metadata"]["validation"] = validation_metadata

                base_score = 0.45
                retrieval_bonus = min(state.get("retrieval_quality_score", 0.0) * 0.2, 0.2)
                citation_bonus = citation_coverage * 0.2
                support_bonus = claim_support_ratio * 0.2
                confidence = min(1.0, base_score + retrieval_bonus + citation_bonus + support_bonus)

                if not is_valid:
                    logger.warning("output_validation_failed", query_id=state["query_id"], error=error, validation=validation_metadata)
                    state["metadata"]["output_validation_error"] = error
                    confidence = max(0.3, confidence - 0.15)

                state["confidence_score"] = confidence
                span.set_attribute("validation.claim_support_ratio", claim_support_ratio)
                span.set_attribute("validation.citation_coverage", citation_coverage)
                span.set_attribute("validation.confidence_score", confidence)
                self._record_event(
                    state,
                    "validate_output",
                    {
                        "confidence_score": state["confidence_score"],
                        "citation_coverage": citation_coverage,
                        "claim_support_ratio": claim_support_ratio,
                    },
                )
                logger.info("validate_output_completed", query_id=state["query_id"], confidence_score=state["confidence_score"], validation=validation_metadata)
            except Exception as exc:
                logger.exception("validate_output_error", query_id=state["query_id"], error=str(exc))
                state["confidence_score"] = 0.3
        return state

    def _fallback_or_escalate_node(self, state: AgentState) -> AgentState:
        """Node: Return a safe fallback or escalate to human review."""
        reason = state.get("escalation_reason")
        if state.get("validation_error"):
            state["answer"] = state["validation_error"] or "Invalid query."
            state["confidence_score"] = 0.0
        elif state.get("error") == "Rate limit exceeded. Please try again later.":
            state["answer"] = state["error"]
            state["confidence_score"] = 0.0
        elif not state.get("authorized", True):
            state["answer"] = "This request is not authorized for the supplied role or jurisdiction."
            state["confidence_score"] = 0.0
        elif state.get("route") == RoutingDecision.ESCALATE or reason == "router_requested_human_review":
            state["answer"] = "This request requires human legal review before an answer can be provided."
            state["confidence_score"] = 0.1
        elif state.get("retrieval_quality") == "weak":
            state["answer"] = (
                "I found limited relevant material but not enough evidence to provide a "
                "confident answer. Please refine the query or request human review."
            )
            state["confidence_score"] = 0.2
        elif state.get("retrieval_quality") == "none":
            state["answer"] = "No relevant documents found to answer your query."
            state["confidence_score"] = 0.1
        elif state.get("error", "").startswith("Answer generation failed") and state["retrieved_documents"]:
            state["answer"] = self._build_extract_fallback_answer(state)
            state["confidence_score"] = 0.35
        else:
            state["answer"] = state.get("answer") or "Unable to complete this request safely."
            state["confidence_score"] = 0.1

        state["metadata"]["fallback_reason"] = reason or state.get("retrieval_quality") or state.get("error")
        QUERY_FALLBACK_TOTAL.labels(reason=str(state["metadata"]["fallback_reason"])).inc()
        self._record_event(
            state,
            "fallback_or_escalate",
            {"reason": state["metadata"].get("fallback_reason")},
        )
        logger.warning("fallback_or_escalate", query_id=state["query_id"], reason=state["metadata"].get("fallback_reason"))
        return state

    def _audit_log_node(self, state: AgentState) -> AgentState:
        """Node: Persist workflow decisions into response metadata."""
        self._record_event(
            state,
            "audit_log",
            {
                "route": state["route"].value if state.get("route") else "error",
                "sources": state.get("sources", []),
            },
        )
        state["metadata"]["audit_log"] = state["audit_log"]
        return state

    def _check_input_validation_condition(self, state: AgentState) -> str:
        """Conditional edge: route invalid input to fallback."""
        return "valid" if state.get("is_valid", True) else "invalid"

    def _check_rate_limit_condition(self, state: AgentState) -> str:
        """Conditional edge: check if rate limit was exceeded."""
        return "blocked" if state.get("error") == "Rate limit exceeded. Please try again later." else "allowed"

    def _check_route_condition(self, state: AgentState) -> str:
        """Conditional edge: handle route failures or human escalation."""
        route = state.get("route")
        if not route or state.get("error"):
            return "fallback"
        if query_router.should_escalate(route):
            state["escalation_reason"] = "router_requested_human_review"
            return "fallback"
        return "continue"

    def _check_authorization_condition(self, state: AgentState) -> str:
        """Conditional edge: stop on denied access."""
        return "allowed" if state.get("authorized", True) else "denied"

    def _check_retrieval_condition(self, state: AgentState) -> str:
        """Conditional edge: decide whether evidence is strong enough."""
        quality = state.get("retrieval_quality", "none")
        route = state.get("route")

        # For compliance checks, allow the model to continue to answer generation
        # so it can use tools even when retrieval quality is weak or none.
        if route == RoutingDecision.COMPLIANCE_CHECK and quality in {"weak", "none"}:
            state["metadata"]["retrieval_override"] = "compliance_tool_assist"
            return "strong"

        return quality

    def _check_tool_call_condition(self, state: AgentState) -> str:
        """Conditional edge: check if LLM wants to call tools."""
        error = state.get("error") or ""
        if error.startswith("Answer generation failed"):
            return "fallback"

        # Guard against infinite tool loops when the model keeps emitting
        # the same tool calls repeatedly.
        if state.get("tool_iterations", 0) >= 4:
            state["pending_tool_calls"] = []
            state["metadata"]["tool_loop_limited"] = True
            return "continue"
        
        pending_calls = state.get("pending_tool_calls") or []
        if pending_calls:
            return "tools"
        
        return "continue"

    def _check_generation_condition(self, state: AgentState) -> str:
        """Conditional edge: fall back if generation failed."""
        error = state.get("error") or ""
        if error.startswith("Answer generation failed"):
            return "fallback"
        return "continue"

    async def process_query(self, request: QueryRequest, user_id: str = "default") -> QueryResponse:
        """Process a legal query through the LangGraph RAG pipeline."""
        query_id = str(uuid.uuid4())
        user_role = (request.context or {}).get("user_role", "anonymous")
        initial_state: AgentState = {
            "query_id": query_id,
            "original_query": request.query,
            "query": request.query,
            "rewritten_query": request.query,
            "user_id": user_id,
            "user_role": user_role,
            "request_jurisdiction": request.jurisdiction,
            "is_valid": True,
            "authorized": True,
            "validation_error": None,
            "route": None,
            "route_confidence": 0.0,
            "retrieval_quality": "none",
            "retrieval_quality_score": 0.0,
            "retrieved_documents": [],
            "sources": [],
            "answer": "",
            "confidence_score": 0.0,
            "citation_coverage": 0.0,
            "claim_support_ratio": 0.0,
            "metadata": {
                "query_type": request.query_type.value if request.query_type else "legal_search",
                "max_results": request.max_results,
                "search_filters": self._build_search_filters(request),
            },
            "memory_summary": (request.context or {}).get("memory_summary", ""),
            "recent_messages": (request.context or {}).get("recent_messages", []),
            "error": None,
            "escalation_reason": None,
            "audit_log": [],
            "messages": [],
            "pending_tool_calls": [],
            "tool_results": [],
            "tool_iterations": 0,
        }

        try:
            with tracer.start_as_current_span("agent.process_query") as span:
                span.set_attribute("query.id", query_id)
                span.set_attribute("query.user_id", user_id)
                span.set_attribute("query.max_results", request.max_results)
                logger.info("process_query_started", query_id=query_id, user_id=user_id, query=request.query, query_type=initial_state["metadata"]["query_type"])
                final_state = await self.graph.ainvoke(initial_state)
                route_value = final_state["route"].value if final_state.get("route") else "error"
                outcome = "fallback" if final_state["metadata"].get("fallback_reason") else "success"
                QUERY_REQUESTS_TOTAL.labels(route=route_value, outcome=outcome).inc()
                QUERY_RETRIEVED_DOCUMENTS.observe(len(final_state["retrieved_documents"]))
                QUERY_CONFIDENCE_SCORE.observe(final_state["confidence_score"])
                logger.info("process_query_completed", query_id=query_id, route=route_value, confidence_score=final_state["confidence_score"], retrieved_documents=len(final_state["retrieved_documents"]), fallback_reason=final_state["metadata"].get("fallback_reason"))
            return QueryResponse(
                query_id=query_id,
                query=request.query,
                route=route_value,
                retrieved_documents=[
                    {
                        "chunk_id": doc.chunk_id,
                        "document_id": doc.document_id,
                        "content": doc.content,
                        "relevance_score": doc.relevance_score,
                    }
                    for doc in final_state["retrieved_documents"]
                ],
                answer=final_state["answer"],
                confidence_score=final_state["confidence_score"],
                sources=final_state["sources"],
                metadata=final_state["metadata"],
            )
        except Exception as exc:
            QUERY_REQUESTS_TOTAL.labels(route="error", outcome="error").inc()
            logger.exception("process_query_fatal_error", query_id=query_id, error=str(exc))
            return QueryResponse(
                query_id=query_id,
                query=request.query,
                route="error",
                retrieved_documents=[],
                answer=f"Error processing query: {exc}",
                confidence_score=0.0,
                sources=[],
                metadata={"error": str(exc)},
            )


rag_agent = LegalRAGAgent()
