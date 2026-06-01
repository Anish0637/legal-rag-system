"""Streamlit chat UI for the Legal RAG System."""

import uuid
import requests
import streamlit as st

API_BASE = "http://localhost:8000"

st.set_page_config(page_title="Legal RAG Assistant", page_icon="⚖️", layout="wide")

# ── Session state ──────────────────────────────────────────────────────────────
if "user_id" not in st.session_state:
    st.session_state.user_id = f"ui-user-{uuid.uuid4().hex[:8]}"
if "conversation_id" not in st.session_state:
    st.session_state.conversation_id = f"ui-conv-{uuid.uuid4().hex[:8]}"
if "messages" not in st.session_state:
    st.session_state.messages = []  # [{role, content, meta}]

# ── Sidebar ────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.title("⚖️ Legal RAG")
    st.caption("Ask questions about your legal documents in plain English.")

    st.divider()

    st.subheader("Session")
    st.text_input("User ID", value=st.session_state.user_id, key="user_id_input",
                  on_change=lambda: st.session_state.update(user_id=st.session_state.user_id_input))
    if st.button("New Conversation"):
        st.session_state.conversation_id = f"ui-conv-{uuid.uuid4().hex[:8]}"
        st.session_state.messages = []
        st.rerun()
    st.caption(f"Conv: `{st.session_state.conversation_id[:20]}…`")

    st.divider()

    st.subheader("Search options")
    max_results = st.slider("Max results", 1, 10, 5)
    jurisdiction = st.selectbox(
        "Jurisdiction (optional)",
        ["— auto-detect —", "US-CA", "US-NY", "EU", "UK", "IN"],
    )
    show_meta = st.toggle("Show filter diagnostics", value=False)

    st.divider()
    st.caption("Numeric/date filters are inferred automatically from your query, e.g.:\n"
               "- *penalties over 200k*\n"
               "- *risk score above 0.8*\n"
               "- *SLA within 48 hours*\n"
               "- *after 2025*")

# ── Main area ──────────────────────────────────────────────────────────────────
st.title("Legal Document Assistant")

# Render chat history
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if show_meta and msg["role"] == "assistant" and msg.get("meta"):
            meta = msg["meta"]
            with st.expander("Filter diagnostics & metadata"):
                diag = meta.get("search_filter_diagnostics", {})
                col1, col2, col3 = st.columns(3)
                col1.metric("Route", meta.get("query_route", "—"))
                col2.metric("Docs retrieved", meta.get("retrieved_count", 0))
                col3.metric("Quality", meta.get("retrieval_quality", "—"))
                if diag.get("inferred_filters"):
                    st.json({"inferred_filters": diag["inferred_filters"]})
                if diag.get("effective_filters"):
                    st.json({"effective_filters": diag["effective_filters"]})

# Chat input
if prompt := st.chat_input("Ask about your legal documents…"):
    # Add user message
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # Build request payload
    payload = {
        "query": prompt,
        "max_results": max_results,
    }
    if jurisdiction != "— auto-detect —":
        payload["jurisdiction"] = jurisdiction

    headers = {
        "Content-Type": "application/json",
        "X-User-ID": st.session_state.user_id,
        "X-Conversation-ID": st.session_state.conversation_id,
    }

    # Call API
    with st.chat_message("assistant"):
        with st.spinner("Searching documents…"):
            try:
                resp = requests.post(
                    f"{API_BASE}/api/v1/query",
                    json=payload,
                    headers=headers,
                    timeout=60,
                )
                resp.raise_for_status()
                data = resp.json()

                answer = data.get("answer") or "_No answer generated._"
                st.markdown(answer)

                # Source chips
                docs = data.get("retrieved_documents", [])
                if docs:
                    st.caption("Sources: " + " · ".join(
                        f"`{d['document_id']}` ({d['relevance_score']:.3f})"
                        for d in docs
                    ))

                meta = data.get("metadata", {})
                meta["retrieved_count"] = len(docs)

                if show_meta:
                    diag = meta.get("search_filter_diagnostics", {})
                    with st.expander("Filter diagnostics & metadata"):
                        col1, col2, col3 = st.columns(3)
                        col1.metric("Route", meta.get("query_route", "—"))
                        col2.metric("Docs retrieved", len(docs))
                        col3.metric("Quality", meta.get("retrieval_quality", "—"))
                        if diag.get("inferred_filters"):
                            st.json({"inferred_filters": diag["inferred_filters"]})
                        if diag.get("effective_filters"):
                            st.json({"effective_filters": diag["effective_filters"]})

                st.session_state.messages.append({
                    "role": "assistant",
                    "content": answer,
                    "meta": meta,
                })

            except requests.exceptions.ConnectionError:
                err = "Cannot reach the API at `http://localhost:8000`. Is the Docker stack running?"
                st.error(err)
                st.session_state.messages.append({"role": "assistant", "content": err})
            except Exception as e:
                err = f"Error: {e}"
                st.error(err)
                st.session_state.messages.append({"role": "assistant", "content": err})
