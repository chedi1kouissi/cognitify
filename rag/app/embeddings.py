"""
Embedding Model Wrapper

Wraps sentence-transformers to produce vector embeddings for text chunks.
Default model: all-MiniLM-L6-v2 (384 dimensions, ~80MB).
"""

from sentence_transformers import SentenceTransformer


class EmbeddingModel:
    """Thin wrapper around a sentence-transformers model."""

    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        """
        Args:
            model_name: HuggingFace model ID for sentence-transformers.
        """
        self.model_name = model_name
        self.model = SentenceTransformer(model_name)

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """
        Embed a list of text strings.

        Args:
            texts: List of strings to embed.

        Returns:
            List of embedding vectors (list of floats).
        """
        embeddings = self.model.encode(texts, show_progress_bar=True)
        return embeddings.tolist()

    def embed_query(self, query: str) -> list[float]:
        """
        Embed a single query string.

        Args:
            query: The search query.

        Returns:
            Single embedding vector.
        """
        embedding = self.model.encode([query])
        return embedding[0].tolist()

    @property
    def dimension(self) -> int:
        """Return the embedding dimensionality."""
        return self.model.get_sentence_embedding_dimension()
