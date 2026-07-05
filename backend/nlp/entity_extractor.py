"""Entity and relation extraction using YandexGPT."""

import json
import logging
import re
from typing import Optional

from models.schemas import (
    ExtractedEntity, ExtractedRelation, NumericalConstraint,
    ExtractionResult, EntityType, RelationType, ConfidenceLevel,
)
from nlp.yandex_api import generate_text
from nlp.synonyms import normalize_term

logger = logging.getLogger(__name__)

EXTRACTION_SYSTEM_PROMPT = """Ты — эксперт по извлечению структурированных данных из научно-технических текстов 
горно-металлургической отрасли. Твоя задача — извлечь сущности, связи и числовые ограничения из текста.

Извлеки следующие типы сущностей:
- Material: материалы, вещества, химические соединения (никель, медь, сульфаты, штейн, шлак, концентрат)
- Process: технологические процессы (выщелачивание, электроэкстракция, плавка, флотация, обессоливание)
- Equipment: оборудование и установки (печь Ванюкова, мельница, электролизная ванна, фильтр)
- Property: измеряемые параметры с числовыми значениями (концентрация, температура, pH, давление)
- Experiment: описания экспериментов или опытов
- Expert: авторы, исследователи, лаборатории, институты
- Facility: предприятия, рудники, заводы, фабрики
- Conclusion: ключевые выводы и рекомендации

Извлеки связи между сущностями:
- USES_MATERIAL: процесс использует материал
- PRODUCES_OUTPUT: процесс производит продукт
- OPERATES_AT_CONDITION: процесс работает при условии
- REQUIRES_EQUIPMENT: процесс требует оборудование
- APPLIED_AT: технология применяется на предприятии
- HAS_PROPERTY: материал/процесс имеет свойство
- SHOWED_EFFECT: эксперимент показал эффект/результат

Извлеки числовые ограничения:
- Параметр, значение, единица измерения, оператор (=, <, >, <=, >=, range)

Ответь ТОЛЬКО в формате JSON (без markdown-форматирования):
{
  "entities": [
    {"name": "...", "name_en": "...", "type": "Material|Process|Equipment|Property|Expert|Facility|Conclusion", "properties": {}}
  ],
  "relations": [
    {"source": "имя_сущности1", "target": "имя_сущности2", "type": "USES_MATERIAL|PRODUCES_OUTPUT|OPERATES_AT_CONDITION|REQUIRES_EQUIPMENT|APPLIED_AT|HAS_PROPERTY|SHOWED_EFFECT", "properties": {}}
  ],
  "numerical_constraints": [
    {"parameter": "...", "value": null, "value_min": null, "value_max": null, "unit": "...", "operator": "=|<|>|<=|>=|range"}
  ],
  "summary": "Краткое резюме текста в 1-2 предложения"
}"""


async def extract_entities_from_chunk(
    text: str,
    doc_id: str = "",
    use_lite: bool = False,
) -> ExtractionResult:
    """Extract entities, relations, and constraints from a text chunk.
    
    Args:
        text: Input text chunk
        doc_id: Document ID for tracking
        use_lite: Use lighter/faster model
        
    Returns:
        ExtractionResult with entities, relations, constraints
    """
    if not text.strip() or len(text.strip()) < 50:
        return ExtractionResult()

    messages = [
        {"role": "system", "text": EXTRACTION_SYSTEM_PROMPT},
        {"role": "user", "text": f"Извлеки сущности и связи из следующего текста:\n\n{text[:4000]}"},
    ]

    model = "yandexgpt-lite/latest" if use_lite else None

    try:
        response = await generate_text(messages, temperature=0.1, max_tokens=4000, model=model)

        if not response:
            return ExtractionResult()

        # Parse JSON from response
        result = _parse_extraction_response(response, doc_id)
        return result

    except Exception as e:
        logger.error(f"Entity extraction failed: {e}")
        return ExtractionResult()


