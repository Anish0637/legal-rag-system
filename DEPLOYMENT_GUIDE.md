# Production Deployment Guide - Legal RAG System with Pinecone

This guide covers deploying the refactored Legal RAG System with LangGraph nodes and Pinecone vector database.

## Architecture Overview

### Key Improvements

- **LangGraph Workflow**: Refactored agent with explicit nodes for validation, routing, retrieval, and answer generation
- **Pinecone Integration**: Cloud-based vector database for scalable semantic search
- **Production Hardening**: Multi-worker Uvicorn, security best practices, health checks
- **Docker Deployment**: Multi-stage builds with optimized image size

### Node Architecture

The production RAG pipeline consists of these workflow stages:

1. **validate_input** - Input guardrails and validation
2. **rate_limit_check** - User rate limiting
3. **route_query** - Query routing to appropriate handlers
4. **authorize_request** - Role/jurisdiction access checks
5. **rewrite_or_expand_query** - Retrieval-focused query expansion
6. **retrieve_documents** - Semantic search from Pinecone
7. **rerank_documents** - Lightweight evidence reranking
8. **assess_retrieval_quality** - Strong/weak/none evidence gate
9. **generate_answer** - LLM-based answer generation
10. **citation_check** - Source coverage checks
11. **validate_output** - Output guardrails and claim support scoring
12. **fallback_or_escalate** and **persist_audit_log** - Controlled fallback and audit trail

Diagram: [docs/agent-flow.png](docs/agent-flow.png)

## Prerequisites

### Required Services

1. **OpenAI API** - For embeddings and LLM
   - API Key: https://platform.openai.com/api-keys
  - Models: `gpt-4o-mini`, `text-embedding-3-small`

2. **Pinecone Vector DB** - Serverless vector database
   - Account: https://www.pinecone.io/
   - Create serverless index in `aws/us-east-1`
   - Get API key from dashboard

3. **Docker & Docker Compose** - For containerized deployment
   - Docker 20.10+
   - Docker Compose 2.0+

### Local Development Setup

```bash
# Clone repository
git clone <repo-url>
cd legal-rag-system

# Create Python environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -e ".[dev]"

# Copy and configure environment
cp .env.example .env
# Edit .env with your API keys
```

## Configuration

### Environment Variables

Required environment variables in `.env`:

```env
# === OpenAI ===
OPENAI_API_KEY=sk-your-key-here
OPENAI_MODEL=gpt-4o-mini
EMBEDDING_MODEL=text-embedding-3-small

# === Pinecone ===
PINECONE_API_KEY=your-pinecone-key
PINECONE_INDEX_NAME=legal-documents
PINECONE_CLOUD=aws
PINECONE_REGION=us-east-1

# === Application ===
APP_NAME=Legal RAG System
DEBUG=false
LOG_LEVEL=INFO
```

### Pinecone Index Creation

```python
from pinecone import Pinecone, ServerlessSpec

pc = Pinecone(api_key="your-api-key")

pc.create_index(
    name="legal-documents",
    dimension=1536,  # OpenAI embedding dimension
    metric="cosine",
    spec=ServerlessSpec(
        cloud="aws",
        region="us-east-1"
    )
)
```

## Local Development

### Run Development Server

```bash
# Activate environment
source venv/bin/activate

# Set environment variables
export OPENAI_API_KEY="sk-..."
export PINECONE_API_KEY="..."

# Run dev server
python run_dev.py
# Server: http://localhost:8000
# API Docs: http://localhost:8000/docs
```

### Run Tests

```bash
pytest tests/ -v
pytest --cov=app tests/

# Run specific test
pytest tests/test_guardrails.py -v
```

## Docker Deployment

### Build Docker Image

```bash
docker build -t legal-rag-system:latest .

# Or with specific tag
docker build -t legal-rag-system:1.0.0 .
```

### Run with Docker Compose

