"""Knowledge Graph API endpoints."""

import logging
from fastapi import APIRouter, Query
from pydantic import BaseModel
from typing import Optional

from models.database import db
from knowledge_graph.graph_builder import get_graph_around_entity, get_full_graph

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/graph", tags=["Knowledge Graph"])


@router.get("/full")
async def get_graph(
    limit: int = Query(200, description="Max nodes to return"),
):
    """Get the full knowledge graph for visualization."""
    return get_full_graph(limit=limit)


@router.get("/entity/{entity_name}")
async def get_entity_graph(
    entity_name: str,
    depth: int = Query(2, description="Graph traversal depth"),
    limit: int = Query(50, description="Max connected nodes"),
):
    """Get graph data around a specific entity."""
    graph_data = get_graph_around_entity(entity_name, depth=depth, limit=limit)

    # Also get entity details
    try:
        detail_query = """
        MATCH (e {name: $name})
        OPTIONAL MATCH (e)-[r]-(connected)
        WHERE NOT connected:Chunk
        RETURN e, labels(e)[0] AS type, 
               collect(DISTINCT {name: connected.name, type: labels(connected)[0], rel: type(r)}) AS connections
        """
        details = db.execute_query(detail_query, {"name": entity_name})
    except Exception:
        details = []

    return {
        "entity": entity_name,
        "graph": graph_data,
        "details": details[0] if details else {},
    }


@router.get("/entities")
async def list_entities(
    entity_type: str = Query(None, description="Filter by entity type"),
    search: str = Query(None, description="Search by name"),
    limit: int = Query(50, description="Max results"),
    offset: int = Query(0, description="Offset"),
):
    """List entities with optional filtering."""
    conditions = []
    params = {"limit": limit, "offset": offset}

    if entity_type:
        label_filter = f":{entity_type}"
    else:
        label_filter = ""

    if search:
        conditions.append("toLower(n.name) CONTAINS toLower($search)")
        params["search"] = search

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    query = f"""
    MATCH (n{label_filter})
    WHERE NOT n:Chunk
    {where_clause if not conditions else ''}
    WITH n
    ORDER BY n.name
    SKIP $offset
    LIMIT $limit
    OPTIONAL MATCH (n)-[r]-()
    RETURN n.name AS name, labels(n)[0] AS type, 
           n.name_en AS name_en, count(r) AS connections,
           properties(n) AS props
    ORDER BY connections DESC
    """

    # Fix WHERE clause placement
    if conditions:
        query = f"""
        MATCH (n{label_filter})
        WHERE NOT n:Chunk AND {' AND '.join(conditions)}
        WITH n
        ORDER BY n.name
        SKIP $offset
        LIMIT $limit
        OPTIONAL MATCH (n)-[r]-()
        RETURN n.name AS name, labels(n)[0] AS type, 
               n.name_en AS name_en, count(r) AS connections,
               properties(n) AS props
        ORDER BY connections DESC
        """

    try:
        results = db.execute_query(query, params)
        
        # Get total count
        count_query = f"""
        MATCH (n{label_filter})
        WHERE NOT n:Chunk
        {"AND " + " AND ".join(conditions) if conditions else ""}
        RETURN count(n) AS total
        """
        count_result = db.execute_query(count_query, params)
        total = count_result[0]["total"] if count_result else 0

        return {
            "total": total,
            "offset": offset,
            "limit": limit,
            "entities": results,
        }
    except Exception as e:
        logger.error(f"Entity listing error: {e}")
        return {"total": 0, "entities": [], "error": str(e)}


@router.get("/relations")
async def list_relations(
    entity_name: str = Query(None, description="Filter by entity name"),
    relation_type: str = Query(None, description="Filter by relation type"),
    limit: int = Query(50, description="Max results"),
):
    """List relations in the knowledge graph."""
    conditions = ["NOT a:Chunk AND NOT b:Chunk"]
    params = {"limit": limit}

    if entity_name:
        conditions.append("(a.name = $entity_name OR b.name = $entity_name)")
        params["entity_name"] = entity_name

    if relation_type:
        conditions.append(f"type(r) = $rel_type")
        params["rel_type"] = relation_type

    where_clause = " AND ".join(conditions)

    query = f"""
    MATCH (a)-[r]->(b)
    WHERE {where_clause}
    RETURN a.name AS source, labels(a)[0] AS source_type,
           type(r) AS relation, properties(r) AS rel_props,
           b.name AS target, labels(b)[0] AS target_type
    LIMIT $limit
    """

    try:
        results = db.execute_query(query, params)
        return {"total": len(results), "relations": results}
    except Exception as e:
        logger.error(f"Relation listing error: {e}")
        return {"total": 0, "relations": [], "error": str(e)}


@router.get("/path")
async def find_path(
    from_entity: str = Query(..., description="Start entity name"),
    to_entity: str = Query(..., description="End entity name"),
    max_depth: int = Query(4, description="Max path length"),
):
    """Find shortest path between two entities."""
    query = """
    MATCH path = shortestPath(
        (a {name: $from})-[*1..""" + str(max_depth) + """]->(b {name: $to})
    )
    WHERE NONE(n IN nodes(path) WHERE n:Chunk)
    RETURN [n IN nodes(path) | {name: n.name, type: labels(n)[0]}] AS nodes,
           [r IN relationships(path) | {type: type(r)}] AS relations,
           length(path) AS path_length
    """

    try:
        results = db.execute_query(query, {"from": from_entity, "to": to_entity})
        if results:
            return {"path": results[0], "found": True}
        
        # Try undirected path
        query2 = """
        MATCH path = shortestPath(
            (a {name: $from})-[*1..""" + str(max_depth) + """]-(b {name: $to})
        )
        WHERE NONE(n IN nodes(path) WHERE n:Chunk)
        RETURN [n IN nodes(path) | {name: n.name, type: labels(n)[0]}] AS nodes,
               [r IN relationships(path) | {type: type(r)}] AS relations,
               length(path) AS path_length
        """
        results2 = db.execute_query(query2, {"from": from_entity, "to": to_entity})
        if results2:
            return {"path": results2[0], "found": True}

        return {"path": None, "found": False, "message": "No path found between entities"}
    except Exception as e:
        logger.error(f"Path finding error: {e}")
        return {"path": None, "found": False, "error": str(e)}
