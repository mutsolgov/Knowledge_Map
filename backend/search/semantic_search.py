"""Semantic search using ChromaDB with Yandex Embeddings."""

import logging
from typing import Optional

import chromadb
from chromadb.config import Settings as ChromaSettings

from config import get_settings
from models.schemas import TextChunk, SearchResult

logger = logging.getLogger(__name__)
settings = get_settings()

# Global ChromaDB client
_chroma_client = None
_collection = None


def get_chroma_client():
    """Get or create ChromaDB client."""
    global _chroma_client
    if _chroma_client is None:
        _chroma_client = chromadb.PersistentClient(
            path=settings.CHROMA_PATH,
            settings=ChromaSettings(anonymized_telemetry=False),
        )
    return _chroma_client


def get_collection():
    """Get or create the documents collection."""
    global _collection
    if _collection is None:
        client = get_chroma_client()
        _collection = client.get_or_create_collection(
            name="scientific_documents",
            metadata={"hnsw:space": "cosine"},
        )
    return _collection


def add_chunk_to_index(
    chunk: TextChunk,
    embedding: list[float],
):
    """Add a text chunk with its embedding to ChromaDB."""
    collection = get_collection()

    metadata = {
        "doc_id": chunk.doc_id,
        "filename": chunk.metadata.filename,
        "title": chunk.metadata.title,
        "doc_type": chunk.metadata.doc_type.value,
        "category": chunk.metadata.category,
        "year": chunk.metadata.year or 0,
        "language": chunk.metadata.language,
        "geography": chunk.metadata.geography.value,
        "page_number": chunk.page_number or 0,
        "chunk_index": chunk.chunk_index,
    }

    try:
        collection.add(
            ids=[chunk.chunk_id],
            embeddings=[embedding],
            documents=[chunk.text],
            metadatas=[metadata],
        )
    except Exception as e:
        # May already exist — try upsert
        try:
            collection.upsert(
                ids=[chunk.chunk_id],
                embeddings=[embedding],
                documents=[chunk.text],
                metadatas=[metadata],
            )
        except Exception as e2:
            logger.error(f"Error adding chunk to ChromaDB: {e2}")


async def semantic_search(
    query_embedding: list[float],
    n_results: int = 20,
    where: dict = None,
    where_document: dict = None,
) -> list[SearchResult]:
    """Search for similar documents using embedding.
    
    Args:
        query_embedding: Query vector
        n_results: Number of results
        where: Metadata filter
        where_document: Document content filter
        
    Returns:
        List of SearchResult objects
    """
    collection = get_collection()

    try:
        query_params = {
            "query_embeddings": [query_embedding],
            "n_results": n_results,
        }
        if where:
            query_params["where"] = where
        if where_document:
            query_params["where_document"] = where_document

        results = collection.query(**query_params)

        search_results = []
        if results and results["ids"]:
            for i, doc_id in enumerate(results["ids"][0]):
                metadata = results["metadatas"][0][i] if results["metadatas"] else {}
                distance = results["distances"][0][i] if results["distances"] else 0
                document = results["documents"][0][i] if results["documents"] else ""

                search_results.append(SearchResult(
                    id=doc_id,
                    title=metadata.get("title", ""),
                    text=document,
                    score=1 - distance,  # Convert distance to similarity
                    source=metadata.get("filename", ""),
                    doc_type=metadata.get("doc_type", ""),
                    year=metadata.get("year") if metadata.get("year", 0) > 0 else None,
                ))

        return search_results

    except Exception as e:
        logger.error(f"Semantic search error: {e}")
        return []


def build_chroma_filter(
    geography: str = None,
    year_from: int = None,
    year_to: int = None,
    doc_type: str = None,
    category: str = None,
) -> Optional[dict]:
    """Build ChromaDB metadata filter."""
    conditions = []

    if geography and geography != "Оба":
        conditions.append({"geography": geography})

    if year_from:
        conditions.append({"year": {"$gte": year_from}})

    if year_to:
        conditions.append({"year": {"$lte": year_to}})

    if doc_type:
        conditions.append({"doc_type": doc_type})

    if category:
        conditions.append({"category": category})

    if not conditions:
        return None
    elif len(conditions) == 1:
        return conditions[0]
    else:
        return {"$and": conditions}


def get_collection_stats() -> dict:
    """Get ChromaDB collection statistics."""
    try:
        collection = get_collection()
        count = collection.count()
        return {"total_chunks_indexed": count}
    except Exception as e:
        logger.error(f"Error getting collection stats: {e}")
        return {"total_chunks_indexed": 0}