```bash
# Setup environment
cp .env.example .env
# Edit .env with your API keys

# Start services
docker compose up -d --build

# View logs
docker compose logs -f legal-rag

# Health check
curl http://localhost:8000/health

# Metrics check
curl http://localhost:8000/metrics

# Optional smoke test query
curl -X POST http://localhost:8000/api/v1/query \
  -H "Content-Type: application/json" \
  -d '{"query":"What are the data protection clauses?","max_results":5}'

# Stop services
docker compose down
```

### Docker Compose Features

- **Multi-worker Uvicorn**: 4 workers for concurrent requests
- **Resource Limits**: CPU and memory constraints
- **Health Checks**: Automatic container health monitoring
- **Persistent Volumes**: Data and logs persistence
- **Network**: Isolated Docker network

### Production Docker Run

```bash
# Build optimized image
docker build -t legal-rag-system:prod .

# Run container
docker run -d \
  --name legal-rag \
  -p 8000:8000 \
  -e OPENAI_API_KEY="sk-..." \
  -e PINECONE_API_KEY="..." \
  -e LOG_LEVEL=WARNING \
  -v /data/documents:/app/data/documents \
  -v /data/logs:/app/logs \
  --restart unless-stopped \
  legal-rag-system:prod
```

## Kubernetes Deployment

### Deployment YAML

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: legal-rag
spec:
  replicas: 3
  selector:
    matchLabels:
      app: legal-rag
  template:
    metadata:
      labels:
        app: legal-rag
    spec:
      containers:
      - name: legal-rag
        image: legal-rag-system:prod
        ports:
        - containerPort: 8000
        env:
        - name: OPENAI_API_KEY
          valueFrom:
            secretKeyRef:
              name: openai-credentials
              key: api-key
        - name: PINECONE_API_KEY
          valueFrom:
            secretKeyRef:
              name: pinecone-credentials
              key: api-key
        resources:
          requests:
            memory: "1Gi"
            cpu: "500m"
          limits:
            memory: "2Gi"
            cpu: "2000m"
        livenessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 10
          periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: legal-rag-service
spec:
  selector:
    app: legal-rag
  ports:
  - protocol: TCP
    port: 80
    targetPort: 8000
  type: LoadBalancer
```

### Deploy to Kubernetes

```bash
# Create secrets (IMPORTANT: secure these!)
kubectl create secret generic openai-credentials \
  --from-literal=api-key="sk-..."

kubectl create secret generic pinecone-credentials \
  --from-literal=api-key="..."

# Deploy application
kubectl apply -f k8s-deployment.yaml

# Check deployment
kubectl get deployments
kubectl get pods
kubectl logs deployment/legal-rag

# Scale replicas
kubectl scale deployment legal-rag --replicas=5
```

## API Testing

### Health Check

```bash
curl http://localhost:8000/health
```

### Query Documents

```bash
curl -X POST http://localhost:8000/api/v1/query \
  -H "Content-Type: application/json" \
  -H "X-User-ID: user-123" \
  -d '{
    "query": "What are the data protection clauses?",
    "max_results": 5,
    "jurisdiction": "US-CA"
  }'
```

### Upload Document

```bash
curl -X POST http://localhost:8000/api/v1/documents \
  -H "Content-Type: application/json" \
  -d '{
    "content": "Document text...",
    "metadata": {
      "document_id": "DOC-001",
      "title": "Service Agreement",
      "document_type": "agreement",
      "version": "1.0",
      "jurisdiction": "US-CA"
    }
  }'
```

### List Documents

```bash
curl http://localhost:8000/api/v1/documents
```

## Monitoring & Maintenance

### Health Checks

```bash
# Container health
docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"

# Kubernetes health
kubectl get pods -o wide
kubectl describe pod <pod-name>
```

### Logs

```bash
# Docker logs
docker-compose logs legal-rag -f

