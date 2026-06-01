"""Quick start guide for Legal RAG System."""

# QUICK START GUIDE - Legal RAG System

## 🚀 30-Second Setup

### Prerequisites
- Python 3.10+ or Docker
- OpenAI API key

### Option 1: Docker (Recommended for Production)

```bash
# 1. Configure
cp .env.example .env
# Edit .env and add your OPENAI_API_KEY

# 2. Deploy
docker-compose up -d

# 3. Verify
curl http://localhost:8000/health

# 4. Access API
# Documentation: http://localhost:8000/docs
# Health: http://localhost:8000/health
```

### Option 2: Local Development

```bash
# 1. Setup Python environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 2. Install dependencies
pip install -e ".[dev]"

# 3. Configure
cp .env.example .env
# Edit .env and add your OPENAI_API_KEY

# 4. Run tests
pytest tests/

# 5. Start server
python run_dev.py

# 6. Visit http://localhost:8000/docs
```

## 📋 First Steps

### 1. Upload a Document

```bash
curl -X POST http://localhost:8000/api/v1/documents \
  -H "Content-Type: application/json" \
  -d '{
    "content": "Your document text here...",
    "metadata": {
      "document_id": "DOC-001",
      "title": "My Document",
      "document_type": "agreement",
      "version": "1.0",
      "jurisdiction": "US-CA"
    }
  }'
```

### 2. Query the System

```bash
curl -X POST http://localhost:8000/api/v1/query \
  -H "Content-Type: application/json" \
  -H "X-User-ID: user-1" \
  -d '{
    "query": "What are the key terms?",
    "max_results": 5
  }'
```

### 3. Check Rate Limit

```bash
curl http://localhost:8000/api/v1/rate-limit/remaining \
  -H "X-User-ID: user-1"
```

## 🔧 Configuration

Key settings in `.env`:

```env
OPENAI_API_KEY=sk-...          # Required: Your OpenAI API key
OPENAI_MODEL=gpt-4-turbo-preview
ENABLE_GUARDRAILS=true         # Enable security guardrails
ENABLE_ROUTING=true            # Enable intelligent routing
DEBUG=false                     # Production: false
LOG_LEVEL=INFO                  # Options: DEBUG, INFO, WARNING, ERROR
```

## 📚 Key Features

| Feature | Description | Config |
|---------|-------------|--------|
| **Guardrails** | Input validation, PII detection, output safety | `ENABLE_GUARDRAILS` |
| **Routing** | Query classification, dynamic handler selection | `ENABLE_ROUTING` |
| **Vector Search** | Semantic similarity search | Automatic |
| **Rate Limiting** | Per-user request throttling | Automatic |
| **Metadata** | Document versioning, jurisdiction tracking | Per document |
| **Access Control** | Role-based permissions | Via headers |

## 🧪 Testing

```bash
# Run all tests
pytest tests/ -v

# Run with coverage
pytest --cov=app tests/

# Run specific test
pytest tests/test_guardrails.py::TestContentGuardrail::test_validate_input_query_valid -v
```

## 📖 API Documentation

Once running, visit: http://localhost:8000/docs

**Main Endpoints:**
- `GET /health` - Health check
- `POST /api/v1/query` - Query documents
- `POST /api/v1/documents` - Upload document
- `GET /api/v1/documents` - List documents
- `GET /api/v1/documents/{id}` - Get document
- `DELETE /api/v1/documents/{id}` - Delete document

## 🔐 Security

✅ Built-in security features:
- Input injection detection
- PII request prevention
- Harmful content filtering
- Audit logging
- Rate limiting
- Access control

🛡️ Best practices:
- Never commit .env files
- Use strong API keys
- Enable guardrails in production
- Monitor logs regularly
- Keep dependencies updated

## 📊 Architecture Overview

```
┌─────────────┐
│   Client    │
└──────┬──────┘
       │ HTTP Request
       ↓
┌─────────────────────────────┐
│   FastAPI Server            │
├─────────────────────────────┤
│ • Authentication            │
│ • Rate Limiting             │
│ • Input Validation          │
└──────┬──────────────────────┘
       │
       ↓
┌─────────────────────────────┐
│   LangGraph RAG Agent       │
├─────────────────────────────┤
│ 1. Input Validation         │
│ 2. Query Routing            │
│ 3. Document Retrieval       │
│ 4. LLM Generation           │
│ 5. Output Validation        │
└──────┬──────────────────────┘
       │
       ├──────────────┬──────────────┬──────────────┐
       ↓              ↓              ↓              ↓
   ┌──────┐    ┌───────────┐   ┌──────┐    ┌───────────┐
   │Vector│    │ Document  │   │ OpenAI│   │Guardrails│
   │Store │    │ Storage   │   │ LLM   │   │          │
   │(Data)│    │           │   │       │   │          │
   └──────┘    └───────────┘   └──────┘    └───────────┘
```

## 🐳 Docker Management

```bash
# View logs
docker-compose logs -f legal-rag

# Restart service
docker-compose restart legal-rag

# Stop all services
docker-compose down

# Remove volumes (WARNING: deletes data)
docker-compose down -v

# View resource usage
docker stats
```

## ⚡ Performance Tips

1. **Increase chunk size** for faster indexing (trade-off: less context)
2. **Lower temperature** for more deterministic answers
3. **Use caching** for frequently queried documents
4. **Batch operations** when uploading multiple documents
5. **Monitor logs** for performance bottlenecks

## 🆘 Troubleshooting

**Problem:** "OpenAI API key not found"
```bash
# Solution: Check .env file
cat .env | grep OPENAI_API_KEY
# Make sure it's set correctly
```

**Problem:** "Cannot connect to vector store"
```bash
# Solution: Check Chroma container
docker-compose logs chroma
docker-compose restart chroma
```

**Problem:** "Rate limit exceeded"
```bash
# Solution: Wait or use different user ID
# Edit settings to increase limits
RETRY_DELAY=2.0
MAX_RETRIES=5
```

**Problem:** "Out of memory"
```bash
# Solution: Increase Docker memory or optimize chunk size
# In docker-compose.yml:
# mem_limit: 4gb
```

## 📚 Example: Complete Workflow

See [example_usage.py](example_usage.py) for a complete example including:
1. Creating a document
2. Indexing to vector store
3. Querying the system
4. Processing results

Run it:
```bash
python example_usage.py
```

## 🚀 Deployment

### Docker Compose (Development/Small Scale)
```bash
docker-compose up -d
```

### Kubernetes (Production/Large Scale)
```bash
kubectl apply -f k8s-deployment.yaml
```

### AWS/GCP/Azure
1. Push image to registry
2. Create container instance
3. Set environment variables
4. Configure load balancer
5. Setup monitoring

## 📞 Support

1. Check [README.md](README.md) for detailed docs
2. Review [tests/](tests/) for usage examples
3. Check logs for errors
4. Enable DEBUG mode for more info

## 🎯 Next Steps

1. **Test locally** with example documents
2. **Configure guardrails** for your use case
3. **Add custom metadata** fields
4. **Implement authentication** for API
5. **Setup monitoring** and alerting
6. **Load test** before production
7. **Deploy** to your infrastructure

---

**Last Updated:** 2024
**Version:** 1.0.0
