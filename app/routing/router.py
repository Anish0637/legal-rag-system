"""Query routing and classification."""
import logging
from enum import Enum
from typing import Optional, Tuple

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage

from app.config.settings import settings

logger = logging.getLogger(__name__)


class RoutingDecision(str, Enum):
    """Query routing decisions."""

    RETRIEVE_AND_GENERATE = "retrieve_and_generate"
    DIRECT_ANSWER = "direct_answer"
    COMPLIANCE_CHECK = "compliance_check"
    COMPARISON = "comparison"
    SUMMARIZATION = "summarization"
    RISK_ASSESSMENT = "risk_assessment"
    ESCALATE = "escalate"


class QueryRouter:
    """Routes queries to appropriate handlers."""

    def __init__(self):
        """Initialize router."""
        self.llm = ChatOpenAI(
            model_name=settings.OPENAI_MODEL,
            temperature=0.3,  # Lower temperature for routing decisions
            openai_api_key=settings.OPENAI_API_KEY,
        )

        self.routing_rules = {
            "compare": RoutingDecision.COMPARISON,
            "summarize": RoutingDecision.SUMMARIZATION,
            "risk": RoutingDecision.RISK_ASSESSMENT,
            "compliance": RoutingDecision.COMPLIANCE_CHECK,
            "legal interpretation": RoutingDecision.ESCALATE,
            "advice": RoutingDecision.ESCALATE,
        }

    def route_query(self, query: str) -> Tuple[RoutingDecision, float]:
        """Determine routing for query."""
        # Check for simple pattern matching first
        query_lower = query.lower()

        for keyword, route in self.routing_rules.items():
            if keyword in query_lower:
                confidence = self._calculate_keyword_confidence(query, keyword)
                return route, confidence

        # Use LLM for complex routing
        return self._route_with_llm(query)

    def _route_with_llm(self, query: str) -> Tuple[RoutingDecision, float]:
        """Use LLM to route query."""
        routing_prompt = f"""Classify this legal query into one category:

Query: {query}

Categories:
1. RETRIEVE_AND_GENERATE - Straightforward factual queries about documents
2. COMPLIANCE_CHECK - Questions about regulatory compliance
3. SUMMARIZATION - Requests to summarize documents or clauses
4. COMPARISON - Comparing multiple documents or clauses
5. RISK_ASSESSMENT - Assessing legal risks or implications
6. ESCALATE - Complex queries requiring human judgment

Respond with ONLY the category name and a confidence score (0.0-1.0) on the next line.
Format: CATEGORY_NAME
confidence: 0.95"""

        try:
            message = HumanMessage(content=routing_prompt)
            response = self.llm.invoke([message])

            response_text = response.content.strip().upper()
            lines = response_text.split("\n")

            decision_text = lines[0]
            confidence = 0.7

            # Parse confidence if present
            if len(lines) > 1 and "confidence" in lines[1].lower():
                try:
                    confidence = float(lines[1].split(":")[-1].strip())
                except (ValueError, IndexError):
                    pass

            # Map to routing decision
            for route in RoutingDecision:
                if route.value.upper() in decision_text:
                    return route, confidence

            return RoutingDecision.RETRIEVE_AND_GENERATE, confidence

        except Exception as e:
            logger.error(f"Error in LLM routing: {e}")
            return RoutingDecision.RETRIEVE_AND_GENERATE, 0.5

    def _calculate_keyword_confidence(self, query: str, keyword: str) -> float:
        """Calculate confidence based on keyword match."""
        query_lower = query.lower()

        # Count keyword occurrences
        count = query_lower.count(keyword)
        base_confidence = min(count * 0.3, 0.9)

        # Higher confidence if keyword at start or end
        if query_lower.startswith(keyword) or query_lower.endswith(keyword):
            base_confidence += 0.1

        return min(base_confidence, 1.0)

    def should_retrieve_documents(self, route: RoutingDecision) -> bool:
        """Check if route requires document retrieval."""
        retrieval_routes = {
            RoutingDecision.RETRIEVE_AND_GENERATE,
            RoutingDecision.COMPLIANCE_CHECK,
            RoutingDecision.COMPARISON,
            RoutingDecision.SUMMARIZATION,
            RoutingDecision.RISK_ASSESSMENT,
        }
        return route in retrieval_routes

    def should_escalate(self, route: RoutingDecision) -> bool:
        """Check if query should be escalated to human."""
        return route == RoutingDecision.ESCALATE


# Global router instance
query_router = QueryRouter()