# Kubernetes logs
kubectl logs -f deployment/legal-rag
kubectl logs -f pod/<pod-name> --tail=100
```

### Vector Store Management

```python
from app.retrieval.vector_store import vector_store

# Check health
is_healthy = vector_store.health_check()

# Get document chunks
chunks = vector_store.get_document_chunks("DOC-001")

# Delete document
vector_store.delete_document("DOC-001")
```

## Performance Tuning

### Uvicorn Workers

In `Dockerfile`:
```dockerfile
CMD ["uvicorn", "app.main:app", "--workers", "4", ...]
```

Recommendation: `workers = 2 * CPU_cores + 1`

### Pinecone Index

- **Metric**: Cosine similarity (default)
- **Dimension**: 1536 (OpenAI embeddings)
- **Replicas**: 1 (default) or 3 for HA

```python
# Query optimization
results = index.query(
    vector=embedding,
    top_k=5,  # Limit results
    filter={"jurisdiction": {"$eq": "US-CA"}},  # Filter early
)
```

### Embedding Caching

```python
# Cache frequently used embeddings
embeddings_cache = {}

def get_cached_embedding(text):
    if text not in embeddings_cache:
        embeddings_cache[text] = embeddings.embed_query(text)
    return embeddings_cache[text]
```

## Security Best Practices

### API Security

```python
# Enable rate limiting
from app.guardrails.guardrails import rate_limiter

# Validate inputs
from app.guardrails.guardrails import content_guardrail

# Check guardrails
is_valid, error = content_guardrail.validate_input_query(query)
```

### Environment Secrets

```bash
# Never commit .env
echo ".env" >> .gitignore

# Use environment-specific configs
export OPENAI_API_KEY="..."
export PINECONE_API_KEY="..."

# Docker secrets
docker run --secret openai_key ...
```

### HTTPS/TLS

```bash
# Use nginx as reverse proxy with SSL
docker run -d \
  -p 443:443 \
  -v /etc/ssl/certs/:/certs/ \
  nginx:latest
```

## Troubleshooting

### Pinecone Connection Issues

```bash
# Check API key
export PINECONE_API_KEY="your-key"

# Test connectivity
python -c "from pinecone import Pinecone; pc = Pinecone(api_key='$PINECONE_API_KEY'); print(pc.list_indexes())"
```

### OpenAI API Errors

```bash
# Check API key validity
curl https://api.openai.com/v1/models \
  -H "Authorization: Bearer $OPENAI_API_KEY"

# Check rate limits
# Monitor: https://platform.openai.com/account/billing/overview
```

### Docker Build Failures

```bash
# Clean build
docker build --no-cache -t legal-rag-system:latest .

# Check Python version
docker run python:3.11-slim python --version

# Verify dependencies
docker run legal-rag-system:latest pip list
```

## Maintenance

### Update Dependencies

```bash
# Check for updates
pip-audit

# Update packages
pip install --upgrade -e ".[dev]"

# Rebuild Docker image
docker build -t legal-rag-system:latest .
```

### Data Backup

```bash
# Backup Pinecone data
# Note: Pinecone handles replication automatically

# Backup local documents
docker cp legal-rag:/app/data/documents ./backup/documents
```

### Scaling

```bash
# Docker Swarm
docker service create \
  --replicas 3 \
  --name legal-rag \
  legal-rag-system:latest

# Kubernetes
kubectl scale deployment legal-rag --replicas=5
```

## Additional Resources

- [LangGraph Documentation](https://python.langchain.com/docs/langgraph)
- [Pinecone Docs](https://docs.pinecone.io/)
- [FastAPI Guide](https://fastapi.tiangolo.com/)
- [Docker Best Practices](https://docs.docker.com/develop/dev-best-practices/)

## Support

For issues or questions:
1. Check logs: `docker-compose logs legal-rag`
2. Review API docs: `http://localhost:8000/docs`
3. Check health: `curl http://localhost:8000/health`
