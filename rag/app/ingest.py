"""
PDF Ingestion & Text Chunking Module

Handles:
  - PDF parsing via PyMuPDF (with pdfplumber fallback)
  - Recursive text chunking with metadata
"""

import os
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional

import pymupdf as fitz  # PyMuPDF
import pdfplumber
from langchain_text_splitters import RecursiveCharacterTextSplitter


@dataclass
class TextChunk:
    """A chunk of text with metadata for traceability."""
    text: str
    metadata: dict = field(default_factory=dict)


def parse_pdf_pymupdf(pdf_path: str) -> list[dict]:
    """
    Parse a PDF using PyMuPDF. Returns a list of dicts with keys:
      - text: extracted text
      - page: 1-indexed page number
      - source: filename
    """
    pdf_path = Path(pdf_path)
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    doc = fitz.open(str(pdf_path))
    pages = []
    for page_num, page in enumerate(doc, start=1):
        text = page.get_text("text")
        if text.strip():
            pages.append({
                "text": text,
                "page": page_num,
                "source": pdf_path.name,
            })
    doc.close()
    return pages


def parse_pdf_pdfplumber(pdf_path: str) -> list[dict]:
    """
    Fallback parser using pdfplumber — better for table-heavy PDFs.
    Same return format as parse_pdf_pymupdf.
    """
    pdf_path = Path(pdf_path)
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    pages = []
    with pdfplumber.open(str(pdf_path)) as pdf:
        for page_num, page in enumerate(pdf.pages, start=1):
            text = page.extract_text() or ""
            if text.strip():
                pages.append({
                    "text": text,
                    "page": page_num,
                    "source": pdf_path.name,
                })
    return pages


def parse_pdf(pdf_path: str, parser: str = "pymupdf") -> list[dict]:
    """
    Parse a PDF file into a list of page-level text dicts.

    Args:
        pdf_path: Path to the PDF file.
        parser: 'pymupdf' (default) or 'pdfplumber'.

    Returns:
        List of dicts with 'text', 'page', and 'source' keys.
    """
    if parser == "pdfplumber":
        return parse_pdf_pdfplumber(pdf_path)
    return parse_pdf_pymupdf(pdf_path)


def chunk_pages(
    pages: list[dict],
    chunk_size: int = 512,
    chunk_overlap: int = 50,
) -> list[TextChunk]:
    """
    Split parsed pages into smaller, overlapping chunks with metadata.

    Args:
        pages: Output from parse_pdf().
        chunk_size: Target chunk size in characters.
        chunk_overlap: Overlap between adjacent chunks in characters.

    Returns:
        List of TextChunk objects.
    """
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
        length_function=len,
    )

    chunks: list[TextChunk] = []
    for page in pages:
        splits = splitter.split_text(page["text"])
        for idx, split_text in enumerate(splits):
            chunks.append(TextChunk(
                text=split_text,
                metadata={
                    "source": page["source"],
                    "page": page["page"],
                    "chunk_index": idx,
                },
            ))

    return chunks


def ingest_pdf(
    pdf_path: str,
    parser: str = "pymupdf",
    chunk_size: int = 512,
    chunk_overlap: int = 50,
) -> list[TextChunk]:
    """
    Full ingestion pipeline: PDF → pages → chunks.

    Args:
        pdf_path: Path to the PDF file.
        parser: 'pymupdf' or 'pdfplumber'.
        chunk_size: Target chunk size in characters.
        chunk_overlap: Overlap between adjacent chunks.

    Returns:
        List of TextChunk objects ready for embedding.
    """
    pages = parse_pdf(pdf_path, parser=parser)
    return chunk_pages(pages, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
