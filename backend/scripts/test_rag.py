import sys
import os
from pathlib import Path

# Add backend directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

try:
    from services.rag_service import RAGService
    
    print("Attempting to initialize RAGService...")
    rag = RAGService()
    print("RAGService initialized successfully.")
    
    # Try inserting a document
    print("\nAttempting to insert a document...")
    success = rag.insert_document(
        document_id="test_doc",
        content="This is a test document about mental health.",
        metadata={"category": "test"}
    )
    print(f"Insert result: {success}")
    
except Exception as e:
    import traceback
    print(f"\nERROR OCCURRED:\n{type(e).__name__}: {str(e)}")
    traceback.print_exc()
