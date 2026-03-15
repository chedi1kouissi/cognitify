"""
Vector Store Operations (ChromaDB)

Handles:
  - Collection creation / loading
  - Adding chunks with embeddings and metadata
  - Similarity search
"""

from pathlib import Path

import chromadb
from chromadb.config import Settings

from app.embeddings import EmbeddingModel
from app.ingest import TextChunk


class VectorStore:
    """ChromaDB-backed vector store for document chunks."""

    def __init__(
        self,
        persist_dir: str = "./db",
        collection_name: str = "documents",
        embedding_model: EmbeddingModel | None = None,
    ):
        """
        Args:
            persist_dir: Directory for ChromaDB persistence.
            collection_name: Name of the ChromaDB collection.
            embedding_model: EmbeddingModel instance (created if not provided).
        """
        self.persist_dir = Path(persist_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)

        self.client = chromadb.PersistentClient(path=str(self.persist_dir))
        self.collection = self.client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"},
        )
        self.embedding_model = embedding_model or EmbeddingModel()

    def add_chunks(self, chunks: list[TextChunk]) -> int:
        """
        Embed and store a list of TextChunks.

        Args:
            chunks: List of TextChunk objects to store.

        Returns:
            Number of chunks added.
        """
        if not chunks:
            return 0

        texts = [c.text for c in chunks]
        metadatas = [c.metadata for c in chunks]
        embeddings = self.embedding_model.embed_texts(texts)

        # Generate unique IDs based on source + page + chunk_index
        ids = [
            f"{m.get('source', 'unknown')}__p{m.get('page', 0)}__c{m.get('chunk_index', i)}"
            for i, m in enumerate(metadatas)
        ]

        self.collection.add(
            ids=ids,
            embeddings=embeddings,
            documents=texts,
            metadatas=metadatas,
        )
        return len(chunks)

    def search(
        self,
        query: str,
        top_k: int = 5,
        where: dict | None = None,
    ) -> list[dict]:
        """
        Similarity search for a query.

        Args:
            query: The search query string.
            top_k: Number of results to return.
            where: Optional ChromaDB metadata filter dict.

        Returns:
            List of result dicts with 'text', 'metadata', and 'distance' keys.
        """
        query_embedding = self.embedding_model.embed_query(query)

        kwargs = {
            "query_embeddings": [query_embedding],
            "n_results": top_k,
        }
        if where:
            kwargs["where"] = where

        results = self.collection.query(**kwargs)

        output = []
        for i in range(len(results["ids"][0])):
            output.append({
                "text": results["documents"][0][i],
                "metadata": results["metadatas"][0][i],
                "distance": results["distances"][0][i],
            })
        return output

    def count(self) -> int:
        """Return the number of documents in the collection."""
        return self.collection.count()

    def delete_collection(self):
        """Delete the current collection."""
        self.client.delete_collection(self.collection.name)
