"""Batch processing pipeline — processes all documents end-to-end."""

import os
import logging
import asyncio
import time
from datetime import datetime
from typing import Optional

from config import get_settings
from models.schemas import ProcessingStatus, DocumentMetadata, TextChunk
from ingestion.parser import parse_document, get_supported_files, generate_doc_id
from ingestion.chunker import chunk_text
from nlp.entity_extractor import extract_entities_from_chunk
from nlp.yandex_api import get_embedding
from knowledge_graph.graph_builder import (
    store_publication, store_chunk, store_extraction_result, store_expert_authors,
)
from search.semantic_search import add_chunk_to_index

logger = logging.getLogger(__name__)
settings = get_settings()

# Global processing status
_status = ProcessingStatus()


def get_processing_status() -> ProcessingStatus:
    """Get current processing status."""
    return _status


async def process_single_document(filepath: str) -> dict:
    """Process a single document through the full pipeline.
    
    Returns:
        dict with processing results
    """
    filename = os.path.basename(filepath)
    doc_id = generate_doc_id(filepath)
    result = {
        "doc_id": doc_id,
        "filename": filename,
        "chunks": 0,
        "entities": 0,
        "relations": 0,
        "status": "success",
        "error": None,
    }

    try:
        # Step 1: Parse document
        text, metadata = parse_document(filepath)
        if not text or len(text.strip()) < 100:
            result["status"] = "skipped"
            result["error"] = "Insufficient text extracted"
            logger.warning(f"Skipped {filename}: insufficient text")
            return result

        # Step 2: Store publication node in Neo4j
        store_publication(doc_id, metadata)

        # Step 3: Store expert authors
        if metadata.authors:
            store_expert_authors(metadata.authors, doc_id)

        # Step 4: Chunk text
        chunks = chunk_text(text, doc_id, metadata)
        result["chunks"] = len(chunks)

        total_entities = 0
        total_relations = 0

        # Step 5: Process each chunk
        for i, chunk in enumerate(chunks):
            try:
                # Store chunk in Neo4j
                store_chunk(chunk)

                # Extract entities (use lite model for speed on non-first chunks)
                use_lite = i > 0  # Use full model for first chunk, lite for rest
                extraction = await extract_entities_from_chunk(
                    chunk.text, doc_id, use_lite=use_lite
                )

                if extraction.entities or extraction.relations:
                    store_extraction_result(extraction, doc_id)
                    total_entities += len(extraction.entities)
                    total_relations += len(extraction.relations)

                # Get embedding and store in ChromaDB
                embedding = await get_embedding(chunk.text, model_type="doc")
                if embedding:
                    add_chunk_to_index(chunk, embedding)

            except Exception as e:
                logger.error(f"Error processing chunk {i} of {filename}: {e}")
                continue

        result["entities"] = total_entities
        result["relations"] = total_relations
        logger.info(
            f"Processed {filename}: {len(chunks)} chunks, "
            f"{total_entities} entities, {total_relations} relations"
        )

    except Exception as e:
        result["status"] = "error"
        result["error"] = str(e)
        logger.error(f"Error processing {filename}: {e}")

    return result


async def process_all_documents(
    directory: str = None,
    max_files: int = None,
    priority_categories: list[str] = None,
):
    """Process all documents in the specified directory.
    
    Args:
        directory: Path to documents directory
        max_files: Maximum number of files to process
        priority_categories: Process these categories first
    """
    global _status

    directory = directory or settings.DOCUMENTS_PATH
    _status = ProcessingStatus(
        status="processing",
        started_at=datetime.now(),
    )

    try:
        # Get all supported files
        all_files = get_supported_files(directory)
        
        if not all_files:
            _status.status = "error"
            _status.errors.append(f"No supported files found in {directory}")
            return

        # Prioritize by category
        if priority_categories:
            prioritized = []
            remaining = []
            for f in all_files:
                is_priority = any(cat.lower() in f.lower() for cat in priority_categories)
                if is_priority:
                    prioritized.append(f)
                else:
                    remaining.append(f)
            all_files = prioritized + remaining

        # Apply max_files limit
        if max_files:
            all_files = all_files[:max_files]

        _status.total_files = len(all_files)
        logger.info(f"Starting batch processing of {len(all_files)} files")

        for i, filepath in enumerate(all_files):
            _status.current_file = os.path.basename(filepath)
            _status.processed_files = i

            try:
                result = await process_single_document(filepath)
                if result["status"] == "error":
                    _status.failed_files += 1
                    _status.errors.append(f"{result['filename']}: {result['error']}")
            except Exception as e:
                _status.failed_files += 1
                _status.errors.append(f"{os.path.basename(filepath)}: {str(e)}")
                logger.error(f"Failed to process {filepath}: {e}")

            # Brief pause between documents to avoid API rate limits
            await asyncio.sleep(0.2)

        _status.processed_files = len(all_files)
        _status.status = "completed"
        _status.completed_at = datetime.now()
        logger.info(
            f"Batch processing completed: {_status.processed_files} processed, "
            f"{_status.failed_files} failed"
        )

    except Exception as e:
        _status.status = "error"
        _status.errors.append(str(e))
        logger.error(f"Batch processing failed: {e}")


async def process_category(category: str, max_files: int = None):
    """Process documents from a specific category.
    
    Args:
        category: Category name (Обзоры, Статьи, etc.)
        max_files: Maximum number of files to process
    """
    directory = settings.DOCUMENTS_PATH
    # Find subdirectory matching category
    category_path = os.path.join(directory, category)
    if os.path.isdir(category_path):
        await process_all_documents(category_path, max_files=max_files)
    else:
        # Search for matching subdirectory
        for root, dirs, _ in os.walk(directory):
            for d in dirs:
                if category.lower() in d.lower():
                    await process_all_documents(
                        os.path.join(root, d), max_files=max_files
                    )
                    return
        logger.warning(f"Category directory not found: {category}")
