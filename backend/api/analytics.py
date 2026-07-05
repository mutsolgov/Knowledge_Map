"""Analytics and dashboard API endpoints."""

import logging
from fastapi import APIRouter

from models.database import db, get_stats
from search.semantic_search import get_collection_stats

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/analytics", tags=["Analytics"])


@router.get("/stats")
async def get_dashboard_stats():
    """Get overall dashboard statistics."""
    graph_stats = get_stats()
    chroma_stats = get_collection_stats()

    # Get documents by type
    try:
        docs_by_type = db.execute_query("""
            MATCH (p:Publication)
            RETURN p.doc_type AS type, count(p) AS count
            ORDER BY count DESC
        """)
    except Exception:
        docs_by_type = []

    # Get documents by year
    try:
        docs_by_year = db.execute_query("""
            MATCH (p:Publication)
            WHERE p.year IS NOT NULL
            RETURN p.year AS year, count(p) AS count
            ORDER BY year
        """)
    except Exception:
        docs_by_year = []

    # Get documents by geography
    try:
        docs_by_geo = db.execute_query("""
            MATCH (p:Publication)
            RETURN p.geography AS geography, count(p) AS count
        """)
    except Exception:
        docs_by_geo = []

    # Get top materials
    try:
        top_materials = db.execute_query("""
            MATCH (m:Material)-[r]-()
            RETURN m.name AS name, m.name_en AS name_en, count(r) AS connections
            ORDER BY connections DESC
            LIMIT 15
        """)
    except Exception:
        top_materials = []

    # Get top processes
    try:
        top_processes = db.execute_query("""
            MATCH (p:Process)-[r]-()
            RETURN p.name AS name, p.name_en AS name_en, count(r) AS connections
            ORDER BY connections DESC
            LIMIT 15
        """)
    except Exception:
        top_processes = []

    # Get top experts
    try:
        top_experts = db.execute_query("""
            MATCH (e:Expert)-[r]-()
            RETURN e.name AS name, e.affiliation AS affiliation, count(r) AS connections
            ORDER BY connections DESC
            LIMIT 10
        """)
    except Exception:
        top_experts = []

    return {
        "overview": {
            "total_documents": graph_stats.get("entities_by_type", {}).get("Publication", 0),
            "total_entities": graph_stats.get("total_entities", 0),
            "total_relations": graph_stats.get("total_relations", 0),
            "total_chunks_indexed": chroma_stats.get("total_chunks_indexed", 0),
        },
        "entities_by_type": graph_stats.get("entities_by_type", {}),
        "relations_by_type": graph_stats.get("relations_by_type", {}),
        "documents_by_type": {r["type"]: r["count"] for r in docs_by_type},
        "documents_by_year": {r["year"]: r["count"] for r in docs_by_year},
        "documents_by_geography": {r["geography"]: r["count"] for r in docs_by_geo},
        "top_materials": top_materials,
        "top_processes": top_processes,
        "top_experts": top_experts,
    }


@router.get("/gaps")
async def get_knowledge_gaps():
    """Identify gaps in the knowledge base."""
    gaps = []

    # Find materials with few connections
    try:
        isolated_materials = db.execute_query("""
            MATCH (m:Material)
            OPTIONAL MATCH (m)-[r]-()
            WITH m, count(r) AS connections
            WHERE connections <= 1
            RETURN m.name AS name, connections
            ORDER BY connections
            LIMIT 20
        """)
        if isolated_materials:
            gaps.append({
                "type": "isolated_materials",
                "title": "Материалы с малым количеством связей",
                "description": "Эти материалы упоминаются, но не связаны с процессами или оборудованием",
                "items": isolated_materials,
            })
    except Exception:
        pass

    # Find processes without equipment
    try:
        processes_no_equip = db.execute_query("""
            MATCH (p:Process)
            WHERE NOT (p)-[:REQUIRES_EQUIPMENT]->(:Equipment)
            RETURN p.name AS name
            LIMIT 20
        """)
        if processes_no_equip:
            gaps.append({
                "type": "processes_without_equipment",
                "title": "Процессы без привязки к оборудованию",
                "description": "Для этих процессов не найдено связей с конкретным оборудованием",
                "items": processes_no_equip,
            })
    except Exception:
        pass

    # Find topics covered only in Russian or only in English
    try:
        ru_only = db.execute_query("""
            MATCH (m:Material)-[:DESCRIBED_IN]->(p:Publication)
            WITH m, collect(DISTINCT p.geography) AS geos
            WHERE size(geos) = 1 AND geos[0] = 'Россия'
            RETURN m.name AS name, 'Только отечественная практика' AS gap_type
            LIMIT 10
        """)
        foreign_only = db.execute_query("""
            MATCH (m:Material)-[:DESCRIBED_IN]->(p:Publication)
            WITH m, collect(DISTINCT p.geography) AS geos
            WHERE size(geos) = 1 AND geos[0] = 'Зарубежный'
            RETURN m.name AS name, 'Только зарубежная практика' AS gap_type
            LIMIT 10
        """)
        if ru_only or foreign_only:
            gaps.append({
                "type": "geography_gaps",
                "title": "Темы с односторонним географическим покрытием",
                "description": "Эти темы освещены только в отечественной или только в зарубежной литературе",
                "ru_only": ru_only,
                "foreign_only": foreign_only,
            })
    except Exception:
        pass

    # Find contradictions
    try:
        contradictions = db.execute_query("""
            MATCH (c1:Conclusion)-[:CONTRADICTS]-(c2:Conclusion)
            RETURN c1.text AS conclusion_1, c2.text AS conclusion_2
            LIMIT 10
        """)
        if contradictions:
            gaps.append({
                "type": "contradictions",
                "title": "Противоречивые выводы",
                "description": "Найдены противоречащие друг другу выводы из разных источников",
                "items": contradictions,
            })
    except Exception:
        pass

    return {"gaps": gaps, "total_gaps": len(gaps)}


@router.get("/coverage")
async def get_domain_coverage():
    """Get knowledge coverage by domain areas."""
    domains = [
        "гидрометаллургия", "пирометаллургия", "обогащение",
        "экология", "переработка отходов", "электрохимия",
        "геомеханика", "горное дело",
    ]

    coverage = {}
    for domain in domains:
        try:
            result = db.execute_query("""
                MATCH (n)
                WHERE NOT n:Chunk
                AND (toLower(n.name) CONTAINS $domain 
                     OR toLower(coalesce(n.domain, '')) CONTAINS $domain)
                RETURN count(n) AS entity_count
            """, {"domain": domain})
            
            pub_result = db.execute_query("""
                MATCH (p:Publication)
                WHERE toLower(p.title) CONTAINS $domain
                RETURN count(p) AS pub_count
            """, {"domain": domain})

            coverage[domain] = {
                "entities": result[0]["entity_count"] if result else 0,
                "publications": pub_result[0]["pub_count"] if pub_result else 0,
            }
        except Exception:
            coverage[domain] = {"entities": 0, "publications": 0}

    return {"coverage": coverage}
