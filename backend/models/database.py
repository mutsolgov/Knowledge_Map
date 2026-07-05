"""Neo4j database connection and schema management."""

import logging
from neo4j import GraphDatabase, AsyncGraphDatabase
from config import get_settings

logger = logging.getLogger(__name__)

settings = get_settings()


class Neo4jConnection:
    """Manages Neo4j database connection."""

    def __init__(self):
        self._driver = None

    def connect(self):
        """Create database connection."""
        self._driver = GraphDatabase.driver(
            settings.NEO4J_URI,
            auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD),
        )
        logger.info(f"Connected to Neo4j at {settings.NEO4J_URI}")

    def close(self):
        """Close database connection."""
        if self._driver:
            self._driver.close()
            logger.info("Neo4j connection closed")

    @property
    def driver(self):
        if not self._driver:
            self.connect()
        return self._driver

    def get_session(self):
        return self.driver.session()

    def execute_query(self, query: str, parameters: dict = None):
        """Execute a Cypher query and return results."""
        with self.get_session() as session:
            result = session.run(query, parameters or {})
            return [record.data() for record in result]

    def execute_write(self, query: str, parameters: dict = None):
        """Execute a write Cypher query."""
        with self.get_session() as session:
            result = session.run(query, parameters or {})
            return result.consume()


# Singleton instance
db = Neo4jConnection()


def init_schema():
    """Initialize Neo4j schema with constraints and indexes."""
    constraints = [
        # Unique constraints
        "CREATE CONSTRAINT material_name IF NOT EXISTS FOR (m:Material) REQUIRE m.name IS UNIQUE",
        "CREATE CONSTRAINT process_name IF NOT EXISTS FOR (p:Process) REQUIRE p.name IS UNIQUE",
        "CREATE CONSTRAINT equipment_name IF NOT EXISTS FOR (e:Equipment) REQUIRE e.name IS UNIQUE",
        "CREATE CONSTRAINT publication_id IF NOT EXISTS FOR (p:Publication) REQUIRE p.doc_id IS UNIQUE",
        "CREATE CONSTRAINT expert_name IF NOT EXISTS FOR (e:Expert) REQUIRE e.name IS UNIQUE",
        "CREATE CONSTRAINT facility_name IF NOT EXISTS FOR (f:Facility) REQUIRE f.name IS UNIQUE",
        "CREATE CONSTRAINT chunk_id IF NOT EXISTS FOR (c:Chunk) REQUIRE c.chunk_id IS UNIQUE",
    ]

    indexes = [
        # Full-text search indexes
        """CREATE FULLTEXT INDEX material_search IF NOT EXISTS 
           FOR (m:Material) ON EACH [m.name, m.name_en, m.formula, m.synonyms]""",
        """CREATE FULLTEXT INDEX process_search IF NOT EXISTS 
           FOR (p:Process) ON EACH [p.name, p.name_en, p.domain]""",
        """CREATE FULLTEXT INDEX equipment_search IF NOT EXISTS 
           FOR (e:Equipment) ON EACH [e.name, e.name_en, e.type]""",
        """CREATE FULLTEXT INDEX publication_search IF NOT EXISTS 
           FOR (p:Publication) ON EACH [p.title, p.authors_text, p.source]""",
        """CREATE FULLTEXT INDEX expert_search IF NOT EXISTS 
           FOR (e:Expert) ON EACH [e.name, e.affiliation, e.specialization]""",
        # Range indexes for numerical queries
        "CREATE INDEX publication_year IF NOT EXISTS FOR (p:Publication) ON (p.year)",
        "CREATE INDEX property_value IF NOT EXISTS FOR (p:Property) ON (p.value)",
        "CREATE INDEX publication_geography IF NOT EXISTS FOR (p:Publication) ON (p.geography)",
        "CREATE INDEX publication_doc_type IF NOT EXISTS FOR (p:Publication) ON (p.doc_type)",
        "CREATE INDEX entity_type IF NOT EXISTS FOR (n:Material) ON (n.type)",
    ]

    for query in constraints + indexes:
        try:
            db.execute_write(query)
            logger.info(f"Executed: {query[:80]}...")
        except Exception as e:
            logger.warning(f"Schema query warning: {e}")

    logger.info("Neo4j schema initialized successfully")


def get_stats():
    """Get knowledge graph statistics."""
    stats_query = """
    CALL {
        MATCH (n:Material) RETURN 'Material' AS label, count(n) AS count
        UNION ALL
        MATCH (n:Process) RETURN 'Process' AS label, count(n) AS count
        UNION ALL
        MATCH (n:Equipment) RETURN 'Equipment' AS label, count(n) AS count
        UNION ALL
        MATCH (n:Property) RETURN 'Property' AS label, count(n) AS count
        UNION ALL
        MATCH (n:Publication) RETURN 'Publication' AS label, count(n) AS count
        UNION ALL
        MATCH (n:Expert) RETURN 'Expert' AS label, count(n) AS count
        UNION ALL
        MATCH (n:Facility) RETURN 'Facility' AS label, count(n) AS count
        UNION ALL
        MATCH (n:Conclusion) RETURN 'Conclusion' AS label, count(n) AS count
        UNION ALL
        MATCH (n:Chunk) RETURN 'Chunk' AS label, count(n) AS count
    }
    RETURN label, count
    """

    rel_query = """
    MATCH ()-[r]->()
    RETURN type(r) AS rel_type, count(r) AS count
    ORDER BY count DESC
    """

    try:
        entity_stats = db.execute_query(stats_query)
        rel_stats = db.execute_query(rel_query)

        entities_by_type = {r["label"]: r["count"] for r in entity_stats}
        total_entities = sum(v for k, v in entities_by_type.items() if k != "Chunk")
        total_relations = sum(r["count"] for r in rel_stats)

        return {
            "total_entities": total_entities,
            "total_relations": total_relations,
            "total_chunks": entities_by_type.get("Chunk", 0),
            "entities_by_type": entities_by_type,
            "relations_by_type": {r["rel_type"]: r["count"] for r in rel_stats},
        }
    except Exception as e:
        logger.error(f"Error getting stats: {e}")
        return {
            "total_entities": 0,
            "total_relations": 0,
            "total_chunks": 0,
            "entities_by_type": {},
            "relations_by_type": {},
        }
