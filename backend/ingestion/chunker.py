"""Text chunking with overlap for document processing."""

import re
import hashlib
import logging
from typing import Optional

from config import get_settings
from models.schemas import TextChunk, DocumentMetadata

logger = logging.getLogger(__name__)
settings = get_settings()


def clean_text(text: str) -> str:
    """Clean and normalize text."""
    # Remove excessive whitespace
    text = re.sub(r'\n{3,}', '\n\n', text)
    text = re.sub(r'[ \t]+', ' ', text)
    # Remove page numbers and headers
    text = re.sub(r'\n\s*\d+\s*\n', '\n', text)
    # Remove very short lines (likely artifacts)
    lines = text.split('\n')
    lines = [l for l in lines if len(l.strip()) > 2 or l.strip() == '']
    return '\n'.join(lines).strip()


def split_into_sentences(text: str) -> list[str]:
    """Split text into sentences."""
    # Russian and English sentence splitting
    sentences = re.split(r'(?<=[.!?])\s+(?=[А-ЯA-Z])', text)
    return [s.strip() for s in sentences if s.strip()]


def chunk_text(
    text: str,
    doc_id: str,
    metadata: DocumentMetadata,
    chunk_size: int = None,
    chunk_overlap: int = None,
) -> list[TextChunk]:
    """Split text into overlapping chunks."""
    chunk_size = chunk_size or settings.CHUNK_SIZE
    chunk_overlap = chunk_overlap or settings.CHUNK_OVERLAP

    text = clean_text(text)
    if not text:
        return []

    chunks = []
    # Split by paragraphs first
    paragraphs = text.split('\n\n')

    current_chunk = ""
    chunk_index = 0
    current_page = 1

    for para in paragraphs:
        para = para.strip()
        if not para:
            continue

        # Estimate page number (rough approximation)
        if '\f' in para:  # Form feed = page break
            current_page += 1
            para = para.replace('\f', '')

        # If adding this paragraph would exceed chunk_size
        if len(current_chunk) + len(para) + 1 > chunk_size and current_chunk:
            # Save current chunk
            chunk_id = f"{doc_id}_{chunk_index}"
            chunks.append(TextChunk(
                doc_id=doc_id,
                chunk_id=chunk_id,
                text=current_chunk.strip(),
                page_number=current_page,
                chunk_index=chunk_index,
                metadata=metadata,
            ))
            chunk_index += 1

            # Start new chunk with overlap
            # Take last chunk_overlap characters from current chunk
            overlap_text = current_chunk[-chunk_overlap:] if len(current_chunk) > chunk_overlap else current_chunk
            # Find a good break point in the overlap
            last_sentence = overlap_text.rfind('. ')
            if last_sentence > 0:
                overlap_text = overlap_text[last_sentence + 2:]
            current_chunk = overlap_text + "\n\n" + para
        else:
            if current_chunk:
                current_chunk += "\n\n" + para
            else:
                current_chunk = para

    # Don't forget the last chunk
    if current_chunk.strip():
        chunk_id = f"{doc_id}_{chunk_index}"
        chunks.append(TextChunk(
            doc_id=doc_id,
            chunk_id=chunk_id,
            text=current_chunk.strip(),
            page_number=current_page,
            chunk_index=chunk_index,
            metadata=metadata,
        ))

    logger.info(f"Created {len(chunks)} chunks from document {metadata.filename}")
    return chunks
