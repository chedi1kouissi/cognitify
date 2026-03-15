"""
NotebookLM Clone — CLI Entry Point

Usage:
  python main.py ingest <pdf_path>                    Ingest a PDF into the RAG store
  python main.py summarize [--query Q] [--detail D]   Summarize document content
  python main.py quiz [--topic T] [--num N]           Generate quiz questions
  python main.py ask <question>                        Ask a question
"""

import argparse
import json
import sys

from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown

from app.pipeline import RAGPipeline

console = Console()

# ── Default config ─────────────────────────────────────────
DEFAULT_MODEL_PATH = "gemma3:4b"
DEFAULT_DB_DIR = "./db"
DEFAULT_COLLECTION = "documents"


def get_pipeline(args) -> RAGPipeline:
    """Initialize the RAG pipeline with CLI args."""
    return RAGPipeline(
        model_path=args.model or DEFAULT_MODEL_PATH,
        persist_dir=args.db or DEFAULT_DB_DIR,
        collection_name=DEFAULT_COLLECTION,
    )


def cmd_ingest(args):
    """Ingest a PDF document."""
    pipeline = get_pipeline(args)
    count = pipeline.ingest(
        pdf_path=args.pdf,
        parser=args.parser,
        chunk_size=args.chunk_size,
        chunk_overlap=args.chunk_overlap,
    )
    console.print(f"\n[bold green]Successfully ingested {count} chunks[/bold green]")


def cmd_summarize(args):
    """Generate a summary."""
    pipeline = get_pipeline(args)
    summary = pipeline.summarize(
        query=args.query,
        detail_level=args.detail,
    )
    console.print(Panel(Markdown(summary), title="Summary", border_style="blue"))


def cmd_quiz(args):
    """Generate quiz questions."""
    pipeline = get_pipeline(args)
    quiz_text = pipeline.generate_quiz(
        topic=args.topic,
        num_questions=args.num,
    )

    # Try to parse and pretty-print as JSON
    try:
        quiz_data = json.loads(quiz_text)
        for i, q in enumerate(quiz_data, 1):
            console.print(f"\n[bold cyan]Q{i}:[/bold cyan] {q['question']}")
            for opt in q["options"]:
                console.print(f"   {opt}")
            console.print(f"   [bold green]Answer: {q['answer']}[/bold green]")
            if q.get("explanation"):
                console.print(f"   [dim]{q['explanation']}[/dim]")
    except (json.JSONDecodeError, KeyError):
        # If JSON parsing fails, just print raw output
        console.print(Panel(quiz_text, title="Quiz", border_style="cyan"))


def cmd_ask(args):
    """Answer a question."""
    pipeline = get_pipeline(args)
    answer = pipeline.ask(args.question)
    console.print(Panel(Markdown(answer), title="Answer", border_style="green"))


def main():
    parser = argparse.ArgumentParser(
        description="NotebookLM Clone — RAG Pipeline CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    # Global options
    parser.add_argument("--model", type=str, default=None, help="Name of the Ollama model (e.g., gemma:2b)")
    parser.add_argument("--db", type=str, default=None, help="ChromaDB directory")

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # ── ingest ──
    p_ingest = subparsers.add_parser("ingest", help="Ingest a PDF document")
    p_ingest.add_argument("pdf", type=str, help="Path to the PDF file")
    p_ingest.add_argument("--parser", choices=["pymupdf", "pdfplumber"], default="pymupdf")
    p_ingest.add_argument("--chunk-size", type=int, default=512)
    p_ingest.add_argument("--chunk-overlap", type=int, default=50)

    # ── summarize ──
    p_summary = subparsers.add_parser("summarize", help="Summarize document content")
    p_summary.add_argument("--query", type=str, default="Summarize the key topics in this document")
    p_summary.add_argument("--detail", choices=["concise", "detailed"], default="concise")

    # ── quiz ──
    p_quiz = subparsers.add_parser("quiz", help="Generate quiz questions")
    p_quiz.add_argument("--topic", type=str, default="the main topics in this document")
    p_quiz.add_argument("--num", type=int, default=5)

    # ── ask ──
    p_ask = subparsers.add_parser("ask", help="Ask a question about the documents")
    p_ask.add_argument("question", type=str, help="Your question")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    commands = {
        "ingest": cmd_ingest,
        "summarize": cmd_summarize,
        "quiz": cmd_quiz,
        "ask": cmd_ask,
    }
    commands[args.command](args)


if __name__ == "__main__":
    main()
