"""Search API endpoints."""

import logging
from fastapi import APIRouter, Query
from pydantic import BaseModel

from search.hybrid_search import hybrid_search
from models.schemas import SearchResponse

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/search", tags=["Search"])


class SearchRequest(BaseModel):
    query: str
    geography: str = None
    year_from: int = None
    year_to: int = None
    doc_type: str = None
    limit: int = 20


@router.post("/", response_model=SearchResponse)
async def search(request: SearchRequest):
    """Perform hybrid search on the knowledge base."""
    result = await hybrid_search(request.query)
    return result


@router.get("/quick")
async def quick_search(
    q: str = Query(..., description="Search query"),
    limit: int = Query(10, description="Max results"),
):
    """Quick search endpoint for autocomplete/suggestions."""
    result = await hybrid_search(q)
    return {
        "query": q,
        "answer": result.answer[:500] if result.answer else "",
        "results_count": result.total_results,
        "top_results": [
            {"title": r.title, "source": r.source, "score": r.score}
            for r in result.results[:limit]
        ],
    }


@router.post("/compare")
async def compare_search(
    query_a: str,
    query_b: str,
):
    """Compare two queries/topics side by side."""
    result_a = await hybrid_search(query_a)
    result_b = await hybrid_search(query_b)

    return {
        "comparison": {
            "query_a": {
                "query": query_a,
                "answer": result_a.answer,
                "results_count": result_a.total_results,
                "results": [r.model_dump() for r in result_a.results[:5]],
            },
            "query_b": {
                "query": query_b,
                "answer": result_b.answer,
                "results_count": result_b.total_results,
                "results": [r.model_dump() for r in result_b.results[:5]],
            },
        }
    }
