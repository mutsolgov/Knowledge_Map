"""Hybrid search combining Neo4j graph search with ChromaDB vector search."""

import logging
import time
from typing import Optional

from models.database import db
from models.schemas import SearchQuery, SearchResult, SearchResponse, Geography
from search.query_analyzer import analyze_query
from search.semantic_search import semantic_search, build_chroma_filter
from nlp.yandex_api import get_embedding, generate_text
from nlp.synonyms import find_synonyms

logger = logging.getLogger(__name__)


async def hybrid_search(query_text: str) -> SearchResponse:
    """Perform hybrid search combining graph and vector approaches.
    
    Args:
        query_text: Natural language query
        
    Returns:
        SearchResponse with merged results and synthesized answer
    """
    start_time = time.time()

    # Step 1: Analyze query
    parsed_query = await analyze_query(query_text)
    logger.info(f"Query analyzed: filters={parsed_query.filters}")

    # Step 2: Graph search (Neo4j)
    graph_results = await graph_search(parsed_query)

    # Step 3: Semantic search (ChromaDB)
    vector_results = await vector_search(parsed_query)

    # Step 4: Merge and deduplicate
    merged = merge_results(graph_results, vector_results)

    # Step 5: Get related graph data for visualization
    graph_data = get_query_graph_data(parsed_query)

    # Step 6: Synthesize answer
    answer = await synthesize_answer(query_text, merged[:10])

    processing_time = time.time() - start_time

    return SearchResponse(
        query=query_text,
        answer=answer,
        results=merged[:20],
        entities_found=[],
        graph_data=graph_data,
        total_results=len(merged),
        processing_time=processing_time,
    )


async def graph_search(query: SearchQuery) -> list[SearchResult]:
    """Search the Neo4j knowledge graph."""
    results = []

    # Build Cypher query based on filters
    search_terms = query.filters.get("search_terms", [])
    materials = query.filters.get("materials", [])
    processes = query.filters.get("processes", [])

    # Expand terms with synonyms
    all_terms = []
    for term in search_terms + materials + processes:
        all_terms.extend(find_synonyms(term))
    all_terms = list(set(all_terms))

    if not all_terms:
        # Use the original query text for full-text search
        all_terms = query.text.split()[:5]

    # Full-text search across entities
    for search_index in ["material_search", "process_search", "equipment_search", "publication_search"]:
        try:
            search_string = " OR ".join(f'"{t}"' for t in all_terms[:10] if t.strip())
            if not search_string:
                continue

            cypher = f"""
            CALL db.index.fulltext.queryNodes('{search_index}', $search_string)
            YIELD node, score
            WHERE score > 0.5
            OPTIONAL MATCH (node)-[:DESCRIBED_IN]->(pub:Publication)
            RETURN node.name AS name, labels(node)[0] AS type, score,
                   pub.title AS pub_title, pub.filename AS pub_filename,
                   pub.year AS pub_year, pub.geography AS pub_geography
            ORDER BY score DESC
            LIMIT 10
            """
            query_results = db.execute_query(cypher, {"search_string": search_string})

            for r in query_results:
                # Apply filters
                if query.geography and query.geography != Geography.BOTH:
                    if r.get("pub_geography") and r["pub_geography"] != query.geography.value:
                        continue
                if query.year_from and r.get("pub_year") and r["pub_year"] < query.year_from:
                    continue
                if query.year_to and r.get("pub_year") and r["pub_year"] > query.year_to:
                    continue

                results.append(SearchResult(
                    id=f"graph_{r['name']}_{r.get('type', '')}",
                    title=r.get("pub_title") or r["name"],
                    text=f"[{r['type']}] {r['name']}",
                    score=r["score"],
                    source=r.get("pub_filename", ""),
                    doc_type=r.get("type", ""),
                    year=r.get("pub_year"),
                ))
        except Exception as e:
            logger.warning(f"Graph search on {search_index} failed: {e}")

    # Search for connected entities
    if materials or processes:
        try:
            entity_names = materials + processes
            cypher = """
            UNWIND $names AS name
            MATCH (e {name: name})-[r]-(connected)
            WHERE NOT connected:Chunk
            OPTIONAL MATCH (connected)-[:DESCRIBED_IN]->(pub:Publication)
            RETURN e.name AS entity, type(r) AS rel, connected.name AS connected_name,
                   labels(connected)[0] AS connected_type, pub.title AS pub_title,
                   pub.filename AS source, pub.year AS year
            LIMIT 30
            """
            connected_results = db.execute_query(cypher, {"names": entity_names})
            for r in connected_results:
                results.append(SearchResult(
                    id=f"graph_connected_{r['entity']}_{r['connected_name']}",
                    title=f"{r['entity']} → {r['rel']} → {r['connected_name']}",
                    text=f"[{r.get('connected_type', '')}] {r['connected_name']} связан с {r['entity']} через {r['rel']}",
                    score=0.7,
                    source=r.get("source", ""),
                    year=r.get("year"),
                ))
        except Exception as e:
            logger.warning(f"Connected entity search failed: {e}")

    return results


