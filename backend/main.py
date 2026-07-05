"""Main FastAPI application — Scientific Knowledge Graph (Научный Клубок)."""

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from config import get_settings
from models.database import db, init_schema
from api.documents import router as documents_router
from api.search import router as search_router
from api.graph import router as graph_router
from api.analytics import router as analytics_router

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("/data/app/scientific_klubok.log", mode="a"),
    ],
)
logger = logging.getLogger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifecycle manager."""
    # Startup
    logger.info("Starting Scientific Knowledge Graph (Научный Клубок)...")
    logger.info(f"Documents path: {settings.DOCUMENTS_PATH}")
    logger.info(f"ChromaDB path: {settings.CHROMA_PATH}")

    # Connect to Neo4j
    try:
        db.connect()
        init_schema()
        logger.info("Neo4j connected and schema initialized")
    except Exception as e:
        logger.error(f"Failed to connect to Neo4j: {e}")

    yield

    # Shutdown
    logger.info("Shutting down...")
    db.close()


app = FastAPI(
    title="Научный Клубок — R&D Knowledge Map",
    description="""
    Единая карта знаний R&D для горно-металлургической отрасли.
    Связывает научные публикации, экспериментальные данные, технологические решения,
    материалы, оборудование, исследовательские команды и выводы.
    """,
    version="1.0.0",
    lifespan=lifespan,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(documents_router)
app.include_router(search_router)
app.include_router(graph_router)
app.include_router(analytics_router)


@app.get("/")
async def root():
    """Root endpoint — application info."""
    return {
        "name": "Научный Клубок",
        "description": "R&D Knowledge Map для горно-металлургической отрасли",
        "version": "1.0.0",
        "endpoints": {
            "docs": "/docs",
            "search": "/api/search/",
            "graph": "/api/graph/full",
            "entities": "/api/graph/entities",
            "analytics": "/api/analytics/stats",
            "documents": "/api/documents/list",
            "processing": "/api/documents/process/all",
        },
    }


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    neo4j_ok = False
    try:
        db.execute_query("RETURN 1 AS status")
        neo4j_ok = True
    except Exception:
        pass

    return {
        "status": "healthy" if neo4j_ok else "degraded",
        "neo4j": "connected" if neo4j_ok else "disconnected",
        "yandex_api_key": "configured" if settings.YANDEX_API_KEY else "missing",
    }


# Export endpoint
@app.post("/api/export/markdown")
async def export_markdown(query: str):
    """Export search results as Markdown."""
    from search.hybrid_search import hybrid_search
    from synthesis.export import export_to_markdown

    response = await hybrid_search(query)
    md = export_to_markdown(response)
    return JSONResponse(content={"markdown": md, "query": query})


@app.post("/api/export/jsonld")
async def export_jsonld(query: str):
    """Export search results as JSON-LD."""
    from search.hybrid_search import hybrid_search
    from synthesis.export import export_to_jsonld

    response = await hybrid_search(query)
    jsonld = export_to_jsonld(response)
    return JSONResponse(content=jsonld)
