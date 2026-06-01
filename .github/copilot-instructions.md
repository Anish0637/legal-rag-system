# Legal RAG System Development Guide

## Project Overview

This is a production-ready Retrieval-Augmented Generation (RAG) system with LangGraph agent for legal documents, featuring:
- **LangGraph-based workflow orchestration**
- **Vector semantic search with Chroma**
- **Intelligent query routing**
- **Comprehensive guardrails and security**
- **FastAPI REST backend**
- **Docker containerized deployment**

## Quick Start

### Local Development

1. **Setup environment**
   ```bash
   python -m venv venv
   source venv/bin/activate  # Windows: venv\Scripts\activate
   pip install -e ".[dev]"
   ```

2. **Configure**
   ```bash
   cp .env.example .env
   # Edit .env and add OPENAI_API_KEY
   ```

3. **Run tests**
   ```bash
   pytest tests/ -v
   ```

4. **Start dev server**
   ```bash
   python run_dev.py
   # Visit http://localhost:8000/docs
   ```

### Docker Deployment

```bash
# Build and start
docker-compose up -d

# View logs
docker-compose logs -f legal-rag

# Access API
curl http://localhost:8000/health
```

## Architecture

### Core Components

- **app/agents/rag_agent.py** - LangGraph RAG agent with workflow
- **app/routing/router.py** - Query classification and routing
- **app/retrieval/vector_store.py** - Semantic search
- **app/guardrails/guardrails.py** - Security and compliance
- **app/storage/document_storage.py** - Document persistence
- **app/main.py** - FastAPI application

### Data Flow

```
Query → Validate → Route → Retrieve → Generate → Validate → Response
         ↓         ↓      ↓         ↓         ↓
      Guardrails Router Search    LLM    Guardrails
```

## Key Features Explained

### 1. Query Routing

Automatically routes queries to appropriate handlers:
- Pattern-based routing (keywords)
- LLM-based routing (complex queries)
- Confidence scoring

**Supported routes:**
- RETRIEVE_AND_GENERATE - Standard RAG
- COMPLIANCE_CHECK - Regulatory analysis
- SUMMARIZATION - Document summary
- COMPARISON - Cross-document analysis
- RISK_ASSESSMENT - Legal risk analysis
- ESCALATE - Human review

### 2. Guardrails

Multi-layer security:

**Input Validation:**
- Injection attack detection
- PII request prevention
- Length validation

**Content Validation:**
- Sensitive keyword detection
- Confidentiality assessment

**Output Validation:**
- Hallucination detection
- Harmful content filtering
- Context grounding

### 3. Document Management

Metadata tracking:
- document_id, version, jurisdiction
- Effective/expiration dates
- Custom fields
- Audit logging

Chunking strategy:
- Configurable chunk size
- Overlapping chunks for context
- Chunk indexing

### 4. Vector Store

- **Engine:** Chroma (persistent)
- **Embeddings:** OpenAI text-embedding-3-small
- **Search:** Cosine similarity
- **Filtering:** Metadata filters

## API Endpoints

### Core Endpoints

| Method | Path | Purpose |
|--------|------|---------|
| GET | /health | Health check |
| POST | /api/v1/query | Query documents |
| POST | /api/v1/documents | Upload document |
| GET | /api/v1/documents | List documents |
| GET | /api/v1/documents/{id} | Get document |
| DELETE | /api/v1/documents/{id} | Delete document |

### Example Query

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

## Testing

### Run Tests

```bash
# All tests
pytest tests/ -v

# With coverage
pytest --cov=app tests/

# Specific module
pytest tests/test_guardrails.py -v

# With markers
pytest -m "not slow" tests/
```

### Test Structure

- `tests/test_guardrails.py` - Security tests
- `tests/test_schemas.py` - Data validation
- `tests/test_api.py` - API endpoint tests
- `tests/conftest.py` - Test fixtures

## Configuration

### Environment Variables

```env
# OpenAI
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4-turbo-preview
EMBEDDING_MODEL=text-embedding-3-small

# Application
APP_NAME=Legal RAG System
DEBUG=false
LOG_LEVEL=INFO

# API
API_HOST=0.0.0.0
API_PORT=8000

# Guardrails
ENABLE_GUARDRAILS=true
GUARDRAIL_CONFIDENCE_THRESHOLD=0.8

# Routing
ENABLE_ROUTING=true
ROUTING_CONFIDENCE_THRESHOLD=0.7

# Performance
MAX_RETRIES=3
REQUEST_TIMEOUT=30
```

## Development Workflow

### Adding a New Document Type

1. Update `DocumentType` enum in `app/schemas/document.py`
2. Add routing rules in `app/routing/router.py`
3. Add guardrail checks in `app/guardrails/guardrails.py`
4. Add tests in `tests/`

### Adding a New Guardrail

1. Create method in `ContentGuardrail` class
2. Integrate in RAG agent workflow
3. Add tests
4. Update documentation

### Adding an API Endpoint

1. Define request/response schemas
2. Implement endpoint in `app/main.py`
3. Add authentication/authorization
4. Add tests
5. Update API docs

## Deployment

### Production Checklist

- [ ] Strong OPENAI_API_KEY
- [ ] ENABLE_GUARDRAILS=true
- [ ] SSL/TLS termination
- [ ] Monitoring/logging
- [ ] Backup strategy
- [ ] CI/CD pipeline
- [ ] Load testing
- [ ] Alerting

### Scaling

- Horizontal scaling with load balancer
- Persistent Chroma storage
- Redis caching layer
- Message queue (RabbitMQ)

### Kubernetes

Deploy with k8s-deployment.yaml:
```bash
kubectl apply -f k8s-deployment.yaml
```

## Troubleshooting

### Common Issues

**OpenAI API Error**
```bash
# Check API key
echo $OPENAI_API_KEY
# Verify rate limits
# Check account balance
```

**Vector Store Connection Failed**
```bash
# Check Chroma service
docker-compose logs chroma
docker-compose restart chroma
```

**Rate Limit Exceeded**
```bash
# Check settings
# Use exponential backoff
# Increase retry delays
```

**Memory Issues**
```bash
# Check Dockerfile limits
# Optimize chunk size
# Use streaming responses
```

## Performance Optimization

- **Embeddings:** Cache frequently used
- **Search:** Index optimization
- **LLM:** Temperature tuning
- **Chunking:** Balance size vs coverage
- **API:** Connection pooling

## Security Best Practices

- Never commit .env files
- Use environment variables
- Validate all inputs
- Sanitize outputs
- Log audit trails
- Rotate API keys
- Enable guardrails
- Use HTTPS
- Rate limit
- Monitor usage

## Contributing

1. Create feature branch
2. Add tests
3. Update docs
4. Submit pull request
5. Code review
6. Merge

## References

- [LangGraph Docs](https://python.langchain.com/docs/langgraph)
- [FastAPI Docs](https://fastapi.tiangolo.com/)
- [Chroma Docs](https://docs.trychroma.com/)
- [OpenAI API](https://platform.openai.com/docs)

## Support

For issues or questions, open an issue or contact the development team.
