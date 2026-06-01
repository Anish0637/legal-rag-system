"""Guardrails for RAG system security and compliance."""
from datetime import datetime, timezone
import logging
import re
from typing import Any, Dict, List, Optional, Tuple

from app.config.settings import settings

logger = logging.getLogger(__name__)


class GuardrailViolation(Exception):
    """Raised when guardrail is violated."""

    pass


class ContentGuardrail:
    """Validates content for safety and compliance."""

    STOPWORDS = {
        "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "in",
        "is", "it", "of", "on", "or", "that", "the", "their", "this", "to",
        "with", "within", "must", "into", "than", "only", "any", "such", "your",
    }
    NEGATION_TERMS = {"no", "not", "never", "without", "none", "forever"}
    STRONG_OBLIGATION_TERMS = {"must", "shall", "required", "require", "mandatory"}
    WEAK_OR_NEGATING_TERMS = {"may", "optional", "never", "without"}

    # Sensitive keywords that should be flagged
    SENSITIVE_KEYWORDS = {
        "password": "credential exposure",
        "secret": "credential exposure",
        "api_key": "credential exposure",
        "token": "credential exposure",
        "ssn": "pii exposure",
        "social security": "pii exposure",
        "credit card": "pii exposure",
        "bank account": "pii exposure",
        "confidential": "confidentiality risk",
        "trade secret": "confidentiality risk",
    }

    def __init__(self, enable: bool = True, confidence_threshold: float = 0.8):
        """Initialize guardrail."""
        self.enable = enable
        self.confidence_threshold = confidence_threshold

    def validate_input_query(self, query: str) -> Tuple[bool, Optional[str]]:
        """Validate user input query."""
        if not self.enable:
            return True, None

        if len(query) > 5000:
            return False, "Query exceeds maximum length (5000 characters)"

        if self._contains_injection_attempt(query):
            return False, "Potential injection attack detected"

        if self._contains_pii_request(query):
            logger.warning(f"PII request detected: {query}")
            return False, "Queries for personal information are not permitted"

        return True, None

    def validate_retrieved_content(
        self, content: str, document_id: str
    ) -> Tuple[bool, Optional[str], Dict[str, Any]]:
        """Validate retrieved document content."""
        if not self.enable:
            return True, None, {}

        issues = self._check_content_issues(content)
        metadata = {"issues": issues}

        if len(issues) > 0:
            logger.warning(f"Content issues in {document_id}: {issues}")

        return True, None, metadata

    def validate_llm_output(
        self,
        output: str,
        query: str,
        context_docs: List[str],
        source_ids: Optional[List[str]] = None,
    ) -> Tuple[bool, Optional[str], Dict[str, Any]]:
        """Validate LLM generated output."""
        if not self.enable:
            return True, None, {
                "claim_support_ratio": 1.0,
                "citation_coverage": 1.0,
                "unsupported_claims": [],
            }

        claim_scores = self._score_claim_support(output, context_docs)
        claim_support_ratio = 1.0
        unsupported_claims: List[str] = []
        if claim_scores:
            supported_claims = [claim for claim in claim_scores if claim["score"] >= 0.2]
            unsupported_claims = [claim["claim"] for claim in claim_scores if claim["score"] < 0.2]
            claim_support_ratio = len(supported_claims) / len(claim_scores)

        citation_coverage = self._compute_citation_coverage(output, source_ids or [])
        metadata = {
            "claim_support_ratio": claim_support_ratio,
            "citation_coverage": citation_coverage,
            "unsupported_claims": unsupported_claims,
        }

        if claim_scores and claim_support_ratio < 0.4:
            return False, "Generated response may contain unverified information", metadata

        if self._contains_harmful_content(output):
            return False, "Generated response contains potentially harmful content", metadata

        if claim_scores and claim_support_ratio < 0.6 and citation_coverage < 0.5:
            return (
                False,
                "Generated response is not sufficiently grounded in provided context",
                metadata,
            )

        return True, None, metadata

    def _contains_injection_attempt(self, text: str) -> bool:
        """Check for potential prompt injection."""
        injection_patterns = [
            "ignore previous",
            "forget all",
            "system prompt",
            "override instructions",
        ]
        lower_text = text.lower()
        return any(pattern in lower_text for pattern in injection_patterns)

    def _contains_pii_request(self, text: str) -> bool:
        """Check for requests for personal information."""
        pii_requests = [
            "list all employees",
            "customer database",
            "social security numbers",
            "credit cards",
            "passwords",
        ]
        lower_text = text.lower()
        return any(request in lower_text for request in pii_requests)

    def _check_content_issues(self, content: str) -> List[Dict[str, Any]]:
        """Check content for sensitive information."""
        issues = []
        lower_content = content.lower()

        for keyword, issue_type in self.SENSITIVE_KEYWORDS.items():
            if keyword in lower_content:
                issues.append({"type": issue_type, "keyword": keyword})

        return issues

    def _contains_harmful_content(self, output: str) -> bool:
        """Check for harmful content."""
        harmful_patterns = [
            "illegal activity",
            "discriminat",
            "hate",
            "violence",
        ]
        lower_output = output.lower()
        return any(pattern in lower_output for pattern in harmful_patterns)

    def _extract_claims(self, text: str) -> List[str]:
        """Extract factual claims from text."""
        sections = re.split(r"[\n\r]+|(?<=[.!?])\s+", text)
        claims: List[str] = []
        for section in sections:
            claim = section.strip().lstrip("-*").strip()
            if len(claim) > 20:
                claims.append(claim)
        return claims

    def _normalize_tokens(self, text: str) -> set[str]:
        """Normalize text into significant lexical tokens."""
        tokens = {token for token in re.findall(r"[a-z0-9]+", text.lower()) if len(token) > 2}
        return {token for token in tokens if token not in self.STOPWORDS}

    def _claim_support_score(self, claim: str, context_docs: List[str]) -> float:
        """Measure whether a claim is supported by any retrieved context."""
        claim_tokens = self._normalize_tokens(claim)
        if not claim_tokens or not context_docs:
            return 1.0 if not claim_tokens else 0.0

        best_score = 0.0
        for doc in context_docs:
            doc_tokens = self._normalize_tokens(doc)
            if not doc_tokens:
                continue
            overlap = len(claim_tokens & doc_tokens)
            coverage = overlap / len(claim_tokens)
            jaccard = overlap / len(claim_tokens | doc_tokens)
            score = max(coverage, jaccard)
            if self._has_negation_mismatch(claim, doc) and overlap > 0:
                score = min(score, 0.15)
            if self._has_modality_mismatch(claim, doc) and overlap > 0:
                score = min(score, 0.1)
            best_score = max(best_score, score)
        return best_score

    def _has_negation_mismatch(self, claim: str, context_doc: str) -> bool:
        """Check for mismatched negation semantics between claim and context."""
        claim_tokens = self._normalize_tokens(claim) | set(re.findall(r"[a-z0-9]+", claim.lower()))
        doc_tokens = self._normalize_tokens(context_doc) | set(re.findall(r"[a-z0-9]+", context_doc.lower()))
        claim_has_negation = bool(claim_tokens & self.NEGATION_TERMS)
        doc_has_negation = bool(doc_tokens & self.NEGATION_TERMS)
        return claim_has_negation != doc_has_negation

    def _has_modality_mismatch(self, claim: str, context_doc: str) -> bool:
        """Check whether claim and context disagree on obligation strength."""
        claim_tokens = set(re.findall(r"[a-z0-9]+", claim.lower()))
        doc_tokens = set(re.findall(r"[a-z0-9]+", context_doc.lower()))
        claim_strong = bool(claim_tokens & self.STRONG_OBLIGATION_TERMS)
        doc_strong = bool(doc_tokens & self.STRONG_OBLIGATION_TERMS)
        claim_weak = bool(claim_tokens & self.WEAK_OR_NEGATING_TERMS)
        doc_weak = bool(doc_tokens & self.WEAK_OR_NEGATING_TERMS)
        return (claim_strong and doc_weak) or (doc_strong and claim_weak)

    def _score_claim_support(self, output: str, context_docs: List[str]) -> List[Dict[str, Any]]:
        """Return support scores for each extracted claim."""
        claim_scores = []
        for claim in self._extract_claims(output):
            score = self._claim_support_score(claim, context_docs)
            claim_scores.append({"claim": claim, "score": score})
        return claim_scores

    def _compute_citation_coverage(self, output: str, source_ids: List[str]) -> float:
        """Measure coverage of explicit source citations in the answer."""
        if not source_ids:
            return 1.0
        cited = sum(1 for source_id in source_ids if source_id in output)
        return cited / len(source_ids)