def _parse_extraction_response(response: str, doc_id: str) -> ExtractionResult:
    """Parse LLM response into ExtractionResult."""
    try:
        # Try to find JSON in the response
        json_str = response.strip()
        # Remove markdown code blocks if present
        if "```json" in json_str:
            json_str = json_str.split("```json")[1].split("```")[0]
        elif "```" in json_str:
            json_str = json_str.split("```")[1].split("```")[0]

        data = json.loads(json_str)

        entities = []
        for e in data.get("entities", []):
            entity_type = _map_entity_type(e.get("type", ""))
            if entity_type and e.get("name"):
                name = normalize_term(e["name"])
                entities.append(ExtractedEntity(
                    name=name,
                    name_en=e.get("name_en"),
                    entity_type=entity_type,
                    properties=e.get("properties", {}),
                    source_doc_id=doc_id,
                    confidence=ConfidenceLevel.MEDIUM,
                ))

        relations = []
        for r in data.get("relations", []):
            rel_type = _map_relation_type(r.get("type", ""))
            if rel_type and r.get("source") and r.get("target"):
                relations.append(ExtractedRelation(
                    source_entity=normalize_term(r["source"]),
                    target_entity=normalize_term(r["target"]),
                    relation_type=rel_type,
                    properties=r.get("properties", {}),
                    source_doc_id=doc_id,
                ))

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

        summary = data.get("summary", "")

        return ExtractionResult(
            entities=entities,
            relations=relations,
            numerical_constraints=constraints,
            summary=summary,
        )

    except json.JSONDecodeError as e:
        logger.warning(f"Failed to parse JSON response: {e}")
        # Fallback: try to extract some entities using regex
        return _fallback_extraction(response, doc_id)
    except Exception as e:
        logger.error(f"Error parsing extraction response: {e}")
        return ExtractionResult()


def _map_entity_type(type_str: str) -> Optional[EntityType]:
    """Map string to EntityType enum."""
    mapping = {
        "material": EntityType.MATERIAL,
        "process": EntityType.PROCESS,
        "equipment": EntityType.EQUIPMENT,
        "property": EntityType.PROPERTY,
        "experiment": EntityType.EXPERIMENT,
        "publication": EntityType.PUBLICATION,
        "expert": EntityType.EXPERT,
        "facility": EntityType.FACILITY,
        "conclusion": EntityType.CONCLUSION,
        "geography": EntityType.GEOGRAPHY,
    }
    return mapping.get(type_str.lower())


def _map_relation_type(type_str: str) -> Optional[RelationType]:
    """Map string to RelationType enum."""
    mapping = {
        "uses_material": RelationType.USES_MATERIAL,
        "produces_output": RelationType.PRODUCES_OUTPUT,
        "operates_at_condition": RelationType.OPERATES_AT_CONDITION,
        "described_in": RelationType.DESCRIBED_IN,
        "authored_by": RelationType.AUTHORED_BY,
        "expert_in": RelationType.EXPERT_IN,
        "applied_at": RelationType.APPLIED_AT,
        "requires_equipment": RelationType.REQUIRES_EQUIPMENT,
        "validated_by": RelationType.VALIDATED_BY,
        "contradicts": RelationType.CONTRADICTS,
        "located_in": RelationType.LOCATED_IN,
        "related_to": RelationType.RELATED_TO,
        "has_property": RelationType.HAS_PROPERTY,
        "part_of": RelationType.PART_OF,
        "showed_effect": RelationType.SHOWED_EFFECT,
    }
    return mapping.get(type_str.lower())


def _fallback_extraction(text: str, doc_id: str) -> ExtractionResult:
    """Fallback extraction using regex patterns when LLM parsing fails."""
    entities = []

    # Common material patterns
    material_patterns = [
        r'\b(никел[ьея]|медь|медн[а-я]+|кобальт|цинк|свинец|золот[оа]|серебр[оа]|платин[аы]|палладий)\b',
        r'\b(сульфат[ыа]?|хлорид[ыа]?|оксид[ыа]?|гидроксид[ыа]?|карбонат[ыа]?)\b',
        r'\b(штейн[аеу]?|шлак[аеу]?|концентрат[аеу]?|руд[аеуы]?|электролит[аеу]?)\b',
    ]

    for pattern in material_patterns:
        matches = re.findall(pattern, text.lower())
        for match in set(matches):
            entities.append(ExtractedEntity(
                name=match.capitalize(),
                entity_type=EntityType.MATERIAL,
                source_doc_id=doc_id,
                confidence=ConfidenceLevel.LOW,
            ))

    # Common process patterns
    process_patterns = [
        r'\b(выщелачивани[ея]|электроэкстракци[яи]|плавк[аие]|флотаци[яи]|обогащени[ея])\b',
        r'\b(обессоливани[ея]|очистк[аие]|грануляци[яи]|сушк[аие]|измельчени[ея])\b',
        r'\b(конвертировани[ея]|рафинировани[ея]|электролиз[аеу]?)\b',
    ]

    for pattern in process_patterns:
        matches = re.findall(pattern, text.lower())
        for match in set(matches):
            entities.append(ExtractedEntity(
                name=match.capitalize(),
                entity_type=EntityType.PROCESS,
                source_doc_id=doc_id,
                confidence=ConfidenceLevel.LOW,
            ))

    return ExtractionResult(entities=entities[:20])  # Limit to 20 entities
