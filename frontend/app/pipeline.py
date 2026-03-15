"""
End-to-End Pipeline Orchestration

Ties together: PDF ingestion → embedding → storage → retrieval → LLM generation.
"""

from pathlib import Path

from rich.console import Console

from app.ingest import ingest_pdf
from app.embeddings import EmbeddingModel
from app.vectorstore import VectorStore
from app.retriever import Retriever
from app.llm import LocalLLM
from app import prompts

console = Console()


class RAGPipeline:
    """End-to-end RAG pipeline for document-based educational tasks."""

    def __init__(
        self,
        model_path: str,
        persist_dir: str = "./db",
        collection_name: str = "documents",
        embedding_model_name: str = "all-MiniLM-L6-v2",
        n_ctx: int = 4096,
        n_gpu_layers: int = 0,
        top_k: int = 15,
        max_context_chars: int = 12000,
    ):
        """
        Initialize the full RAG pipeline.

        Args:
            model_path: Path to the GGUF LLM file.
            persist_dir: ChromaDB persistence directory.
            collection_name: ChromaDB collection name.
            embedding_model_name: Sentence-transformers model ID.
            n_ctx: LLM context window size.
            n_gpu_layers: GPU layers for LLM inference.
            top_k: Number of chunks to retrieve per query.
            max_context_chars: Max characters in assembled context.
        """
        console.print("[bold blue]Initializing RAG Pipeline...[/bold blue]")

        # Embedding model (shared between vector store and retriever)
        self.embedding_model = EmbeddingModel(embedding_model_name)
        console.print(f"  > Embedding model: {embedding_model_name}")

        # Vector store
        self.vector_store = VectorStore(
            persist_dir=persist_dir,
            collection_name=collection_name,
            embedding_model=self.embedding_model,
        )
        console.print(f"  > Vector store: {persist_dir} ({self.vector_store.count()} chunks)")

        # Retriever
        self.retriever = Retriever(
            vector_store=self.vector_store,
            top_k=top_k,
            max_context_chars=max_context_chars,
        )
        console.print(f"  > Retriever: top_k={top_k}")

        # LLM
        self.llm = LocalLLM(
            model_path=model_path  # passed to Ollama as model name
        )
        console.print(f"  > LLM backend: Ollama ({model_path})")
        console.print("[bold green]Pipeline ready![/bold green]\n")

    # ── Ingestion ──────────────────────────────────────────────

    def ingest(
        self,
        pdf_path: str,
        parser: str = "pymupdf",
        chunk_size: int = 512,
        chunk_overlap: int = 50,
    ) -> int:
        """
        Ingest a PDF into the vector store.

        Args:
            pdf_path: Path to the PDF file.
            parser: 'pymupdf' or 'pdfplumber'.
            chunk_size: Chunk size in characters.
            chunk_overlap: Overlap between chunks.

        Returns:
            Number of chunks added.
        """
        console.print(f"[bold]Ingesting:[/bold] {pdf_path}")

        chunks = ingest_pdf(
            pdf_path=pdf_path,
            parser=parser,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )
        console.print(f"  > {len(chunks)} chunks extracted")

        count = self.vector_store.add_chunks(chunks)
        console.print(f"  > {count} chunks stored in vector DB")
        console.print(f"  > Total chunks in DB: {self.vector_store.count()}\n")
        return count

    # ── Generation Tasks ───────────────────────────────────────

    def summarize(
        self,
        query: str = "Summarize the key topics in this document",
        detail_level: str = "concise",
    ) -> str:
        """
        Generate a summary of document content relevant to the query.

        Args:
            query: Search query to find relevant content.
            detail_level: 'concise' or 'detailed'.

        Returns:
            Generated summary string.
        """
        context = self.retriever.build_context(query)
        messages = prompts.summary_prompt(context, detail_level=detail_level)
        return self.llm.chat(messages)

    def generate_quiz(
        self,
        topic: str = "the main topics in this document",
        num_questions: int = 5,
    ) -> str:
        """
        Generate quiz questions from document content.

        Args:
            topic: Topic to focus the quiz on.
            num_questions: Number of questions to generate.

        Returns:
            Generated quiz as a JSON string.
        """
        context = self.retriever.build_context(topic)
        messages = prompts.quiz_prompt(context, num_questions=num_questions)
        return self.llm.chat(messages, max_tokens=2048)

    def ask(self, question: str) -> str:
        """
        Answer a question using retrieved document context.

        Args:
            question: The user's question.

        Returns:
            Generated answer string.
        """
        context = self.retriever.build_context(question)
        messages = prompts.qa_prompt(context, question)
        return self.llm.chat(messages)
