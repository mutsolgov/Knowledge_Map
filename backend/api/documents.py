"""Document management API endpoints."""

import os
import asyncio
import logging
from fastapi import APIRouter, BackgroundTasks, Query

from config import get_settings
from ingestion.parser import get_supported_files
from ingestion.pipeline import (
    process_all_documents, process_single_document,
    process_category, get_processing_status,
)
from models.schemas import ProcessingStatus

logger = logging.getLogger(__name__)
settings = get_settings()
router = APIRouter(prefix="/api/documents", tags=["Documents"])


@router.get("/list")
async def list_documents(
    category: str = Query(None, description="Filter by category"),
    limit: int = Query(100, description="Max results"),
    offset: int = Query(0, description="Offset for pagination"),
):
    """List available documents in the source directory."""
    directory = settings.DOCUMENTS_PATH
    files = get_supported_files(directory)

    if category:
        files = [f for f in files if category.lower() in f.lower()]

    total = len(files)
    files = files[offset:offset + limit]

    return {
        "total": total,
        "offset": offset,
        "limit": limit,
        "files": [
            {
                "filename": os.path.basename(f),
                "filepath": f,
                "size": os.path.getsize(f) if os.path.exists(f) else 0,
                "category": _get_category(f),
            }
            for f in files
        ],
    }


@router.post("/process/all")
async def start_processing(
    background_tasks: BackgroundTasks,
    max_files: int = Query(None, description="Max files to process"),
):
    """Start processing all documents."""
    status = get_processing_status()
    if status.status == "processing":
        return {"message": "Processing already in progress", "status": status.model_dump()}

    background_tasks.add_task(
        process_all_documents,
        max_files=max_files,
        priority_categories=["Обзоры", "Статьи", "Доклады"],
    )

    return {"message": "Processing started", "status": "processing"}


@router.post("/process/category/{category}")
async def start_category_processing(
    category: str,
    background_tasks: BackgroundTasks,
    max_files: int = Query(None, description="Max files to process"),
):
    """Start processing documents from a specific category."""
    background_tasks.add_task(process_category, category, max_files)
    return {"message": f"Processing category '{category}' started"}


@router.post("/process/single")
async def process_single(filepath: str):
    """Process a single document."""
    if not os.path.exists(filepath):
        return {"error": f"File not found: {filepath}"}

    result = await process_single_document(filepath)
    return result


@router.get("/status")
async def processing_status():
    """Get current processing status."""
    status = get_processing_status()
    return status.model_dump()


@router.get("/categories")
async def list_categories():
    """List available document categories."""
    directory = settings.DOCUMENTS_PATH
    categories = {}

    if os.path.isdir(directory):
        for item in os.listdir(directory):
            item_path = os.path.join(directory, item)
            if os.path.isdir(item_path):
                files = get_supported_files(item_path)
                categories[item] = len(files)

    return {"categories": categories}


def _get_category(filepath: str) -> str:
    """Extract category from file path."""
    parts = filepath.split(os.sep)
    for known in ["Обзоры", "Статьи", "Доклады", "Материалы конференций", "Журналы"]:
        if known in parts:
            return known
    return "Другое"
