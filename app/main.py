"""FastAPI application."""
from contextlib import asynccontextmanager
from typing import Any, Dict

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.openapi.utils import get_openapi

from app.config.settings import settings, get_logger
from app.guardrails.guardrails import rate_limiter
from app.memory import memory_store
from app.observability import instrument_app, metrics_response
from app.schemas.document import Document, DocumentMetadata
from app.schemas.query import QueryRequest, QueryResponse, HealthCheckResponse
from app.storage.document_storage import document_storage
from app.utils.helpers import chunk_document, validate_document

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifecycle management."""
    logger.info("application_startup", app_name=settings.APP_NAME, version=settings.APP_VERSION)
    if settings.ENABLE_MEMORY:
        memory_store.initialize_schema()
    # Startup
    yield
    # Shutdown
    logger.info("application_shutdown", app_name=settings.APP_NAME)


# Create FastAPI app
app = FastAPI(
    title=settings.APP_NAME,
    description="Production-grade RAG system with LangGraph agent for legal documents",
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
instrument_app(app)


def get_user_id(x_user_id: str = Header(default="anonymous")) -> str:
    """Extract user ID from headers."""
    return x_user_id


def get_conversation_id(x_conversation_id: str | None = Header(default=None)) -> str | None:
    """Extract conversation ID from headers if present."""
    return x_conversation_id


@app.get(settings.METRICS_PATH, include_in_schema=False)
async def metrics() -> JSONResponse:
    """Expose Prometheus metrics."""
    return metrics_response()


@app.get("/health", response_model=HealthCheckResponse, tags=["Health"])
async def health_check() -> HealthCheckResponse:
    """Check service health."""
    memory_status = "disabled"
    if settings.ENABLE_MEMORY:
        memory_status = "healthy" if memory_store.is_healthy() else "degraded"

    return HealthCheckResponse(
        status="healthy",
        version=settings.APP_VERSION,
        components={
            "vector_store": "healthy",
            "llm": "healthy",
            "storage": "healthy",
            "memory": memory_status,
        },
    )


@app.post("/api/v1/query", response_model=QueryResponse, tags=["Query"])
async def query(
    request: QueryRequest,
    user_id: str = Depends(get_user_id),
    header_conversation_id: str | None = Depends(get_conversation_id),
) -> QueryResponse:
    """
    Process a legal query through the RAG pipeline.

    - **query**: The legal question or document search query
    - **query_type**: Optional query classification
    - **max_results**: Maximum number of documents to retrieve
    - **document_types**: Filter by document types
    - **jurisdiction**: Filter by legal jurisdiction
    """
    try:
        logger.info("query_request_received", query=request.query, user_id=user_id, max_results=request.max_results)

        from app.agents.rag_agent import rag_agent

        conversation_id = request.conversation_id or header_conversation_id
        if settings.ENABLE_MEMORY:
            conversation_id = memory_store.get_or_create_conversation(user_id, conversation_id)
            memory_context = memory_store.get_context(user_id, conversation_id)
            context = dict(request.context or {})
            context.update(
                {
                    "conversation_id": memory_context.conversation_id,
                    "memory_summary": memory_context.memory_summary,
                    "recent_messages": memory_context.recent_messages,
                }
            )
            request = request.model_copy(
                update={"conversation_id": memory_context.conversation_id, "context": context}
            )

        # Process through agent with QueryRequest object
        response = await rag_agent.process_query(request, user_id)

        if settings.ENABLE_MEMORY and conversation_id:
            memory_store.append_message(
                user_id=user_id,
                conversation_id=conversation_id,
                role="user",
                content=request.query,
                metadata={"query_id": response.query_id},
            )
            memory_store.append_message(
                user_id=user_id,
                conversation_id=conversation_id,
                role="assistant",
                content=response.answer,
                metadata={
                    "query_id": response.query_id,
                    "route": response.route,
                    "confidence_score": response.confidence_score,
                },
            )
            memory_summary = memory_store.refresh_summary(user_id, conversation_id)
            response.conversation_id = conversation_id
            response.memory_summary = memory_summary

        return response

    except Exception as e:
        logger.exception("query_request_failed", user_id=user_id, error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/v1/documents", tags=["Documents"])
async def upload_document(
    document: Document,
    user_id: str = Depends(get_user_id),
) -> Dict[str, Any]:
    """
    Upload and index a legal document.

    - **content**: Document text/content
    - **metadata**: Document metadata (ID, type, version, etc.)
    """
    try:
        logger.info("upload_document_started", document_id=document.metadata.document_id, user_id=user_id)

        from app.retrieval.vector_store import vector_store

        # Validate document
        is_valid, error = validate_document(document)
        if not is_valid:
            raise HTTPException(status_code=400, detail=error)

        # Save document
        document_storage.save_document(document)

        # Chunk and index
        chunks = chunk_document(document)
        vector_store.add_documents(chunks)

        logger.info(
            "upload_document_completed",
            document_id=document.metadata.document_id,
            chunks_created=len(chunks),
            user_id=user_id,
        )

        return {
            "document_id": document.metadata.document_id,
            "chunks_created": len(chunks),
            "status": "indexed",
            "message": "Document uploaded and indexed successfully",
        }

    except Exception as e:
        logger.exception("upload_document_failed", document_id=document.metadata.document_id, user_id=user_id, error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/documents/{document_id}", tags=["Documents"])
async def get_document(
    document_id: str,
    user_id: str = Depends(get_user_id),
) -> Dict[str, Any]:
    """Get a document by ID."""
    try:
        document = document_storage.get_document(document_id)

        if not document:
            raise HTTPException(status_code=404, detail="Document not found")

        return {
            "document_id": document.metadata.document_id,
            "title": document.metadata.title,
            "metadata": document.metadata.model_dump(),
            "content_preview": document.content[:500] + "..."
            if len(document.content) > 500
            else document.content,
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.exception("get_document_failed", document_id=document_id, user_id=user_id, error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/api/v1/documents/{document_id}", tags=["Documents"])
async def delete_document(
    document_id: str,
    user_id: str = Depends(get_user_id),
) -> Dict[str, str]:
    """Delete a document."""
    try:
        from app.retrieval.vector_store import vector_store

        document_storage.delete_document(document_id)
        vector_store.delete_document(document_id)

        logger.info("delete_document_completed", document_id=document_id, user_id=user_id)

        return {"status": "deleted", "document_id": document_id}

    except Exception as e:
        logger.exception("delete_document_failed", document_id=document_id, user_id=user_id, error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/documents", tags=["Documents"])
async def list_documents(user_id: str = Depends(get_user_id)) -> Dict[str, Any]:
    """List all documents."""
    try:
        documents = document_storage.list_documents()

        return {
            "total": len(documents),
            "documents": [doc.model_dump() for doc in documents],
        }

    except Exception as e:
        logger.exception("list_documents_failed", user_id=user_id, error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/rate-limit/remaining", tags=["Rate Limit"])
async def get_remaining_requests(user_id: str = Depends(get_user_id)) -> Dict[str, int]:
    """Get remaining API requests for user."""
    remaining = rate_limiter.get_remaining_requests(user_id)
    return {"remaining_requests": remaining, "max_requests": rate_limiter.max_requests}


@app.get("/api/v1/conversations/{conversation_id}/history", tags=["Conversations"])
async def get_conversation_history(
    conversation_id: str,
    limit: int = 50,
    user_id: str = Depends(get_user_id),
) -> Dict[str, Any]:
    """Return persisted conversation history and summary."""
    if not settings.ENABLE_MEMORY:
        return {
            "conversation_id": conversation_id,
            "user_id": user_id,
            "summary": "",
            "messages": [],
            "memory_enabled": False,
        }

    history = memory_store.get_history(conversation_id, limit=max(1, min(limit, 200)))
    summary = memory_store.get_context(user_id, conversation_id).memory_summary
    return {
        "conversation_id": conversation_id,
        "user_id": user_id,
        "summary": summary,
        "messages": history,
        "total": len(history),
        "memory_enabled": True,
    }


@app.get("/", tags=["Root"])
async def root() -> Dict[str, str]:
    """Root endpoint."""
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "status": "running",
        "docs": "/docs",
        "health": "/health",
    }


def custom_openapi():
    """Customize OpenAPI schema."""
    if app.openapi_schema:
        return app.openapi_schema

    openapi_schema = get_openapi(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="Legal RAG System with LangGraph Agent",
        routes=app.routes,
    )

    openapi_schema["info"]["x-logo"] = {
        "url": "https://fastapi.tiangolo.com/img/logo-margin/logo-teal.png"
    }

    app.openapi_schema = openapi_schema
    return app.openapi_schema


app.openapi = custom_openapi


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Global exception handler."""
    logger.exception("unhandled_exception", path=str(request.url.path), error=str(exc))
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        app,
        host=settings.API_HOST,
        port=settings.API_PORT,
        log_level=settings.LOG_LEVEL.lower(),
    )
