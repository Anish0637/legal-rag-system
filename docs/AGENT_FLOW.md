# Legal RAG Agent — LangGraph Workflow

## Flow Diagram

![Legal RAG Agent Flow](agent_flow.png)

<details>
<summary>Mermaid source</summary>

```mermaid
flowchart LR
    subgraph S1[Request Intake]
        direction LR
        START(["▶ START"]) --> VI["🛡️ validate_input"]
        VI -->|valid| RL["⏱️ rate_limit_check"]
        RL -->|allowed| RQ["🔀 route_query\nclassify intent & route"]
        RQ -->|continue| AU["🔑 authorize_request"]
        AU -->|allowed| RW["✏️ rewrite_or_expand_query\nNL filter inference + query rewrite"]
    end

    subgraph S2[Retrieval]
        direction LR
        RW --> RD["🔍 retrieve_documents\nhybrid search · Pinecone sparse+dense"]
        RD --> RR["📊 rerank_documents\nscore fusion & rerank"]
        RR --> AQ["📈 assess_retrieval_quality\nstrong / weak / none"]
    end

    subgraph S3[Reasoning and Tools]
        direction LR
        AQ -->|strong| GA["🤖 generate_answer\nOpenAI GPT-4o-mini + context"]
        AQ -. compliance_check override .-> GA
        GA -->|tools| TC["🧰 tool_call\nexecute requested tools"]
        TC -->|tool results| GA
        GA -->|continue| CC["📎 citation_check"]
        CC --> VO["✅ validate_output\nguardrails · hallucination check"]
    end

    subgraph S4[Fallback and Audit]
        direction LR
        FB["⚠️ fallback_or_escalate\nerror / escalate to human"] --> PA["📝 persist_audit_log\nRedis + Postgres"]
        VO --> PA
        PA --> END_(["⏹ END"])
    end

    VI -- invalid --> FB
    RL -- blocked --> FB
    RQ -- fallback --> FB
    AU -- denied --> FB
    AQ -- weak --> FB
    AQ -- none --> FB
    GA -- fallback --> FB

    style START fill:#22c55e,color:#fff,stroke:none
    style END_ fill:#64748b,color:#fff,stroke:none
    style FB fill:#ef4444,color:#fff,stroke:none
    style GA fill:#6366f1,color:#fff,stroke:none
    style TC fill:#14b8a6,color:#fff,stroke:none
    style RD fill:#0ea5e9,color:#fff,stroke:none
    style PA fill:#f59e0b,color:#fff,stroke:none
```

</details>

## Node Reference

| Node | Colour | What it does |
|---|---|---|
| `validate_input` | — | Guardrails — injection attack detection, PII checks, length validation |
| `rate_limit_check` | — | Per-user request throttling; blocks if limit exceeded |
| `route_query` | — | Classifies query intent: RAG / compliance / summarization / risk / escalate |
| `authorize_request` | — | Permission check for the requesting user and jurisdiction |
| `rewrite_or_expand_query` | — | NL filter inference (penalty, risk, SLA, date, jurisdiction) + query rewriting |
| `retrieve_documents` | 🔵 blue | Pinecone native hybrid search (sparse + dense, dotproduct metric) |
| `rerank_documents` | — | Score fusion (lexical + semantic weights) and result reranking |
| `assess_retrieval_quality` | — | Gates generation; compliance queries can override `weak` / `none` to continue into tool-assisted generation |
| `generate_answer` | 🟣 indigo | GPT-4o-mini with retrieved context chunks as prompt |
| `tool_call` | 🟢 teal | Executes LLM-requested tools, appends tool results, then loops back into answer generation |
| `citation_check` | — | Validates that answer is grounded in retrieved source documents |
| `validate_output` | — | Hallucination detection, harmful content filter, confidence threshold |
| `fallback_or_escalate` | 🔴 red | Unified error/rejection handler; escalates to human review if needed |
| `persist_audit_log` | 🟡 amber | Every path ends here — writes conversation + query to Redis + Postgres |

## Decision Edges

| From | Condition | To |
|---|---|---|
| `validate_input` | `invalid` | `fallback_or_escalate` |
| `validate_input` | `valid` | `rate_limit_check` |
| `rate_limit_check` | `blocked` | `fallback_or_escalate` |
| `rate_limit_check` | `allowed` | `route_query` |
| `route_query` | `fallback` | `fallback_or_escalate` |
| `route_query` | `continue` | `authorize_request` |
| `authorize_request` | `denied` | `fallback_or_escalate` |
| `authorize_request` | `allowed` | `rewrite_or_expand_query` |
| `assess_retrieval_quality` | `strong` | `generate_answer` |
| `assess_retrieval_quality` | compliance-check override | `generate_answer` |
| `assess_retrieval_quality` | `weak` | `fallback_or_escalate` |
| `assess_retrieval_quality` | `none` | `fallback_or_escalate` |
| `generate_answer` | `tools` | `tool_call` |
| `generate_answer` | `fallback` | `fallback_or_escalate` |
| `generate_answer` | `continue` | `citation_check` |
| `tool_call` | after tool execution | `generate_answer` |

## Key Design Principles

- **Every path ends at `persist_audit_log`** — no query exits without being recorded.
- **Fail-fast guardrails** — invalid/blocked requests are rejected before any LLM or vector-store call is made.
- **Quality gate before generation** — retrieval quality is assessed before calling the LLM, with a compliance-specific override so tool-assisted answers can still proceed on sparse evidence.
- **Tool loop is explicit** — the LLM can request tools, receive results, and regenerate a grounded answer before citation and output validation.
- **NL filter inference is transparent** — `search_filter_diagnostics` in the API response always shows inferred vs effective filters.

## Source

Implemented in [app/agents/rag_agent.py](../app/agents/rag_agent.py).
