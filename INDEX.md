"""
📋 INDEX - Legal RAG System Documentation
=========================================

Welcome to the Legal RAG System documentation. Below you'll find all resources
organized by use case and expertise level.

🚀 GETTING STARTED (5 minutes)
=============================

1. **QUICKSTART.md** - Start here!
   • 30-second Docker setup
   • Basic configuration
   • First queries
   • Common commands
   👉 Read if: You want to get running immediately

2. **PROJECT_SUMMARY.md** - Overview
   • What is this project?
   • Architecture overview
   • Technology stack
   • Key features
   👉 Read if: You want to understand the project

📚 COMPREHENSIVE GUIDES (30 minutes)
===================================

1. **README.md** - Full Documentation
   • Complete feature list
   • Project structure
   • Installation instructions
   • API endpoint reference
   • Configuration guide
   • Development workflow
   • Troubleshooting
   👉 Read if: You need complete documentation

2. **.github/copilot-instructions.md** - Development Guide
   • Development workflow
   • Testing procedures
   • Contribution guidelines
   • Architecture details
   • Performance optimization
   👉 Read if: You're developing features

🔧 SPECIFIC TOPICS
==================

For Users:
- **QUICKSTART.md** → Basic setup and usage
- **README.md#API Endpoints** → API reference
- **README.md#Examples** → Usage examples
- **example_usage.py** → Code examples

For Developers:
- **.github/copilot-instructions.md** → Development setup
- **tests/** → Test examples
- **README.md#Development** → Development guide
- **pyproject.toml** → Dependencies

For DevOps/Deployment:
- **docker-compose.yml** → Local deployment
- **Dockerfile** → Container build
- **k8s-deployment.yaml** → Kubernetes deployment
- **deploy.sh** → Deployment script
- **README.md#Deployment** → Deployment guide

For Security/Compliance:
- **app/guardrails/guardrails.py** → Guardrails code
- **README.md#Guardrails** → Guardrails documentation
- **README.md#Security** → Security best practices
- **.github/copilot-instructions.md#Security** → Security guide

🏗️ PROJECT STRUCTURE
====================

Source Code:
├── app/agents/rag_agent.py         # Main RAG agent
├── app/guardrails/guardrails.py    # Security layer
├── app/routing/router.py            # Query routing
├── app/retrieval/vector_store.py    # Vector search
├── app/storage/document_storage.py  # Document storage
├── app/main.py                      # API server
└── app/config/settings.py           # Configuration

Configuration:
├── pyproject.toml                   # Dependencies
├── .env.example                     # Environment template
├── Dockerfile                       # Docker build
└── docker-compose.yml               # Docker Compose

Documentation:
├── README.md                        # Full docs (50+ pages)
├── QUICKSTART.md                    # Quick start (30 seconds)
├── PROJECT_SUMMARY.md               # Project overview
├── VERIFICATION.md                  # Completion checklist
├── .github/copilot-instructions.md  # Development guide
└── INDEX.md                         # This file

Testing:
├── tests/test_guardrails.py         # Guardrails tests
├── tests/test_schemas.py            # Schema tests
├── tests/test_api.py                # API tests
└── tests/conftest.py                # Test configuration

Examples:
├── example_usage.py                 # Usage examples
├── .env.example                     # Configuration template
└── k8s-deployment.yaml              # K8s example

🔑 KEY CONCEPTS
===============

1. RAG (Retrieval-Augmented Generation)
   The system retrieves relevant documents first, then uses them as context
   for generating accurate answers from an LLM.

2. LangGraph
   Workflow orchestration framework that manages the multi-step RAG pipeline
   with state management and error handling.

3. Guardrails
   Security layers that validate inputs, monitor content, and ensure safe outputs.

4. Vector Search
   Semantic search using embeddings to find relevant documents based on meaning,
   not just keywords.

5. Query Routing
   Intelligent classification that directs queries to appropriate handlers
   (retrieval, comparison, escalation, etc.).

❓ COMMON QUESTIONS
==================

Q: Where do I start?
A: Read QUICKSTART.md for 30-second setup with Docker

Q: How do I deploy?
A: Run `docker-compose up -d` or see deploy.sh for custom deployment

Q: How do I use the API?
A: Visit http://localhost:8000/docs for interactive API documentation

Q: What are guardrails?
A: Security features that prevent harmful queries and hallucinations
   See README.md#Guardrails

Q: How do I add custom documents?
A: Use the POST /api/v1/documents endpoint
   See example_usage.py for code examples

Q: Can I customize metadata?
A: Yes! Add custom_fields to document metadata
   See app/schemas/document.py

Q: How do I add new features?
A: See .github/copilot-instructions.md for development workflow

Q: Is this production-ready?
A: Yes! See VERIFICATION.md for completion checklist

⚙️ CONFIGURATION REFERENCE
==========================

Core Settings (in .env):
- OPENAI_API_KEY          Required OpenAI API key
- OPENAI_MODEL            LLM model (default: gpt-4-turbo-preview)
- EMBEDDING_MODEL         Embedding model (default: text-embedding-3-small)
- DEBUG                   Debug mode (default: false)
- LOG_LEVEL               Logging level (default: INFO)

Feature Flags:
- ENABLE_GUARDRAILS       Enable security checks (default: true)
- ENABLE_ROUTING          Enable intelligent routing (default: true)

Performance:
- TEMPERATURE             LLM randomness 0-1 (default: 0.7)
- MAX_RETRIES            LLM call retries (default: 3)
- REQUEST_TIMEOUT        Request timeout seconds (default: 30)

Paths:
- VECTOR_STORE_PATH      Vector store location (default: ./data/vector_store)
- DOCUMENT_STORAGE_PATH  Document storage (default: ./data/documents)

API:
- API_HOST               Server host (default: 0.0.0.0)
- API_PORT               Server port (default: 8000)

🎯 DEPLOYMENT SCENARIOS
======================

Local Development:
→ Follow QUICKSTART.md Option 2
→ Use `python run_dev.py`
→ Auto-reloads on file changes

Docker (Production):
→ Follow QUICKSTART.md Option 1
→ Use `docker-compose up -d`
→ Auto-restarts on failure

Kubernetes (Enterprise):
→ See README.md#Deployment
→ Apply k8s-deployment.yaml
→ Use kubectl commands

🛠️ TROUBLESHOOTING GUIDE
=======================

Problem: API won't start
→ Check OpenAI API key in .env
→ Check port 8000 is available
→ Check Docker container logs

Problem: Rate limit errors
→ Check OpenAI account balance
→ Increase retry delays in .env
→ Contact OpenAI support

Problem: Vector search not working
→ Check Chroma container (docker-compose logs chroma)
→ Ensure documents are indexed
→ Check embeddings are being generated

Problem: Memory errors
→ Increase Docker memory limit
→ Reduce chunk size in settings
→ Process documents in batches

See README.md#Troubleshooting for more solutions

📊 API QUICK REFERENCE
======================

Health Check:
  GET /health

Query Documents:
  POST /api/v1/query
  Body: { "query": "...", "max_results": 5 }

Upload Document:
  POST /api/v1/documents
  Body: { "content": "...", "metadata": {...} }

List Documents:
  GET /api/v1/documents

Get Document:
  GET /api/v1/documents/{id}

Delete Document:
  DELETE /api/v1/documents/{id}

Check Rate Limit:
  GET /api/v1/rate-limit/remaining

Full API documentation: http://localhost:8000/docs

📈 PERFORMANCE METRICS
=====================

Typical Response Times:
- Health check:        <10 ms
- Document upload:     1-5 s
- Document retrieval:  50-200 ms
- LLM generation:      2-8 s
- Total end-to-end:    3-15 s

Optimization Tips:
- Increase chunk size for faster indexing
- Lower temperature for deterministic answers
- Cache embeddings for repeated queries
- Batch document uploads

🔐 SECURITY QUICK TIPS
=====================

✓ Never commit .env files
✓ Use strong API keys
✓ Enable guardrails in production
✓ Rotate secrets regularly
✓ Monitor access logs
✓ Validate all inputs
✓ Keep dependencies updated
✓ Use HTTPS/TLS
✓ Rate limit requests
✓ Regular security audits

📞 SUPPORT RESOURCES
====================

Quick Issues:
1. Check QUICKSTART.md for common commands
2. Check README.md#Troubleshooting for solutions
3. Check logs: `docker-compose logs legal-rag`

Development Issues:
1. Check .github/copilot-instructions.md
2. Review tests in tests/ directory
3. Check example_usage.py for code examples

Deployment Issues:
1. Check docker-compose.yml configuration
2. Check k8s-deployment.yaml for Kubernetes
3. Check deploy.sh for custom deployments

API Issues:
1. Visit http://localhost:8000/docs for interactive docs
2. Check REQUEST_TIMEOUT setting
3. Check OPENAI_API_KEY is valid

🚀 NEXT STEPS
=============

1. Start here → QUICKSTART.md (5 minutes)
2. Then explore → README.md (30 minutes)
3. Try examples → example_usage.py (10 minutes)
4. Deploy → docker-compose up -d (1 minute)
5. Develop → .github/copilot-instructions.md (ongoing)

💡 PRO TIPS
===========

• Use X-User-ID header to track users and rate limits
• Add tags to documents for better filtering
• Use custom_fields for domain-specific metadata
• Monitor DEBUG logs in development
• Test guardrails with intentional attacks
• Use curl/Postman to explore API before integration

✅ VERIFICATION
===============

See VERIFICATION.md for:
- Complete checklist of implemented features
- Project completion status
- Deployment readiness assessment
- Next steps for production

---

Last Updated: February 13, 2024
Version: 1.0.0
Status: Production Ready

For the latest updates, check README.md and VERIFICATION.md
"""