async def vector_search(query: SearchQuery) -> list[SearchResult]:
    """Search ChromaDB vector store."""
    # Use semantic query from analysis or original text
    search_text = query.filters.get("semantic_query", query.text)

    # Get query embedding
    embedding = await get_embedding(search_text, model_type="query")
    if not embedding:
        return []

    # Build filters
    chroma_filter = build_chroma_filter(
        geography=query.geography.value if query.geography else None,
        year_from=query.year_from,
        year_to=query.year_to,
    )

    results = await semantic_search(
        query_embedding=embedding,
        n_results=20,
        where=chroma_filter,
    )

    return results


def merge_results(
    graph_results: list[SearchResult],
    vector_results: list[SearchResult],
) -> list[SearchResult]:
    """Merge and deduplicate results from graph and vector search."""
    seen = set()
    merged = []

    # Give slight preference to graph results (they're more structured)
    for result in graph_results:
        key = (result.source, result.title)
        if key not in seen:
            seen.add(key)
            result.score *= 1.1  # Slight boost for graph results
            merged.append(result)

    for result in vector_results:
        key = (result.source, result.title)
        if key not in seen:
            seen.add(key)
            merged.append(result)

    # Sort by score descending
    merged.sort(key=lambda r: r.score, reverse=True)
    return merged


def get_query_graph_data(query: SearchQuery) -> dict:
    """Get graph visualization data related to the query."""
    materials = query.filters.get("materials", [])
    processes = query.filters.get("processes", [])
    search_terms = query.filters.get("search_terms", [])

    entity_names = materials + processes + search_terms
    if not entity_names:
        return {"nodes": [], "edges": []}

    try:
        cypher = """
        UNWIND $names AS name
        OPTIONAL MATCH (e)
        WHERE toLower(e.name) CONTAINS toLower(name)
        AND NOT e:Chunk
        WITH e WHERE e IS NOT NULL
        OPTIONAL MATCH (e)-[r]-(connected)
        WHERE NOT connected:Chunk
        WITH COLLECT(DISTINCT {
            id: elementId(e), label: e.name, type: labels(e)[0]
        }) + COLLECT(DISTINCT {
            id: elementId(connected), label: connected.name, type: labels(connected)[0]
        }) AS all_nodes,
        COLLECT(DISTINCT {
            source: elementId(e), target: elementId(connected), type: type(r)
        }) AS all_edges
        RETURN all_nodes, all_edges
        """
        result = db.execute_query(cypher, {"names": entity_names[:5]})
        if result:
            nodes = result[0].get("all_nodes", [])
            edges = result[0].get("all_edges", [])
            # Remove None entries
            nodes = [n for n in nodes if n.get("id")]
            edges = [e for e in edges if e.get("source") and e.get("target")]
            return {"nodes": nodes[:100], "edges": edges[:200]}
    except Exception as e:
        logger.warning(f"Graph data extraction failed: {e}")

    return {"nodes": [], "edges": []}


async def synthesize_answer(query: str, results: list[SearchResult]) -> str:
    """Use LLM to synthesize a structured answer from search results."""
    if not results:
        return "К сожалению, по вашему запросу не найдено релевантных данных в базе знаний. Попробуйте переформулировать запрос или расширить критерии поиска."

    # Build context from results
    context_parts = []
    for i, r in enumerate(results[:10], 1):
        source_info = f" (Источник: {r.source})" if r.source else ""
        year_info = f", {r.year}" if r.year else ""
        context_parts.append(f"{i}. {r.title}{source_info}{year_info}:\n{r.text[:500]}")

    context = "\n\n".join(context_parts)

    messages = [
        {
            "role": "system",
            "text": """Ты — эксперт-аналитик в области горно-металлургических исследований. 
Сформируй структурированный ответ на запрос пользователя, основываясь ТОЛЬКО на предоставленных данных из базы знаний.

Требования к ответу:
1. Группируй информацию по логическим блокам (метод, география, год)
2. Указывай источники для каждого утверждения
3. Выделяй консенсусные выводы и зоны разногласий
4. Отмечай степень уверенности (высокая/средняя/низкая)
5. Указывай пробелы в знаниях — что не освещено
6. Используй маркированные списки и структурированное форматирование
7. Отвечай на русском языке"""
        },
        {
            "role": "user",
            "text": f"Запрос: {query}\n\nДанные из базы знаний:\n\n{context}\n\nСформируй структурированный ответ."
        },
    ]

    try:
        answer = await generate_text(messages, temperature=0.3, max_tokens=4000)
        return answer or "Не удалось сформировать ответ. Пожалуйста, попробуйте позже."
    except Exception as e:
        logger.error(f"Answer synthesis failed: {e}")
        return "Ошибка при формировании ответа. Ниже представлены найденные результаты."
