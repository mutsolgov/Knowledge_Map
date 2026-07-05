"""Knowledge graph builder — stores entities and relations in Neo4j."""

import logging
from typing import Optional

from models.database import db
from models.schemas import (
    ExtractedEntity, ExtractedRelation, ExtractionResult,
    DocumentMetadata, TextChunk, EntityType, RelationType,
    NumericalConstraint,
)
from nlp.synonyms import get_english_name

logger = logging.getLogger(__name__)


def store_publication(doc_id: str, metadata: DocumentMetadata):
    """Store a publication (document) node in Neo4j."""
    query = """
    MERGE (p:Publication {doc_id: $doc_id})
    SET p.title = $title,
        p.filename = $filename,
        p.filepath = $filepath,
        p.doc_type = $doc_type,
        p.category = $category,
        p.authors_text = $authors_text,
        p.year = $year,
        p.language = $language,
        p.geography = $geography,
        p.file_size = $file_size,
        p.page_count = $page_count,
        p.updated_at = datetime()
    RETURN p
    """
    params = {
        "doc_id": doc_id,
        "title": metadata.title,
        "filename": metadata.filename,
        "filepath": metadata.filepath,
        "doc_type": metadata.doc_type.value,
        "category": metadata.category,
        "authors_text": ", ".join(metadata.authors),
        "year": metadata.year,
        "language": metadata.language,
        "geography": metadata.geography.value,
        "file_size": metadata.file_size,
        "page_count": metadata.page_count,
    }
    try:
        db.execute_write(query, params)
        logger.debug(f"Stored publication: {metadata.title}")
    except Exception as e:
        logger.error(f"Error storing publication: {e}")


def store_chunk(chunk: TextChunk):
    """Store a text chunk node in Neo4j and link to publication."""
    query = """
    MERGE (c:Chunk {chunk_id: $chunk_id})
    SET c.text = $text,
        c.page_number = $page_number,
        c.chunk_index = $chunk_index,
        c.doc_id = $doc_id
    WITH c
    MATCH (p:Publication {doc_id: $doc_id})
    MERGE (c)-[:PART_OF]->(p)
    """
    params = {
        "chunk_id": chunk.chunk_id,
        "text": chunk.text[:5000],  # Limit text storage
        "page_number": chunk.page_number,
        "chunk_index": chunk.chunk_index,
        "doc_id": chunk.doc_id,
    }
    try:
        db.execute_write(query, params)
    except Exception as e:
        logger.error(f"Error storing chunk: {e}")


def store_entity(entity: ExtractedEntity) -> Optional[str]:
    """Store an entity node in Neo4j. Returns entity name."""
    label = entity.entity_type.value
    name_en = entity.name_en or get_english_name(entity.name)

    # Build properties string
    props = {
        "name": entity.name,
        "name_en": name_en,
        "confidence": entity.confidence.value,
    }
    props.update(entity.properties)

    # Remove None values
    props = {k: v for k, v in props.items() if v is not None}

    query = f"""
    MERGE (e:{label} {{name: $name}})
    SET e += $props
    WITH e
    OPTIONAL MATCH (p:Publication {{doc_id: $doc_id}})
    FOREACH (_ IN CASE WHEN p IS NOT NULL THEN [1] ELSE [] END |
        MERGE (e)-[:DESCRIBED_IN]->(p)
    )
    RETURN e.name AS name
    """
    try:
        result = db.execute_query(query, {
            "name": entity.name,
            "props": props,
            "doc_id": entity.source_doc_id,
        })
        return result[0]["name"] if result else entity.name
    except Exception as e:
        logger.error(f"Error storing entity {entity.name}: {e}")
        return None


def store_relation(relation: ExtractedRelation):
    """Store a relation between entities in Neo4j."""
    rel_type = relation.relation_type.value

    # We need to find both entities regardless of their label
    query = f"""
    MATCH (s {{name: $source}})
    MATCH (t {{name: $target}})
    MERGE (s)-[r:{rel_type}]->(t)
    SET r += $props
    """
    props = dict(relation.properties)
    props["source_doc_id"] = relation.source_doc_id

    try:
        db.execute_write(query, {
            "source": relation.source_entity,
            "target": relation.target_entity,
            "props": {k: str(v) for k, v in props.items() if v is not None},
        })
    except Exception as e:
        logger.error(f"Error storing relation {relation.source_entity} -> {relation.target_entity}: {e}")


