"""Simple demo of the Legal RAG Agent."""
import asyncio
from app.schemas.document import Document, DocumentMetadata, DocumentType
from app.storage.document_storage import document_storage
from app.retrieval.vector_store import vector_store
from app.utils.helpers import chunk_document
from app.agents.rag_agent import rag_agent


async def main():
    """Run a simple demo."""
    print("="*60)
    print("Legal RAG Agent - Demonstration")
    print("="*60)

    # Sample legal document
    legal_text = """
    SERVICE AGREEMENT

    This Software as a Service Agreement is entered into between Provider Inc.
    and Client Corp.

    1. DATA PROTECTION AND CONFIDENTIALITY
    Provider commits to implementing industry-standard security measures including
    256-bit encryption, multi-factor authentication, and regular security audits.
    All client data will be encrypted both at rest and in transit. Client data
    will never be shared with third parties without explicit written consent.

    2. PAYMENT TERMS
    Client shall pay Provider $5,000 per month for access to the platform.
    Quarterly payments are $14,000 (5% discount). Annual payments are $55,000 (10% discount).
    Payment is due within 30 days of invoice date.

    3. SERVICE AVAILABILITY
    Provider guarantees 99.9% uptime during business hours. Maintenance windows
    are scheduled during non-business hours. Provider will provide 24/7 support
    for critical issues.

    4. INTELLECTUAL PROPERTY
    All intellectual property rights in the software remain with Provider.
    Client receives a limited, non-exclusive, non-transferable license to use
    the software for the duration of this agreement.

    5. TERM AND TERMINATION
    This agreement begins on the effective date and continues for one year.
    Either party may terminate with 30 days written notice. Upon termination,
    Provider will return or destroy all client data within 30 days.

    6. LIABILITY LIMITATIONS
    Provider's total liability shall not exceed the fees paid in the preceding
    12 months. Provider is not liable for indirect, incidental, or consequential damages.

    7. DISPUTE RESOLUTION
    Any disputes shall first be addressed through good faith negotiation.
    If negotiation fails, disputes shall be resolved through binding arbitration
    in accordance with the rules of the American Arbitration Association.
    """

    # Create document
    print("\n1. Creating and indexing legal document...")
    metadata = DocumentMetadata(
        document_id="SVC-AGREEMENT-2024",
        title="SaaS Service Agreement",
        document_type=DocumentType.AGREEMENT,
        version="1.0",
        jurisdiction="US-CA",
        department="Legal",
        tags=["saas", "agreement", "services"],
    )

    document = Document(content=legal_text, metadata=metadata)

    # Save to storage
    document_storage.save_document(document)

    # Chunk and index
    chunks = chunk_document(document, chunk_size=400, overlap=100)
    print(f"   Created {len(chunks)} chunks")

    # Add to vector store
    vector_store.add_documents(chunks)
    print("   [OK] Document indexed in vector store")

    # Query examples
    print("\n2. Querying the RAG system...\n")

    queries = [
        "How much does the service cost?",
        "What security measures are in place?",
        "How can the agreement be terminated?",
        "What is the uptime guarantee?",
        "What happens to my data after termination?",
    ]

    for i, query in enumerate(queries, 1):
        print(f"   Query {i}: {query}")
        response = await rag_agent.process_query(query, user_id="demo-user")

        print(f"   Route: {response.route}")
        print(f"   Confidence: {response.confidence_score:.2%}")
        print(f"   Sources: {', '.join(response.sources) if response.sources else 'None'}")

        # Show answer (truncated)
        answer_preview = response.answer[:200] + "..." if len(response.answer) > 200 else response.answer
        print(f"   Answer: {answer_preview}\n")

    print("="*60)
    print("Demo completed successfully!")
    print("="*60)


if __name__ == "__main__":
    asyncio.run(main())
