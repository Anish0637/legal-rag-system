"""Legal document tools for agent function calling."""

from typing import Any
from pydantic import BaseModel, Field


# ── Tool Schemas ───────────────────────────────────────────────────────────────

class LookupContractInput(BaseModel):
    """Lookup a specific contract by ID or title."""
    query: str = Field(..., description="Contract ID, title, or keyword to search for")
    jurisdiction: str | None = Field(None, description="Optional jurisdiction filter (e.g., 'US-CA', 'UK', 'EU')")


class CheckComplianceInput(BaseModel):
    """Check if a clause or contract is compliant with a standard."""
    clause_text: str = Field(..., description="The clause or contract text to check")
    standard: str = Field(..., description="Compliance standard to check against (e.g., 'GDPR', 'HIPAA', 'SOC2')")


class CalculatePenaltyInput(BaseModel):
    """Calculate penalty amounts based on contract terms."""
    contract_id: str = Field(..., description="The contract ID to analyze")
    violation_type: str = Field(..., description="Type of violation (e.g., 'late_payment', 'breach', 'termination')")
    days_overdue: int | None = Field(None, description="Number of days overdue (if applicable)")


class GetContractHistoryInput(BaseModel):
    """Get the version history of a contract."""
    contract_id: str = Field(..., description="The contract ID to get history for")


class CrossReferenceClausesInput(BaseModel):
    """Find similar clauses across multiple contracts."""
    clause_text: str = Field(..., description="The clause text to cross-reference")
    clause_type: str = Field(..., description="Type of clause (e.g., 'payment', 'liability', 'termination', 'indemnity')")


class ValidateSignatureInput(BaseModel):
    """Check if a document is properly signed and by whom."""
    document_id: str = Field(..., description="The document ID to validate")


class GetLegalPrecedentsInput(BaseModel):
    """Lookup related case law or legal precedents."""
    query: str = Field(..., description="Search query for precedents")
    jurisdiction: str = Field(..., description="Jurisdiction to search (e.g., 'US', 'US-CA', 'UK', 'EU')")


# ── Tool Implementations ───────────────────────────────────────────────────────

async def lookup_contract(query: str, jurisdiction: str | None = None) -> dict[str, Any]:
    """
    Lookup a specific contract by ID or title.
    In production, this would query Pinecone or a document database.
    """
    # Placeholder implementation
    return {
        "status": "success",
        "result": f"Found contracts matching '{query}'" + (f" in {jurisdiction}" if jurisdiction else ""),
        "count": 2,
        "contracts": [
            {"id": "INFRA-UK-2026", "title": "Strategic Infrastructure Contract UK 2026"},
            {"id": "ENTERPRISE-DPA-2025", "title": "Enterprise Data Processing Agreement 2025"},
        ],
    }


async def check_compliance(clause_text: str, standard: str) -> dict[str, Any]:
    """
    Check if a clause is compliant with a standard.
    In production, this would use an LLM or compliance database.
    """
    # Placeholder implementation
    return {
        "status": "success",
        "standard": standard,
        "compliant": True,
        "issues": [],
        "explanation": f"Clause is compliant with {standard} requirements.",
    }


async def calculate_penalty(contract_id: str, violation_type: str, days_overdue: int | None = None) -> dict[str, Any]:
    """
    Calculate penalty amounts based on contract terms.
    In production, this would parse contract terms and compute penalties.
    """
    # Placeholder implementation
    penalties = {
        "late_payment": 1000000 if contract_id == "INFRA-UK-2026" else 250000,
        "breach": 500000,
        "termination": 200000,
    }
    amount = penalties.get(violation_type, 0)
    if days_overdue:
        amount = int(amount * (1 + (days_overdue / 365) * 0.15))  # 15% annual interest
    
    return {
        "status": "success",
        "contract_id": contract_id,
        "violation_type": violation_type,
        "base_penalty": penalties.get(violation_type, 0),
        "calculated_penalty": amount,
        "days_overdue": days_overdue,
    }