def store_numerical_constraint(constraint: NumericalConstraint, doc_id: str):
    """Store a numerical constraint as a Property node."""
    query = """
    MERGE (p:Property {name: $name, unit: $unit})
    SET p.value = $value,
        p.value_min = $value_min,
        p.value_max = $value_max,
        p.operator = $operator
    WITH p
    OPTIONAL MATCH (pub:Publication {doc_id: $doc_id})
    FOREACH (_ IN CASE WHEN pub IS NOT NULL THEN [1] ELSE [] END |
        MERGE (p)-[:DESCRIBED_IN]->(pub)
    )
    """
    try:
        db.execute_write(query, {
            "name": constraint.parameter,
            "unit": constraint.unit,
            "value": constraint.value,
            "value_min": constraint.value_min,
            "value_max": constraint.value_max,
            "operator": constraint.operator,
            "doc_id": doc_id,
        })
    except Exception as e:
        logger.error(f"Error storing constraint: {e}")


def store_extraction_result(result: ExtractionResult, doc_id: str):
    """Store all extracted entities, relations, and constraints."""
    # Store entities
    for entity in result.entities:
        entity.source_doc_id = doc_id
        store_entity(entity)

    # Store relations (only if both entities exist)
    for relation in result.relations:
        relation.source_doc_id = doc_id
        store_relation(relation)

    # Store numerical constraints
    for constraint in result.numerical_constraints:
        store_numerical_constraint(constraint, doc_id)


def store_expert_authors(authors: list[str], doc_id: str):
    """Store authors as Expert nodes linked to the publication."""
    for author in authors:
        if not author.strip():
            continue
        query = """
        MERGE (e:Expert {name: $name})
        WITH e
        MATCH (p:Publication {doc_id: $doc_id})
        MERGE (e)-[:AUTHORED_BY]->(p)
        """
        try:
            db.execute_write(query, {"name": author.strip(), "doc_id": doc_id})
        except Exception as e:
            logger.error(f"Error storing expert {author}: {e}")


def get_graph_around_entity(entity_name: str, depth: int = 2, limit: int = 50) -> dict:
    """Get graph data around a specific entity for visualization."""
    query = """
    MATCH path = (start {name: $name})-[*1..""" + str(depth) + """]-(connected)
    WHERE NOT connected:Chunk
    WITH DISTINCT connected, relationships(path) AS rels, start
    LIMIT $limit
    WITH collect(DISTINCT {
        id: elementId(connected),
        label: connected.name,
        type: labels(connected)[0],
        properties: properties(connected)
    }) AS connected_nodes,
    start
    RETURN {
        center: {
            id: elementId(start),
            label: start.name,
            type: labels(start)[0],
            properties: properties(start)
        },
        nodes: connected_nodes
    } AS result
    """
    try:
        result = db.execute_query(query, {"name": entity_name, "limit": limit})
        if result:
            return result[0].get("result", {})
        return {}
    except Exception as e:
        logger.error(f"Error getting graph around {entity_name}: {e}")
        return {}


def get_full_graph(limit: int = 200) -> dict:
    """Get a sample of the full knowledge graph for visualization."""
    nodes_query = """
    MATCH (n)
    WHERE NOT n:Chunk
    RETURN elementId(n) AS id, n.name AS label, labels(n)[0] AS type, properties(n) AS props
    LIMIT $limit
    """

    edges_query = """
    MATCH (a)-[r]->(b)
    WHERE NOT a:Chunk AND NOT b:Chunk
    RETURN elementId(a) AS source, elementId(b) AS target, type(r) AS rel_type, properties(r) AS props
    LIMIT $edge_limit
    """

    try:
        nodes = db.execute_query(nodes_query, {"limit": limit})
        edges = db.execute_query(edges_query, {"edge_limit": limit * 3})

        return {
            "nodes": [
                {
                    "id": n["id"],
                    "label": n["label"] or "Unknown",
                    "type": n["type"],
                    "properties": n.get("props", {}),
                }
                for n in nodes
            ],
            "edges": [
                {
                    "source": e["source"],
                    "target": e["target"],
                    "type": e["rel_type"],
                    "properties": e.get("props", {}),
                }
                for e in edges
            ],
        }
    except Exception as e:
        logger.error(f"Error getting full graph: {e}")
        return {"nodes": [], "edges": []}
