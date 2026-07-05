"""Query analyzer — parses natural language queries into structured filters."""

import json
import logging
from typing import Optional

from models.schemas import SearchQuery, EntityType, Geography, NumericalConstraint
from nlp.yandex_api import generate_text

logger = logging.getLogger(__name__)

QUERY_ANALYSIS_PROMPT = """Ты — эксперт по анализу поисковых запросов в горно-металлургической области.
Проанализируй пользовательский запрос и извлеки структурированные фильтры для поиска в базе знаний.

Определи:
1. Ключевые сущности для поиска (материалы, процессы, оборудование)
2. Типы сущностей для фильтрации
3. Географию (Россия, зарубежный, оба)
4. Временной диапазон (год_от, год_до)
5. Числовые ограничения (параметр, значение, единица, оператор)
6. Ключевые слова для полнотекстового поиска
7. Формулировку для семантического поиска

Ответь ТОЛЬКО в формате JSON:
{
  "search_terms": ["ключевое слово 1", "ключевое слово 2"],
  "entity_types": ["Material", "Process", "Equipment", "Publication"],
  "materials": ["материал1", "материал2"],
  "processes": ["процесс1"],
  "equipment": ["оборудование1"],
  "geography": "Россия|Зарубежный|Оба|null",
  "year_from": null,
  "year_to": null,
  "numerical_constraints": [
    {"parameter": "параметр", "value": null, "value_min": null, "value_max": null, "unit": "единица", "operator": "=|<|>|<=|>=|range"}
  ],
  "semantic_query": "переформулированный запрос для семантического поиска",
  "cypher_hints": "подсказки для формирования Cypher запроса"
}"""


async def analyze_query(query_text: str) -> SearchQuery:
    """Analyze a natural language query and extract structured filters.
    
    Args:
        query_text: User's natural language query
        
    Returns:
        SearchQuery with extracted filters
    """
    messages = [
        {"role": "system", "text": QUERY_ANALYSIS_PROMPT},
        {"role": "user", "text": query_text},
    ]

    try:
        response = await generate_text(
            messages, temperature=0.1, max_tokens=2000,
            model="yandexgpt-lite/latest"
        )

        if not response:
            return SearchQuery(text=query_text)

        return _parse_query_analysis(response, query_text)

    except Exception as e:
        logger.error(f"Query analysis failed: {e}")
        return SearchQuery(text=query_text)


def _parse_query_analysis(response: str, original_query: str) -> SearchQuery:
    """Parse query analysis response into SearchQuery."""
    try:
        json_str = response.strip()
        if "```json" in json_str:
            json_str = json_str.split("```json")[1].split("```")[0]
        elif "```" in json_str:
            json_str = json_str.split("```")[1].split("```")[0]

        data = json.loads(json_str)

        # Map entity types
        entity_types = []
        for et in data.get("entity_types", []):
            try:
                entity_types.append(EntityType(et))
            except ValueError:
                pass

        # Map geography
        geography = None
        geo_str = data.get("geography")
        if geo_str:
            geo_map = {
                "россия": Geography.RUSSIA,
                "зарубежный": Geography.INTERNATIONAL,
                "оба": Geography.BOTH,
            }
            geography = geo_map.get(geo_str.lower())

        # Map numerical constraints
        constraints = []
        for c in data.get("numerical_constraints", []):
            if c.get("parameter"):
                constraints.append(NumericalConstraint(
                    parameter=c["parameter"],
                    value=c.get("value"),
                    value_min=c.get("value_min"),
                    value_max=c.get("value_max"),
                    unit=c.get("unit", ""),
                    operator=c.get("operator", "="),
                ))

        # Build filters dict
        filters = {}
        if data.get("materials"):
            filters["materials"] = data["materials"]
        if data.get("processes"):
            filters["processes"] = data["processes"]
        if data.get("equipment"):
            filters["equipment"] = data["equipment"]
        if data.get("search_terms"):
            filters["search_terms"] = data["search_terms"]
        if data.get("semantic_query"):
            filters["semantic_query"] = data["semantic_query"]
        if data.get("cypher_hints"):
            filters["cypher_hints"] = data["cypher_hints"]

        return SearchQuery(
            text=original_query,
            filters=filters,
            entity_types=entity_types,
            geography=geography,
            year_from=data.get("year_from"),
            year_to=data.get("year_to"),
            numerical_constraints=constraints,
        )

    except json.JSONDecodeError:
        logger.warning("Failed to parse query analysis JSON")
        return SearchQuery(text=original_query)
    except Exception as e:
        logger.error(f"Error parsing query analysis: {e}")
        return SearchQuery(text=original_query)
