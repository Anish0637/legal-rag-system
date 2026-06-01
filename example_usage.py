"""Example usage of Legal RAG System."""
import asyncio
from app.schemas.document import Document, DocumentMetadata, DocumentType
from app.schemas.query import QueryRequest
from app.agents.rag_agent import rag_agent
from app.storage.document_storage import document_storage
from app.retrieval.vector_store import vector_store
from app.utils.helpers import chunk_document


async def example_workflow():
    """Example workflow: upload document and query."""

    # 1. Create a legal document
    print("1. Creating legal document...")
    metadata = DocumentMetadata(
        document_id="DOC-2024-SVC-001",
        title="Software as a Service Agreement",
        document_type=DocumentType.AGREEMENT,
        version="1.0",
        jurisdiction="US-CA",
        department="Legal",
        tags=["saas", "customer", "2024"],
    )

    content = """
    SOFTWARE AS A SERVICE AGREEMENT
    
    This Software as a Service Agreement ("Agreement") is entered into as of the date of 
    acceptance ("Effective Date") by and between Company Inc. ("Provider") and Client Corp ("Client").
    
    1. SERVICE DESCRIPTION
    Provider shall provide Client with access to the Software platform, which includes:
    - Cloud-based data management
    - Real-time analytics
    - User management
    - Integration capabilities
    
    2. DATA PROTECTION AND CONFIDENTIALITY
    Provider shall implement industry-standard security measures to protect Client Data,
    including encryption, access controls, and regular security audits. Client Data shall not
    be disclosed to third parties without prior written consent.
    
    3. INTELLECTUAL PROPERTY
    All intellectual property rights in the Software shall remain the sole and exclusive
    property of Provider. Client is granted a limited, non-exclusive license to use the
    Software during the term of this Agreement.
    
    4. PAYMENT TERMS
    Client shall pay Provider according to the following schedule:
    - Monthly: $5,000
    - Quarterly: $14,000 (5% discount)
    - Annual: $55,000 (10% discount)
    
    5. TERM AND TERMINATION
    This Agreement shall commence on the Effective Date and continue for one (1) year,
    unless earlier terminated. Either party may terminate with 30 days written notice.
    """

    document = Document(content=content, metadata=metadata)

    # 2. Save and index document
    print("2. Saving and indexing document...")
    document_storage.save_document(document)
    chunks = chunk_document(document, chunk_size=500)
    vector_store.add_documents(chunks)
    print(f"   Created {len(chunks)} chunks")

    # 3. Query the system
    print("\n3. Querying the system...")
    queries = [
        "What are the data protection requirements?",
        "What is the payment structure?",
        "What happens if either party wants to terminate?",
        "What intellectual property rights does the client have?",
    ]

    for query in queries:
        print(f"\n   Query: {query}")
        response = await rag_agent.process_query(query)
        print(f"   Route: {response.route}")
        print(f"   Confidence: {response.confidence_score:.2f}")
        print(f"   Answer: {response.answer[:200]}...")
        if response.sources:
            print(f"   Sources: {', '.join(response.sources)}")

    print("\n4. Example workflow complete!")


if __name__ == "__main__":
    # Run async example
    asyncio.run(example_workflow())
