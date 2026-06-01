"""Tests for FastAPI endpoints."""
import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


class TestHealthEndpoint:
    """Test health check endpoint."""

    def test_health_check(self):
        """Test health check returns 200."""
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert "version" in data


class TestRootEndpoint:
    """Test root endpoint."""

    def test_root(self):
        """Test root endpoint."""
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Legal RAG System"
        assert "version" in data


class TestMetricsEndpoint:
    """Test metrics endpoint."""

    def test_metrics(self):
        """Test metrics endpoint returns Prometheus payload."""
        response = client.get("/metrics")
        assert response.status_code == 200
        assert "legal_rag_http_requests_total" in response.text


class TestDocumentsEndpoint:
    """Test documents endpoints."""

    def test_list_documents_empty(self):
        """Test listing empty documents."""
        response = client.get("/api/v1/documents")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 0


@pytest.mark.skip(reason="Requires OpenAI API key")
class TestQueryEndpoint:
    """Test query endpoint."""

    def test_query(self):
        """Test query endpoint."""
        payload = {
            "query": "What is the main purpose of this agreement?",
            "max_results": 5,
        }
        response = client.post("/api/v1/query", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert "query_id" in data
        assert "answer" in data
