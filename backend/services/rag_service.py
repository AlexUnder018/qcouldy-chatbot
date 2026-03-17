"""RAG service using RAGLite for document retrieval."""

import logging
from pathlib import Path
from typing import List, Optional

from raglite import RAGLiteConfig, insert_document, retrieve_chunks, retrieve_rag_context
from core.config import settings

logger = logging.getLogger(__name__)


class RAGService:
    """Service for RAG operations using RAGLite."""

    def __init__(self):
        """Initialize RAGLite with configuration."""
        self.db_path = Path(settings.RAGLITE_DB_PATH)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        # Configure RAGLite
        self.config = RAGLiteConfig(
            db_url=f"sqlite:///{self.db_path}",
            embedder=settings.RAGLITE_EMBEDDING_MODEL,
            chunk_max_size=settings.RAGLITE_CHUNK_SIZE,
        )

        logger.info(f"RAGLite initialized with db at {self.db_path}")

    def insert_document(
        self,
        document_id: str,
        content: str,
        metadata: Optional[dict] = None,
    ) -> bool:
        """Insert a document into RAGLite.

        Args:
            document_id: Unique identifier for the document
            content: Document content
            metadata: Optional metadata dict

        Returns:
            True if successful, False otherwise
        """
        try:
            insert_document(
                config=self.config,
                document_id=document_id,
                document_body=content,
                document_metadata=metadata or {},
            )
            logger.info(f"Inserted document {document_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to insert document {document_id}: {e}")
            return False

    def retrieve_context(
        self,
        query: str,
        top_k: Optional[int] = None,
    ) -> str:
        """Retrieve relevant context for a query.

        Args:
            query: User query
            top_k: Number of chunks to retrieve (defaults to config value)

        Returns:
            Formatted context string
        """
        try:
            k = top_k or settings.RAGLITE_TOP_K

            # Retrieve RAG context
            context = retrieve_rag_context(
                config=self.config,
                query=query,
                num_chunks=k,
            )

            if context:
                logger.info(f"Retrieved context for query: '{query[:50]}...' ({len(context)} chars)")
                return context
            else:
                logger.info(f"No context found for query: '{query[:50]}...'")
                return ""

        except Exception as e:
            logger.error(f"Failed to retrieve context: {e}")
            return ""

    def retrieve_chunks(
        self,
        query: str,
        top_k: Optional[int] = None,
    ) -> List[dict]:
        """Retrieve relevant chunks for a query.

        Args:
            query: User query
            top_k: Number of chunks to retrieve (defaults to config value)

        Returns:
            List of chunk dicts with content and metadata
        """
        try:
            k = top_k or settings.RAGLITE_TOP_K

            # Retrieve chunks
            chunks = retrieve_chunks(
                config=self.config,
                query=query,
                num_chunks=k,
            )

            if chunks:
                logger.info(f"Retrieved {len(chunks)} chunks for query: '{query[:50]}...'")
                return [
                    {
                        "content": chunk.chunk_body,
                        "metadata": chunk.document_metadata,
                        "score": chunk.score if hasattr(chunk, "score") else None,
                    }
                    for chunk in chunks
                ]
            else:
                logger.info(f"No chunks found for query: '{query[:50]}...'")
                return []

        except Exception as e:
            logger.error(f"Failed to retrieve chunks: {e}")
            return []

    def search(self, query: str, limit: int = 3) -> str:
        """Search for relevant context (convenience method).

        Args:
            query: User query
            limit: Maximum number of results

        Returns:
            Formatted context string
        """
        return self.retrieve_context(query, top_k=limit)
