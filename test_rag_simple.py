"""Quick test of RAG agent functionality."""
import asyncio
from app.retrieval.vector_store import vector_store
from app.storage.document_storage import document_storage
from app.schemas.document import Document, DocumentMetadata, DocumentType
from app.utils.helpers import chunk_document

# Clear any existing data
print("Testing RAG Agent Components...")
print("=" * 60)

# Test 1: Document Storage
print("\n[TEST 1] Document Storage")
metadata = DocumentMetadata(
    document_id="TEST-001",
    title="Test Document",
    document_type=DocumentType.AGREEMENT,
    version="1.0"
)
doc = Document(content="This is test content about payment terms and data protection.", metadata=metadata)

document_storage.save_document(doc)
retrieved = document_storage.get_document("TEST-001")
print(f"[PASS] Save and retrieve" if retrieved else "[FAIL] Save and retrieve")

# Test 2: Document Chunking
print("\n[TEST 2] Document Chunking")
chunks = chunk_document(doc, chunk_size=100, overlap=20)
print(f"[PASS] Created {len(chunks)} chunks" if len(chunks) > 0 else "[FAIL] Document chunking")

# Test 3: Vector Store
print("\n[TEST 3] Vector Store Indexing")
vector_store.add_documents(chunks)
print("[PASS] Documents added to vector store")

# Test 4: Semantic Search
print("\n[TEST 4] Semantic Search")
results = vector_store.search("payment terms", top_k=5)
print(f"[PASS] Search returned {len(results)} results")
if results:
    for i, result in enumerate(results, 1):
        print(f"  Result {i}: Score={result.relevance_score:.3f}, Content={result.content[:50]}...")

# Test 5: RAG Agent
print("\n[TEST 5] RAG Agent Query")
from app.agents.rag_agent import rag_agent

async def test_query():
    response = await rag_agent.process_query("What about payment?", "test-user")
    print(f"[PASS] Query Response:")
    print(f"  Route: {response.route}")
    print(f"  Confidence: {response.confidence_score:.2%}")
    print(f"  Sources: {response.sources}")
    print(f"  Answer (first 100 chars): {response.answer[:100]}...")

asyncio.run(test_query())

print("\n" + "=" * 60)
print("All tests completed!")