async def get_contract_history(contract_id: str) -> dict[str, Any]:
    """
    Get the version history of a contract.
    """
    # Placeholder implementation
    return {
        "status": "success",
        "contract_id": contract_id,
        "versions": [
            {"version": "3.0", "date": "2026-09-01", "changes": "Updated SLA to 24 hours"},
            {"version": "2.5", "date": "2026-06-15", "changes": "Added indemnity clause"},
            {"version": "2.0", "date": "2026-01-01", "changes": "Initial version"},
        ],
    }


async def cross_reference_clauses(clause_text: str, clause_type: str) -> dict[str, Any]:
    """
    Find similar clauses across multiple contracts.
    """
    # Placeholder implementation
    return {
        "status": "success",
        "clause_type": clause_type,
        "matches_found": 3,
        "similar_clauses": [
            {"contract_id": "INFRA-UK-2026", "similarity": 0.95},
            {"contract_id": "ENTERPRISE-DPA-2025", "similarity": 0.82},
            {"contract_id": "MICRO-SVC-2024", "similarity": 0.71},
        ],
    }


async def validate_signature(document_id: str) -> dict[str, Any]:
    """
    Check if a document is properly signed.
    """
    # Placeholder implementation
    return {
        "status": "success",
        "document_id": document_id,
        "is_signed": True,
        "signers": ["John Doe", "Jane Smith"],
        "signature_date": "2026-09-01",
        "valid": True,
    }


async def get_legal_precedents(query: str, jurisdiction: str) -> dict[str, Any]:
    """
    Lookup related case law or legal precedents.
    """
    # Placeholder implementation
    return {
        "status": "success",
        "query": query,
        "jurisdiction": jurisdiction,
        "precedents_found": 5,
        "cases": [
            {"case": "Smith v. Corp (2024)", "year": 2024, "relevance": 0.92},
            {"case": "Doe Industries v. State (2023)", "year": 2023, "relevance": 0.87},
        ],
    }


# ── Tool Mapping ───────────────────────────────────────────────────────────────

LEGAL_TOOLS = {
    "lookup_contract": {
        "callable": lookup_contract,
        "input_schema": LookupContractInput,
        "description": "Lookup a specific contract by ID, title, or keyword. Useful when you need to find documents.",
    },
    "check_compliance": {
        "callable": check_compliance,
        "input_schema": CheckComplianceInput,
        "description": "Check if a clause or contract meets compliance requirements (GDPR, HIPAA, SOC2, etc.).",
    },
    "calculate_penalty": {
        "callable": calculate_penalty,
        "input_schema": CalculatePenaltyInput,
        "description": "Calculate penalty amounts for contract violations based on contract terms.",
    },
    "get_contract_history": {
        "callable": get_contract_history,
        "input_schema": GetContractHistoryInput,
        "description": "Get the version history and changes for a specific contract.",
    },
    "cross_reference_clauses": {
        "callable": cross_reference_clauses,
        "input_schema": CrossReferenceClausesInput,
        "description": "Find similar clauses across multiple contracts in the system.",
    },
    "validate_signature": {
        "callable": validate_signature,
        "input_schema": ValidateSignatureInput,
        "description": "Check if a document is properly signed and retrieve signer information.",
    },
    "get_legal_precedents": {
        "callable": get_legal_precedents,
        "input_schema": GetLegalPrecedentsInput,
        "description": "Lookup related case law and legal precedents for a query in a specific jurisdiction.",
    },
}


def get_tool_schemas() -> list[dict[str, Any]]:
    """
    Return tool schemas formatted for OpenAI function calling.
    """
    tools = []
    for tool_name, tool_info in LEGAL_TOOLS.items():
        schema = tool_info["input_schema"].model_json_schema()
        tools.append({
            "type": "function",
            "function": {
                "name": tool_name,
                "description": tool_info["description"],
                "parameters": schema,
            },
        })
    return tools
