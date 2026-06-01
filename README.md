"""README for Legal RAG System."""
# Legal RAG System

A production-grade Retrieval-Augmented Generation (RAG) system with LangGraph agent for legal document management, featuring comprehensive guardrails, intelligent routing, and metadata handling.

## Features

- **LangGraph-based Agent**: Stateful workflow-based RAG pipeline
- **Vector Store**: Chroma-based semantic search with OpenAI embeddings
- **Metadata Management**: Document versioning, jurisdiction tracking, and custom fields
- **Guardrails**: Content validation, injection prevention, PII protection
- **Intelligent Routing**: Query classification and dynamic handler selection
- **Document Chunking**: Overlapping chunk strategy for better context
- **Access Control**: Role-based document access and audit logging
- **Rate Limiting**: Per-user request throttling
- **FastAPI Backend**: Production-ready REST API
- **Docker Deployment**: Multi-stage Docker build with Compose orchestration

## Project Structure

```
legal-rag-system/
├── app/
│   ├── agents/              # LangGraph RAG agent
│   ├── guardrails/          # Security and compliance guardrails
│   ├── routing/             # Query routing logic
│   ├── retrieval/           # Vector store management
│   ├── storage/             # Document persistence
│   ├── schemas/             # Pydantic models
│   ├── config/              # Configuration and settings
│   ├── utils/               # Helper utilities
│   └── main.py              # FastAPI application
├── tests/                   # Unit tests
├── docker/                  # Docker configuration
├── data/                    # Document and vector store data
├── Dockerfile               # Multi-stage Docker build
├── docker-compose.yml       # Container orchestration
├── pyproject.toml           # Project dependencies
├── .env.example             # Environment template
└── README.md                # This file
```

## Installation

### Prerequisites

- Python 3.10+
- Docker & Docker Compose (for containerized deployment)
- OpenAI API key
- 4GB RAM minimum

### Local Setup

1. **Clone repository**
   ```bash
   cd legal-rag-system
   ```

2. **Create virtual environment**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**
   ```bash
   pip install -e ".[dev]"
   ```

4. **Configure environment**
   ```bash
   cp .env.example .env
   # Edit .env and add your OpenAI API key
   ```

5. **Run tests**
   ```bash
   pytest tests/
   ```

6. **Start application**
   ```bash
   uvicorn app.main:app --reload
   ```

The API will be available at `http://localhost:8000`
API documentation: `http://localhost:8000/docs`

## Docker Deployment

### Using Docker Compose

```bash
# Build and start services
docker compose up -d --build

# View logs
docker compose logs -f legal-rag

# Health and metrics
curl http://localhost:8000/health
curl http://localhost:8000/metrics

# Stop services
docker compose down
```

Services:
- **legal-rag**: Main RAG API (port 8000)

### Agent Flow Diagram

The current LangGraph workflow is documented as a PNG diagram:

- [docs/agent-flow.png](docs/agent-flow.png)

### Environment Configuration

Edit `.env` file before deployment:

```env
OPENAI_API_KEY=sk-your-key
OPENAI_MODEL=gpt-4o-mini
ENABLE_GUARDRAILS=true
ENABLE_ROUTING=true
```

## API Endpoints

### Health Check
```bash
GET /health
```

### Query Documents
```bash
POST /api/v1/query
{
  "query": "What are the data protection clauses?",
  "query_type": "clause_search",
  "max_results": 5,
  "jurisdiction": "US-CA"
}
```

### Upload Document
```bash
POST /api/v1/documents
{
  "content": "Document text...",
  "metadata": {
    "document_id": "DOC-2024-001",
    "title": "Service Agreement",
    "document_type": "agreement",
    "version": "1.0",
    "jurisdiction": "US-CA"
  }
}
```

### List Documents
```bash
GET /api/v1/documents
```

### Get Document
```bash
GET /api/v1/documents/{document_id}
```

### Delete Document
```bash
DELETE /api/v1/documents/{document_id}
```

### Rate Limit Status
```bash
GET /api/v1/rate-limit/remaining
```

## Guardrails

### Content Validation
- Input injection detection
- PII request prevention
- Length limits

### Retrieved Content
- Sensitivity check (passwords, SSN, etc.)
- Confidentiality assessment

### Output Validation
- Hallucination detection
- Harmful content filtering
- Context grounding

### Access Control
- Role-based permissions
- Jurisdiction filtering
- Audit logging

### Rate Limiting
- Per-user throttling
- Configurable limits
- Remaining quota tracking

## Query Routing

Queries are automatically routed to:

| Route | Detection | Handler |
|-------|-----------|---------|
| RETRIEVE_AND_GENERATE | Default | RAG with document retrieval |
| COMPLIANCE_CHECK | "compliance" keyword | Regulatory analysis |
| SUMMARIZATION | "summarize" keyword | Document summarization |
| COMPARISON | "compare" keyword | Cross-document analysis |
| RISK_ASSESSMENT | "risk" keyword | Legal risk analysis |
| ESCALATE | Complex queries | Human review queue |

## Document Metadata

Track important document attributes:

- **document_id**: Unique identifier
- **title**: Document title
- **document_type**: CONTRACT, POLICY, AGREEMENT, REGULATION, etc.
- **version**: Semantic versioning (1.0, 1.1, 2.0)
- **effective_date**: When document takes effect
- **expiration_date**: When document expires
- **jurisdiction**: Legal jurisdiction (US, US-CA, UK, EU)
- **department**: Owning department
- **tags**: Searchable tags
- **custom_fields**: Domain-specific data

## Configuration

Settings in `app/config/settings.py`:

```python
# Guardrails
ENABLE_GUARDRAILS=true
GUARDRAIL_CONFIDENCE_THRESHOLD=0.8

# Routing
ENABLE_ROUTING=true
ROUTING_CONFIDENCE_THRESHOLD=0.7

# LLM
OPENAI_MODEL=gpt-4o-mini
TEMPERATURE=0.7

# Retrieval
CHROMA_COLLECTION_NAME=legal_documents
MAX_DOCUMENT_LENGTH=50000
```

## Development

### Running Tests

```bash
# All tests
pytest tests/

# With coverage
pytest --cov=app tests/

# Specific test file
pytest tests/test_guardrails.py -v
```

### Code Quality

```bash
# Format code
black app/ tests/

# Lint
ruff check app/ tests/

# Type checking
mypy app/
```

### Adding Documents

```python
from app.schemas.document import Document, DocumentMetadata, DocumentType
from app.storage.document_storage import document_storage
from app.retrieval.vector_store import vector_store
from app.utils.helpers import chunk_document

# Create document
metadata = DocumentMetadata(
    document_id="DOC-2024-001",
    title="Service Agreement",
    document_type=DocumentType.AGREEMENT,
    version="1.0",
    jurisdiction="US-CA"
)

doc = Document(content="Agreement text...", metadata=metadata)

# Save and index
document_storage.save_document(doc)
chunks = chunk_document(doc)
vector_store.add_documents(chunks)
```

## Architecture

### Data Flow

```
User Query
    ↓
[Input Validation] → Guardrails
    ↓
[Query Routing] → Route Decision
    ↓
[Document Retrieval] → Vector Search
    ↓
[LLM Generation] → ChatGPT
    ↓
[Output Validation] → Guardrails
    ↓
Response
```

### Components

- **FastAPI**: REST API framework
- **LangGraph**: Workflow orchestration
- **LangChain**: LLM and embedding abstractions
- **Chroma**: Vector database
- **OpenAI**: Embeddings and LLM
- **Pydantic**: Data validation

## Performance

- **Embedding**: ~100-500ms per document
- **Retrieval**: ~50-200ms for semantic search
- **Generation**: ~2-8s for LLM response
- **Total P99**: ~15s end-to-end

## Security

- API key management via environment variables
- Input sanitization and injection prevention
- PII detection and masking
- Audit logging
- Role-based access control
- Rate limiting

## Deployment

### Production Checklist

- [ ] Set strong OPENAI_API_KEY
- [ ] Enable ENABLE_GUARDRAILS=true
- [ ] Configure SSL/TLS reverse proxy
- [ ] Setup monitoring and logging
- [ ] Configure backup strategy
- [ ] Setup CI/CD pipeline
- [ ] Load test the system
- [ ] Implement alerting

### Scaling

- Horizontal scaling with load balancer
- Chroma persistent storage
- Distributed vector search
- Caching layer (Redis)
- Message queue (RabbitMQ)

## Troubleshooting

### Common Issues

**"OpenAI API key not found"**
```bash
# Check .env file
cat .env | grep OPENAI_API_KEY
```

**"Vector store connection failed"**
```bash
# Check Chroma container
docker-compose logs chroma
docker-compose restart chroma
```

**"Rate limit exceeded"**
```bash
# Check settings
RETRY_DELAY=2.0
MAX_RETRIES=5
```

## Support & Contributing

For issues, questions, or contributions, please refer to contributing guidelines.

## License

MIT License - See LICENSE file for details

## References

- [LangGraph Documentation](https://python.langchain.com/docs/langgraph)
- [LangChain Documentation](https://python.langchain.com/docs)
- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [Chroma Documentation](https://docs.trychroma.com/)
- [OpenAI API Reference](https://platform.openai.com/docs/api-reference)
