# Quick Start Guide - Pinecone + LangGraph

Get your Legal RAG System running in 5 minutes with Pinecone and Docker.

## Prerequisites

1. **OpenAI Account**: Get API key from https://platform.openai.com/api-keys
2. **Pinecone Account**: Sign up at https://www.pinecone.io/ (free tier available)
3. **Docker**: Download from https://www.docker.com/

## Step 1: Create Pinecone Index (2 minutes)

```bash
# 1. Login to Pinecone console
# https://app.pinecone.io/

# 2. Create new index with settings:
Name:      legal-documents
Dimension: 1536
Metric:    Cosine
Region:    AWS / us-east-1
Type:      Serverless

# 3. Copy your API Key from the dashboard
```

## Step 2: Configure Environment (1 minute)

```bash
# Clone repository
git clone <your-repo>
cd legal-rag-system

# Copy template
cp .env.example .env

# Edit .env and add your keys:
OPENAI_API_KEY=sk-your-openai-key-here
PINECONE_API_KEY=your-pinecone-key-here
PINECONE_INDEX_NAME=legal-documents
```

## Step 3: Deploy with Docker (2 minutes)

```bash
# Build and start
docker-compose up -d

# Wait for startup (10-15 seconds)
sleep 15

# Verify health
curl http://localhost:8000/health
```

**Expected Output:**
```json
{
  "status": "healthy",
  "version": "1.0.0",
  "components": {
    "vector_store": "healthy",
    "llm": "healthy",
    "storage": "healthy"
  }
}
```

## Step 4: Upload a Document (1 minute)

```bash
curl -X POST http://localhost:8000/api/v1/documents \
  -H "Content-Type: application/json" \
  -d '{
    "content": "This is a sample service agreement with data protection clauses and terms of service...",
    "metadata": {
      "document_id": "DOC-001",
      "title": "Sample Agreement",
      "document_type": "agreement",
      "version": "1.0",
      "jurisdiction": "US-CA"
    }
  }'
```

## Step 5: Query Documents

```bash
curl -X POST http://localhost:8000/api/v1/query \
  -H "Content-Type: application/json" \
  -H "X-User-ID: user-123" \
  -d '{
    "query": "What are the data protection requirements?",
    "max_results": 5,
    "jurisdiction": "US-CA"
  }'
```

**Expected Response:**
```json
{
  "query_id": "Q-2024-001",
  "query": "What are the data protection requirements?",
  "route": "retrieve_and_generate",
  "answer": "Based on the documents...",
  "confidence_score": 0.92,
  "sources": ["DOC-001"],
  "retrieved_documents": [...]
}
```

## Access the API

### Interactive Docs
```
http://localhost:8000/docs
```
(Swagger UI - test endpoints visually)

### ReDoc
```
http://localhost:8000/redoc
```
(Alternative API documentation)

## Verify Installation

### Check Status

```bash
# Container status
docker-compose ps

# Logs
docker-compose logs legal-rag

# Health endpoint
curl http://localhost:8000/health
```

### Test API

```bash
# List documents
curl http://localhost:8000/api/v1/documents

# Get specific document
curl http://localhost:8000/api/v1/documents/DOC-001

# Stop containers (keep data)
docker-compose down

# Resume containers
docker-compose up -d
```

## Common Workflows

### Load Multiple Documents

```bash
for document in documents/*.txt; do
  curl -X POST http://localhost:8000/api/v1/documents \
    -H "Content-Type: application/json" \
    -d @"$document"
done
```

### Query with Filters

```bash
curl -X POST http://localhost:8000/api/v1/query \
  -H "Content-Type: application/json" \
  -d '{
    "query": "Compliance requirements",
    "document_types": ["regulation", "compliance"],
    "jurisdiction": "EU",
    "max_results": 10
  }'
```

### Delete Old Documents

```bash
curl -X DELETE http://localhost:8000/api/v1/documents/DOC-OLD
```

## Troubleshooting

### Container Won't Start

```bash
# Check logs
docker-compose logs legal-rag

# Common issues:
# 1. Missing .env file → cp .env.example .env
# 2. Invalid API keys → Update .env
# 3. Port 8000 in use → Change port in docker-compose.yml
```

### Can't Connect to Pinecone

```bash
# Verify API key
echo $PINECONE_API_KEY

# Test connection
python -c "
from pinecone import Pinecone
pc = Pinecone(api_key='your-key')
print(pc.list_indexes())
"

# Check region and index name match .env
```

### Slow Queries

```bash
# Check Pinecone dashboard for index utilization
# Might need to increase index replicas

# Local optimization:
# 1. Reduce max_results in queries
# 2. Add metadata filters
# 3. Cache frequently used queries
```

## Production Deployment

### Scale to Multiple Instances

```bash
# Kubernetes deployment
kubectl apply -f k8s-deployment.yaml

# Scale replicas
kubectl scale deployment legal-rag --replicas=3
```

### Set Up Monitoring

```bash
# Add to docker-compose.yml
prometheus:
  image: prom/prometheus
  volumes:
    - ./prometheus.yml:/etc/prometheus/prometheus.yml

grafana:
  image: grafana/grafana
  ports:
    - "3000:3000"
```

### Enable HTTPS

```bash
# Use nginx as reverse proxy with SSL
# Configure domains and certificates
# Update docker-compose.yml
```

## Next Steps

1. **Review Architecture**: See [REFACTORING_SUMMARY.md](REFACTORING_SUMMARY.md)
2. **Full Deployment Guide**: See [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md)
3. **API Documentation**: Visit http://localhost:8000/docs
4. **Test Extensive**: Run `pytest tests/ -v`

## Key Commands Reference

```bash
# Development
python run_dev.py              # Local dev server
pytest tests/                  # Run tests

# Docker
docker-compose up -d           # Start
docker-compose down            # Stop
docker-compose logs -f         # View logs
docker-compose ps              # Status

# API Testing
curl http://localhost:8000/health           # Health check
curl http://localhost:8000/docs             # API docs
curl http://localhost:8000/api/v1/documents # List docs
```

## Performance Tips

1. **Batch uploads**: Load multiple documents together
2. **Filter early**: Use jurisdiction/type filters in queries
3. **Adjust workers**: Modify `--workers 4` in Dockerfile based on CPU
4. **Monitor**: Check Pinecone dashboard for index health

## Resources

- **Pinecone Docs**: https://docs.pinecone.io/
- **LangGraph**: https://python.langchain.com/docs/langgraph
- **FastAPI**: https://fastapi.tiangolo.com/
- **Docker Docs**: https://docs.docker.com/

## Support

**Issue?** Check in this order:
1. Run `docker-compose logs legal-rag` for errors
2. Verify `.env` has valid API keys
3. Test health endpoint: `curl http://localhost:8000/health`
4. Check Pinecone index exists in console
5. Review [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) troubleshooting section

---

**You're all set!** 🚀

Your Legal RAG System should now be running with:
- ✅ LangGraph workflow nodes
- ✅ Pinecone vector database
- ✅ OpenAI LLM & embeddings
- ✅ Production Docker setup

Visit http://localhost:8000/docs to explore the API!
