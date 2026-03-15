"""
Retriever & Context Assembly

Handles:
  - Querying the vector store for relevant chunks
  - Assembling retrieved chunks into a single context string for the LLM
"""

from app.vectorstore import VectorStore


class Retriever:
    """Retrieves and assembles context from the vector store."""

    def __init__(
        self,
        vector_store: VectorStore,
        top_k: int = 5,
        max_context_chars: int = 3000,
    ):
        """
        Args:
            vector_store: VectorStore instance to search.
            top_k: Number of chunks to retrieve per query.
            max_context_chars: Maximum characters in assembled context.
        """
        self.vector_store = vector_store
        self.top_k = top_k
        self.max_context_chars = max_context_chars

    def retrieve(
        self,
        query: str,
        top_k: int | None = None,
        where: dict | None = None,
    ) -> list[dict]:
        """
        Retrieve the most relevant chunks for a query.

        Args:
            query: The search query.
            top_k: Override default top_k.
            where: Optional metadata filter.

        Returns:
            List of result dicts from the vector store.
        """
        k = top_k or self.top_k
        return self.vector_store.search(query=query, top_k=k, where=where)

    def build_context(
        self,
        query: str,
        top_k: int | None = None,
        where: dict | None = None,
    ) -> str:
        """
        Retrieve chunks and assemble them into a single context string.

        Each chunk is prefixed with its source metadata for traceability.
        The total context is capped at max_context_chars.

        Args:
            query: The search query.
            top_k: Override default top_k.
            where: Optional metadata filter.

        Returns:
            Assembled context string.
        """
        results = self.retrieve(query, top_k=top_k, where=where)

        context_parts = []
        total_chars = 0

        for r in results:
            source = r["metadata"].get("source", "unknown")
            page = r["metadata"].get("page", "?")
            header = f"[Source: {source}, Page {page}]"
            chunk_text = f"{header}\n{r['text']}\n"

            if total_chars + len(chunk_text) > self.max_context_chars:
                # Add as much as fits
                remaining = self.max_context_chars - total_chars
                if remaining > 100:  # Only add if there's meaningful space
                    context_parts.append(chunk_text[:remaining] + "...")
                break

            context_parts.append(chunk_text)
            total_chars += len(chunk_text)

        return "\n---\n".join(context_parts)