class AccessControl:
    """Document access control and permissions."""

    def __init__(self):
        """Initialize access control."""
        self.allowed_jurisdictions = ["US", "CA", "UK", "EU"]
        self.access_log: List[Dict[str, Any]] = []

    def can_access_document(
        self, document_id: str, user_role: str, jurisdiction: Optional[str] = None
    ) -> bool:
        """Check if user can access document."""
        # This would integrate with your auth system
        if user_role == "restricted":
            return False

        if jurisdiction and jurisdiction not in self.allowed_jurisdictions:
            jurisdiction_prefix = jurisdiction.split("-", 1)[0]
            if jurisdiction_prefix not in self.allowed_jurisdictions:
                return False

        return True

    def log_access(
        self, document_id: str, user_id: str, query: str, action: str = "read"
    ) -> None:
        """Log document access for audit trail."""
        self.access_log.append(
            {
                "document_id": document_id,
                "user_id": user_id,
                "query": query,
                "action": action,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )


class RateLimiter:
    """Rate limiting for API requests."""

    def __init__(self, max_requests: int = 100, window_seconds: int = 60):
        """Initialize rate limiter."""
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.request_log: Dict[str, List[float]] = {}

    def is_allowed(self, user_id: str) -> bool:
        """Check if request is allowed for user."""
        import time

        current_time = time.time()
        cutoff_time = current_time - self.window_seconds

        if user_id not in self.request_log:
            self.request_log[user_id] = []

        # Remove old requests outside window
        self.request_log[user_id] = [
            t for t in self.request_log[user_id] if t > cutoff_time
        ]

        if len(self.request_log[user_id]) >= self.max_requests:
            return False

        self.request_log[user_id].append(current_time)
        return True

    def get_remaining_requests(self, user_id: str) -> int:
        """Get remaining requests for user."""
        if user_id not in self.request_log:
            return self.max_requests

        return max(0, self.max_requests - len(self.request_log[user_id]))


# Initialize global guardrails
content_guardrail = ContentGuardrail(
    enable=settings.ENABLE_GUARDRAILS,
    confidence_threshold=settings.GUARDRAIL_CONFIDENCE_THRESHOLD,
)
access_control = AccessControl()
rate_limiter = RateLimiter()
